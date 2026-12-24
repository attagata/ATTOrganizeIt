"""ATTOrganizeIt CLI. Python 3.10+."""

import argparse
import csv
import hashlib
import json
import os
import shutil
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from threading import Lock
from time import monotonic

import yaml

from attmedia import PHOTO, SIDE, VIDEO, ext, extract, groups, location, stamp

MODES = ("copy", "move", "dry-run")


def merge(a, b):
    for key, value in b.items():
        a[key] = merge(a.get(key, {}), value) if isinstance(value, dict) else value
    return a


def signature(p):
    s = p.stat()
    return [s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns]


def digest(p):
    h = hashlib.sha256()
    with p.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.digest()


def identical(a, b):
    return a.stat().st_size == b.stat().st_size and digest(a) == digest(b)


def publish(src, dst):
    """Publish exclusively, including across volumes. Fail closed without hard links."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=dst.parent, delete=False, prefix=".att-"
    ) as tmp:
        part = Path(tmp.name)
    try:
        shutil.copy2(src, part)
        with src.open("rb") as a, part.open("rb+") as b:
            os.fsync(b.fileno())
            while True:
                chunk = a.read(1024 * 1024)
                if chunk != b.read(1024 * 1024):
                    raise OSError("Copy verification failed")
                if not chunk:
                    break
        try:
            os.link(part, dst)
        except FileExistsError:
            raise
        except OSError:
            # Some SMB shares lack hard links. Never replace a concurrent writer.
            with part.open("rb") as source, dst.open("xb") as final:
                shutil.copyfileobj(source, final, 1024 * 1024)
                final.flush()
                os.fsync(final.fileno())
            shutil.copystat(part, dst)
            with part.open("rb") as a, dst.open("rb") as b:
                while True:
                    block = a.read(1024 * 1024)
                    if block != b.read(1024 * 1024):
                        raise OSError("Final verification failed")
                    if not block:
                        break
    finally:
        part.unlink(missing_ok=True)


def plan(paths, rows, cfg, reserved):
    p = paths[0]
    kind = cfg["kind"]
    category = (
        "photos" if ext(p) in PHOTO else "videos" if ext(p) in VIDEO else "documents"
    )
    if kind not in ("universal", "migration", category):
        return []
    universal = kind == "universal"
    key = kind if universal else category
    dest = Path(cfg["destinations"][key]).resolve()
    dt, frac, source, confidence, zone = stamp(
        p, rows[p], [(q, rows[q]) for q in paths[1:]]
    )
    marker = "_exif" if source in ("DateTimeOriginal", "CreationDate", "legacy") else ""
    day = dt.strftime("%Y%m%d")
    geo = location(rows[p], cfg.get("cities"))
    fields = dict(
        YYYYMMDD=day,
        HHmmss="XXXXXX" if source.endswith("-day") else dt.strftime("%H%M%S"),
        SSS="XXX" if source.endswith("-day") else frac.ljust(3, "0")[:3],
        original=p.stem,
        YYYY=day[:4],
        MM=day[4:6],
        extension=ext(p).upper() or "OTHER",
        location=geo,
    )
    folder = (
        "{extension}/{YYYY}{MM}/{YYYYMMDD}"
        if universal
        else "{YYYY}/{MM}/{YYYYMMDD}{location}"
    )
    base = "{YYYYMMDD}_{HHmmss}"
    if not universal:
        base += "_{original}" if category == "documents" else "_{SSS}"
    folder = dest / cfg.get("directory", folder).format(**fields)
    base = cfg.get("filename", base).format(**fields) + cfg.get("append", "")
    if Path(base).name != base or not base or not folder.resolve().is_relative_to(dest):
        raise ValueError("Unsafe template")
    seq = 0
    while True:
        stem = base + (f"_{seq:03}" if seq else "") + marker
        result, seen = [], set()
        for q in paths:
            suffix = q.suffix.lower()
            if ext(q) in SIDE and q.stem == p.name and q != p:
                suffix = p.suffix.lower() + suffix
            dst = folder / (stem + suffix)
            token = str(dst).casefold()
            if token in seen:
                raise ValueError(f"Ambiguous suffix in {paths}")
            seen.add(token)
            existing = dst.exists()
            if (
                token in reserved
                or dst.is_symlink()
                or (
                    existing
                    and (not dst.is_file() or dst.samefile(q) or not identical(q, dst))
                )
            ):
                break
            result.append(
                dict(
                    src=str(q),
                    dst=str(dst),
                    group=str(p),
                    source=source,
                    confidence=confidence,
                    fraction=frac,
                    offset=zone,
                    gps_resolved=bool(geo),
                    existing=existing,
                    before=signature(q),
                )
            )
        else:
            reserved.update(seen)
            return result
        seq += 1


def transfer(items, mode, emit):
    for item in items:
        src, dst = Path(item["src"]), Path(item["dst"])
        if signature(src) != item["before"]:
            raise OSError(f"Source changed: {src}")
        emit(item, "planned")
        if mode == "dry-run":
            continue
        if item["existing"]:
            if dst.is_symlink() or not identical(src, dst):
                raise OSError(f"Destination changed: {dst}")
        else:
            publish(src, dst)
        item["after"] = signature(dst)
        emit(item, "verified")
    for item in items:
        if mode == "dry-run":
            continue
        src, dst = Path(item["src"]), Path(item["dst"])
        if mode == "move":
            if signature(src) != item["before"] or signature(dst) != item["after"]:
                raise OSError("File changed during transfer")
            src.unlink()
        emit(item, "done")


def rollback(log, roots, targets, apply):
    for line in log.read_text().splitlines()[::-1]:
        row = json.loads(line)
        if row.get("state") != "done":
            continue
        src, dst = Path(row["src"]), Path(row["dst"])
        if not any(r in src.resolve().parents for r in roots) or not any(
            t in dst.resolve().parents for t in targets
        ):
            raise ValueError("Outside profile")
        if dst.is_symlink() or signature(dst) != row["after"]:
            raise ValueError(f"Changed destination: {dst}")
        print("restore", src)
        if apply:
            if row["mode"] == "move":
                publish(dst, src)
            elif signature(src) != row["before"] or not identical(src, dst):
                raise ValueError("Original changed")
            if not row["existing"] and signature(dst) == row["after"]:
                dst.unlink()


def run(cfg, roots, logdir):
    mode = cfg["execution"]["mode"]
    perf = cfg["performance"]
    size = perf["batch_size"]
    logdir.mkdir(parents=True, exist_ok=True, mode=0o700)
    log = logdir / (datetime.now().strftime("%Y%m%d_%H%M%S_%f") + ".jsonl")
    print(log)
    lock = Lock()
    count = errors = 0
    start_time = monotonic()
    reserved = set()
    with (
        log.open("x", encoding="utf8") as out,
        ThreadPoolExecutor(perf["metadata_workers"]) as readers,
        ThreadPoolExecutor(perf["transfer_workers"]) as writers,
    ):

        def emit(item, state):
            with lock:
                out.write(
                    json.dumps(dict(item, mode=mode, state=state), ensure_ascii=False)
                    + "\n"
                )
                out.flush()
                if state == "verified" and mode == "move":
                    os.fsync(out.fileno())

        def fail(path, error):
            nonlocal errors
            errors += 1
            emit(dict(src=str(path), error=str(error)), "error")
            print(error, file=sys.stderr)

        for root in roots:
            for folder, dirs, files in os.walk(
                root, onerror=lambda e: fail(e.filename, e)
            ):
                dirs.sort()
                paths = []
                for name in sorted(files):
                    p = Path(folder) / name
                    if (
                        p.is_symlink()
                        or not p.is_file()
                        or (cfg.get("skip") and "exif" in name.lower())
                    ):
                        continue
                    if name.lower() in (".ds_store", "thumbs.db"):
                        if cfg.get("clean") and mode != "dry-run":
                            emit(dict(src=str(p)), "cleanup")
                            p.unlink()
                        continue
                    paths.append(p)
                if not paths:
                    continue
                try:
                    batches = (paths[i : i + size] for i in range(0, len(paths), size))
                    rows = {
                        p: tags
                        for batch in readers.map(extract, batches)
                        for p, tags in batch.items()
                    }
                    bundles = (
                        [[p] for p in paths]
                        if cfg["kind"] == "universal"
                        else list(groups(rows, cfg.get("related_files", {})))
                    )
                except Exception as exc:
                    fail(folder, exc)
                    continue
                for start in range(0, len(bundles), size):
                    tasks = []
                    for group in bundles[start : start + size]:
                        try:
                            items = plan(group, rows, cfg, reserved)
                            if items:
                                tasks.append(
                                    (
                                        group[0],
                                        writers.submit(transfer, items, mode, emit),
                                    )
                                )
                                count += len(items)
                        except Exception as exc:
                            fail(group[0], exc)
                    for path, task in tasks:
                        try:
                            task.result()
                        except Exception as exc:
                            fail(path, exc)
                    print(
                        f"planned={count} errors={errors} rate={count / max(0.001, monotonic() - start_time):.1f}/s",
                        flush=True,
                    )
                if mode != "dry-run":
                    reserved.clear()
            if (
                not errors
                and mode == "move"
                and cfg["execution"].get("remove_empty_directories") is True
            ):
                for folder, _, _ in os.walk(root, topdown=False):
                    if Path(folder) != root:
                        try:
                            Path(folder).rmdir()
                        except OSError:
                            pass
    return int(bool(errors))


def main(argv=None):
    parser = argparse.ArgumentParser(prog="organizeit")
    parser.add_argument(
        "command",
        nargs="?",
        choices=["run", "validate", "review", "history", "rollback", "profiles"],
    )
    parser.add_argument("profile", nargs="?")
    parser.add_argument("--config", type=Path, default=Path("config"))
    parser.add_argument("--source", "--src_dir", action="append")
    parser.add_argument("--dst_dir")
    parser.add_argument("--append_to_filename", default="")
    for flag in (
        "skip-filename-with-exif",
        "dont_keep_running_at_end",
        "delete-temp-files",
        "apply",
    ):
        parser.add_argument("--" + flag, action="store_true")
    modes = parser.add_mutually_exclusive_group()
    for mode in MODES:
        modes.add_argument("--" + mode, dest="mode", action="store_const", const=mode)
    modes.add_argument(
        "--delete-source", dest="mode", action="store_const", const="move"
    )
    parser.add_argument("--workers", type=int)
    parser.add_argument("--confidence", default="low")
    parser.add_argument("--log", type=Path)
    args = parser.parse_args(argv)
    folder = args.config / "profiles"
    if args.command == "profiles":
        print(*(p.stem for p in sorted(folder.glob("*.yaml"))), sep="\n")
        return 0
    cfg = dict(
        execution=dict(mode="dry-run"),
        performance=dict(batch_size=100, metadata_workers=2, transfer_workers=1),
    )
    if args.command is None:
        if not args.source or not args.dst_dir:
            parser.error("Use run PROFILE or --src_dir SRC --dst_dir DST")
        cfg.update(
            kind="universal",
            destinations={"universal": args.dst_dir},
            skip=args.skip_filename_with_exif,
            clean=args.delete_temp_files,
            append=args.append_to_filename,
        )
        cfg["execution"]["mode"] = "copy"
    else:
        if (args.config / "defaults.yaml").exists():
            merge(
                cfg, yaml.safe_load((args.config / "defaults.yaml").read_text()) or {}
            )
        if args.profile:
            if Path(args.profile).name != args.profile:
                parser.error("Invalid profile")
            merge(cfg, yaml.safe_load((folder / (args.profile + ".yaml")).read_text()))
        elif args.command not in ("review", "history"):
            parser.error("Profile required")
    logdir = Path(cfg.get("logs", "logs")).resolve()
    if args.command in ("review", "history"):
        for log in sorted(logdir.glob("*.jsonl")):
            if args.command == "history":
                print(log)
            else:
                with log.open() as stream:
                    for line in stream:
                        row = json.loads(line)
                        if (
                            row.get("confidence") == args.confidence
                            and row["state"] == "planned"
                        ):
                            print(line.strip())
        return 0
    if args.mode:
        cfg["execution"]["mode"] = args.mode
    if args.workers is not None:
        cfg["performance"]["metadata_workers"] = args.workers
    kind = cfg["kind"]
    if (
        kind not in ("photos", "videos", "migration", "documents", "universal")
        or cfg["execution"]["mode"] not in MODES
    ):
        parser.error("Invalid kind or mode")
    if any(type(v) is not int or v < 1 for v in cfg["performance"].values()):
        parser.error("Invalid performance settings")
    sources = args.source or cfg.get("sources") or [cfg["source"]]
    if (
        not isinstance(sources, list)
        or not sources
        or not all(isinstance(s, str) and s.strip() for s in sources)
    ):
        parser.error("Invalid source")
    roots = [Path(s).resolve() for s in sources]
    keys = ["photos", "videos", "documents"] if kind == "migration" else [kind]
    if any(
        not isinstance(cfg["destinations"].get(k), str)
        or not cfg["destinations"][k].strip()
        for k in keys
    ):
        parser.error("Invalid destination")
    targets = [Path(cfg["destinations"][key]).resolve() for key in keys]
    if any(t == Path(t.anchor) or (t.exists() and not t.is_dir()) for t in targets):
        parser.error("Invalid destination")
    for i, r in enumerate(roots):
        if not r.is_dir() or any(
            r.is_relative_to(t) or t.is_relative_to(r)
            for t in targets + roots[i + 1 :] + [logdir]
        ):
            parser.error("Missing or overlapping source")
    if args.command == "rollback":
        if cfg["execution"].get("rollback_enabled") is False:
            parser.error("Rollback disabled")
        if not args.log or args.log.resolve().parent != logdir:
            parser.error("Use a log from this profile's log directory")
        rollback(args.log, roots, targets, args.apply)
        return 0
    if args.apply:
        parser.error("--apply is only for rollback")
    if not shutil.which("exiftool"):
        parser.error("Install ExifTool first")
    if cfg.get("cities_csv"):
        with open(cfg["cities_csv"], encoding="utf8") as f:
            cfg["cities"] = list(csv.DictReader(f))
    if args.command == "validate":
        return 0
    return run(cfg, roots, logdir)


if __name__ == "__main__":
    sys.exit(main())
