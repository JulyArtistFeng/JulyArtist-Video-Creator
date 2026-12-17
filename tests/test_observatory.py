import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from july import edit, planetary, providers, workflow
from july.storage import Studio


class Observatory(unittest.TestCase):
    def test_physics_and_narration(self):
        for w in planetary.worlds():
            evidence = planetary.verify(w["key"],False)
            for early in (False, True):
                script = planetary.develop({},evidence,early)["shots"]
                self.assertEqual(planetary.audit(evidence, script),[])
                script[1]["line"] += "100"
                self.assertIn("story_evidence_mismatch",planetary.audit(evidence,script))
        venus=planetary.verify("venus",False)["numbers"]
        self.assertTrue(venus["retrograde"])
        self.assertEqual(round(venus["solar_day"]),117)
        self.assertEqual(round(planetary.verify("mercury",False)["numbers"]["solar_day"]),176)

    def test_crosscheck_requires_both_sources_and_sign(self):
        page="<tr><td>Venus</td>"+"<td>1</td>"*4+"<td>−243.018 <sup>C</sup></td><td>0.61519726</td></tr>"
        doc="243 Earth days and 225 Earth days"
        with patch("july.research.web",side_effect=[page,doc]):
            self.assertEqual(len(planetary.verify("venus",True)["hashes"]),2)
        for data in ([page.replace("−",""),doc],[page,"missing"],["<table></table>",doc]):
            with patch("july.research.web",side_effect=data),self.assertRaises(ValueError):
                planetary.verify("venus",True)

    def test_no_fallback_for_requested_model(self):
        with tempfile.TemporaryDirectory() as root:
            db=Studio(root)
            try:
                cfg=workflow.config({"observatory":True,"models":["unavailable"],"require_model":True})
                r=providers.Router(db,db.create(cfg),cfg,Path(root))
                fact=planetary.verify("mars",False)
                topic=planetary.develop({},fact)
                with patch("july.providers.ollama",return_value={"opening":"这是一段无关内容"}):
                    with self.assertRaises(RuntimeError):
                        providers.script({"selected":topic,"strategy":""},fact,{"references":[]},cfg,r)
            finally:
                db.db.close()

    def test_no_number_split(self):
        self.assertTrue(any("10477圈" in s for s in edit.split("转完这一年，它自己已转了约10477圈。")))

    def test_source_exclusion(self):
        for key in ("discovery","catalog"):
            with self.assertRaises(ValueError):
                workflow.config({"observatory":True,key:True if key=="discovery" else "data.json"})
