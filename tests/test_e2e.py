import os
import tempfile
import unittest
from pathlib import Path

from july import operations, workflow
from july.storage import Studio
from tests.test_workflow import HEADER, ROW


@unittest.skipUnless(os.getenv("JULY_E2E")=="1", "set JULY_E2E=1 for actual rendering")
class EndToEnd(unittest.TestCase):
    def test_real_production_with_simulated_manual_receipt(self):
        with tempfile.TemporaryDirectory() as root:
            db = Studio(root)
            try:
                cfg = workflow.config({"topic":"spin"})
                result = workflow.tick(db,cfg)
                self.assertEqual(result["state"],"review",result["qa"])
                jid = result["job"]
                self.assertEqual(workflow.tick(db,cfg)["id"],jid)
                self.assertEqual(db.total(jid),0)
                self.assertGreater((db.folder(jid)/"master.mp4").stat().st_size,100000)
                self.assertFalse((db.folder(jid)/"delivery").exists())
                operations.approve(db,jid,True)
                operations.receipt(db,jid,"123456789")
                csv = Path(root)/"test.csv"
                csv.write_text(HEADER+ROW, "utf-8")
                self.assertEqual(operations.ingest(db,csv)["memory"][0]["plays"],1000)
                roles = {x["role"] for x in db.history(jid)}
                expected = set(workflow.CONTRACTS)|{"orchestrator","learning","performance"}
                self.assertEqual(roles & expected, expected)
            finally:
                db.db.close()
