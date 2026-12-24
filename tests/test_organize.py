import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import organizeit as app
from attmedia import extract, stamp, groups, location

CONFIG = Path("config").resolve()


class TestOrganizer(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        previous = Path.cwd()
        os.chdir(self.tmp.name)
        self.addCleanup(os.chdir, previous)
        Path("INBOX").mkdir()
        self.p = Path("INBOX/20230803_143025_001.jpg").absolute()
        self.p.write_bytes(b"test")
        self.cfg = dict(kind="photos", destinations={"photos":"out"})

    def plan(self, files=None):
        files = files or [self.p]
        return app.plan(files, {p:{} for p in files}, self.cfg, set())

    def test_old_sequence(self):
        self.assertTrue(self.plan()[0]["dst"].endswith("20230803_143025_000.jpg"))

    def test_low(self):
        p = self.p.rename("INBOX/unknown.jpg")
        self.assertEqual(stamp(p, {}, [])[3], "low")

    def test_exif(self):
        Image.new("RGB", (5,5)).save(self.p)
        subprocess.run(["exiftool","-overwrite_original","-DateTimeOriginal=2026:12:24 12:34:56",
                        "-SubSecTimeOriginal=007",str(self.p)], check=True)
        self.assertEqual(stamp(self.p, extract([self.p])[self.p], [])[1], "007")
        self.cli("run","migration","--copy")
        self.assertTrue(list(Path("output").rglob("20261224_123456_007_exif.jpg")))

    def test_geo(self):
        self.assertEqual(location(dict(GPSLatitude=1,GPSLongitude=2),
            [dict(lat=1,lon=2,country="py",city="Yguazú",radius_km=5)]), "_PY_Yguazu")

    def test_pairs(self):
        q = Path("INBOX/other.mov").absolute()
        q.touch()
        rows = {p:dict(ContentIdentifier="xyz") for p in (q,self.p)}
        self.assertEqual(list(groups(rows,{})), [[self.p,q]])
        dst = Path(self.plan([self.p,q])[1]["dst"])
        dst.parent.mkdir(parents=True)
        dst.write_bytes(b"other")
        self.assertTrue(all("_001." in i["dst"] for i in self.plan([self.p,q])))

    def test_collision(self):
        dst = Path(self.plan()[0]["dst"])
        dst.parent.mkdir(parents=True)
        dst.write_bytes(b"diff")
        dst.with_name(dst.stem+"_001.jpg").write_bytes(b"different size")
        self.assertTrue(self.plan()[0]["dst"].endswith("_002.jpg"))
        dst.write_bytes(b"test")
        self.assertTrue(self.plan()[0]["existing"])

    def test_no_overwrite(self):
        items = self.plan()
        dst = Path(items[0]["dst"])
        dst.parent.mkdir(parents=True)
        dst.write_bytes(b"other")
        with self.assertRaises(FileExistsError):
            app.transfer(items, "move", lambda *_:None)
        self.assertEqual(dst.read_bytes(),b"other")
        self.assertTrue(self.p.exists())

    def test_failure(self):
        with patch("organizeit.os.link", side_effect=OSError):
            with self.assertRaises(OSError):
                app.transfer(self.plan(),"move",lambda *_:None)
        self.assertTrue(self.p.exists())

    def cli(self,*args):
        self.assertEqual(app.main(["--config",str(CONFIG),*args]), 0)

    def test_dry(self):
        self.cli("run","photos")
        self.assertTrue(self.p.exists())
        self.assertFalse(Path("output").exists())

    def test_move_undo(self):
        Image.new("RGB",(4,4)).save(self.p)
        self.cli("run","migration","--move")
        self.assertFalse(self.p.exists())
        self.cli("rollback","migration","--log",str(next(Path("logs").glob("*"))),"--apply")
        self.assertTrue(self.p.exists())

    def test_existing_undo(self):
        items = self.plan()
        dst = Path(items[0]["dst"])
        dst.parent.mkdir(parents=True)
        dst.write_bytes(b"test")
        log = Path("log")
        def emit(item,state):
            log.write_text(json.dumps(dict(item,state=state,mode="move")))
        app.transfer(self.plan(),"move",emit)
        app.rollback(log,[self.p.parent],[dst.parent],True)
        self.assertTrue(dst.exists() and self.p.exists())

    def test_overlap(self):
        with self.assertRaises(SystemExit):
            app.main(["--src_dir","INBOX","--dst_dir","INBOX/sub"])
