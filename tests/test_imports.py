import csv
import json
from pathlib import Path
import tempfile
import unittest

from july import imports, operations, workflow, assets, media
from july.storage import Studio, digest, save


class OwnerExport(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db=Studio(temp.name)
        self.addCleanup(self.db.db.close)
        self.jid=self.db.create(workflow.config({}))
        self.db.transition(self.jid,"queued","reported",receipt="123456789012345678",series="test")
        self.path=Path(temp.name)/"export.csv"
        self.mapping=json.loads(Path("examples/columns-cn.json").read_text("utf-8"))

    def export(self,*values):
        with self.path.open("w",encoding=self.mapping["encoding"],newline="") as out:
            writer=csv.writer(out)
            writer.writerow(self.mapping["columns"].values())
            for i,v in enumerate(values):
                writer.writerow(["123456789012345678",f"2025-09-01T12:00:0{i}+08:00","1,020",4,2,0,v])

    def test_idempotency_percent_and_provenance(self):
        self.mapping["encoding"]="gb18030"
        self.export("32.5%")
        imports.ingest(self.db,self.path,self.mapping)
        self.assertFalse(imports.ingest(self.db,self.path,self.mapping)["updates"])
        stats=operations.analyze(self.db,self.jid)
        self.assertEqual(stats["plays"],1020)
        self.assertEqual(stats["completion"],.325)
        self.assertIn(digest(self.path),stats["source"])
        self.export("32.5%","37%")
        self.assertEqual(imports.ingest(self.db,self.path,self.mapping)["updates"][self.jid]["completion"],.37)

    def test_whole_file_rejected(self):
        self.export("50%","101%")
        with self.assertRaises(ValueError):
            imports.ingest(self.db,self.path,self.mapping)
        self.assertEqual(self.db.db.execute("SELECT count(*) FROM metrics").fetchone()[0],0)
        for bad in ("-10","1.2万","1000.5","1E4"):
            with self.assertRaises(ValueError):
                imports.count(bad)
        with self.assertRaises(ValueError):
            imports.observed("2026-01-01T12:00:00")

    def test_real_tagged_footage(self):
        clip=self.path.with_suffix(".mp4")
        media.ff("-f","lavfi","-i","testsrc2=size=320x480:rate=24:duration=6",
                 "-pix_fmt","yuv420p","-c:v","libx264","-preset","ultrafast",clip)
        listing=clip.with_suffix(".json")
        asset={"file":clip.name,"licensed":True,"sha256":digest(clip),"credit":"FFmpeg testsrc2",
               "tags":["运动测试"]}
        save(listing,[asset,asset])
        shots=[{"scene":"clip","label":"运动测试","frames":48}]*2
        matched=assets.match(shots,listing,24)
        self.assertEqual(sum("file" in s for s in matched),1)
        report=media.analyze(clip)
        self.assertEqual(report["phases"]["opening"]["motion"],report["opening_motion"])
        self.assertIsNone(report["phases"]["tail"]["rms_dbfs"])
        clip.write_bytes(b"modified")
        with self.assertRaises(ValueError):
            assets.match(shots,listing,24)
