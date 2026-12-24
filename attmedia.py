"""Offline metadata and related media discovery."""
import csv
import json
import math
import re
import subprocess
import unicodedata
from datetime import datetime
from pathlib import Path

RAW = set("cr2 cr3 nef arw dng raf orf rw2 pef".split())
PHOTO = RAW | set("jpg jpeg png heic heif tif tiff webp avif gif bmp".split())
VIDEO = set("mov mp4 m4v avi mts mkv webm 3gp m2ts mpg mpeg".split())
SIDE = {"aae", "xmp", "json"}
DATE = re.compile(r"(?<!\d)((?:19|20)\d\d)[-:]?(\d\d)[-:]?(\d\d)[_ T-]?(\d\d)[:.]?(\d\d)[:.]?(\d\d)(?!\d)")


def ext(p):
    return p.suffix[1:].lower()


def extract(paths):
    args = ["exiftool", "-j", "-n", "-api", "LargeFileSupport=1",
            "-DateTimeOriginal", "-SubSecTimeOriginal", "-CreationDate",
            "-CreateDate", "-GPSLatitude", "-GPSLongitude",
            "-ContentIdentifier", "-MediaGroupUUID", *map(str, paths)]
    result = subprocess.run(args, capture_output=True, timeout=300)
    rows = json.loads(result.stdout)
    if len(rows) != len(paths):
        raise ValueError("Incomplete metadata batch")
    return {Path(row["SourceFile"]): row for row in rows}


def stamp(path, tags, sidecars):
    candidates = [(tags.get(k), k, "high") for k in
                  ("DateTimeOriginal", "CreationDate", "CreateDate")]
    for side, data in sidecars:
        if ext(side) == "json" and side.stat().st_size < 2_000_000:
            try:
                epoch = json.loads(side.read_bytes())["photoTakenTime"]["timestamp"]
                candidates.append((datetime.fromtimestamp(int(epoch)).isoformat(), "json", "high"))
            except (TypeError, ValueError, KeyError, OverflowError, OSError):
                pass
        if ext(side) == "xmp":
            candidates.append((data.get("DateTimeOriginal") or data.get("CreateDate"), "xmp", "high"))
    legacy = path.stem.lower().endswith("_exif")
    candidates.extend([(path.stem, "legacy" if legacy else "filename", "high" if legacy else "medium"),
                       (path.parent.name, "directory", "medium")])
    for value, source, confidence in candidates:
        match = DATE.search(str(value))
        if not match:
            continue
        try:
            dt = datetime(*map(int, match.groups()))
        except ValueError:
            continue
        extra = str(value)[match.end():]
        digits = re.match(r"\.(\d+)", extra)
        fraction = digits[1] if digits else ""
        if source == "DateTimeOriginal":
            fraction = str(tags.get("SubSecTimeOriginal", fraction))
        if not fraction.isdigit():
            fraction = ""
        offset = re.search(r"(Z|[+-]\d\d:?\d\d)$", extra)
        return dt, fraction, source, confidence, offset[0] if offset else None
    stat = path.stat()
    birth = getattr(stat, "st_birthtime", None)
    return datetime.fromtimestamp(birth or stat.st_mtime), "", "birth" if birth else "mtime", "low", None


def slug(value):
    plain = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode()
    return re.sub("[^a-zA-Z0-9]+", "_", plain).strip("_")


def location(tags, cities):
    if not cities or "GPSLatitude" not in tags or "GPSLongitude" not in tags:
        return ""
    lat, lon = float(tags["GPSLatitude"]), float(tags["GPSLongitude"])
    scale = math.cos(math.radians(lat))
    def distance(row):
        return 111.2 * math.hypot(lat - float(row["lat"]), (lon - float(row["lon"])) * scale)
    row = min(cities, key=distance)
    if distance(row) <= float(row["radius_km"]) and slug(row["city"]):
        return "_" + slug(row["country"]).upper() + "_" + slug(row["city"])
    return ""


def groups(rows, options):
    """Keep visible pairs together. Ambiguous sets are left for review."""
    pending = set(rows)
    for p in sorted(rows, key=lambda f: (ext(f) not in RAW, ext(f) not in PHOTO, f)):
        if p not in pending or ext(p) in SIDE:
            continue
        pending.remove(p)
        group = [p]
        if ext(p) in RAW and options.get("raw_jpeg", True):
            group.extend(q for q in sorted(pending) if q.stem == p.stem and ext(q) in {"jpg", "jpeg"})
        if ext(p) in PHOTO and options.get("live_photos", True):
            cid = rows[p].get("ContentIdentifier") or rows[p].get("MediaGroupUUID")
            movies = [q for q in pending if ext(q) == "mov" and cid and
                      cid == (rows[q].get("ContentIdentifier") or rows[q].get("MediaGroupUUID"))]
            if len(movies) > 1:
                raise ValueError(f"Ambiguous Live Photo: {p}")
            group.extend(movies)
        pending.difference_update(group)
        names = {str(a.name) for a in group} | {a.stem for a in group}
        for q in sorted(pending):
            if ext(q) in SIDE and options.get(ext(q), True) and q.stem in names:
                group.append(q)
                pending.remove(q)
        yield group
    for p in sorted(pending):
        yield [p]
