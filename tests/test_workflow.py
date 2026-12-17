import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from july import operations as op
from july import local_graph, providers, research, workflow
from july.storage import Studio, digest, encode

HEADER = "item_id,observed_at,plays,likes,comments,shares,completion_rate,source\n"
ROW = "123456789,100,1000,37,11,5,0.7,TEST_ONLY\n"


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.db = Studio(tmp.name)
        self.addCleanup(self.db.db.close)
        self.cfg = workflow.config({})
        self.jid = self.db.create(self.cfg)

    def test_config(self):
        for cfg in [{"budget_cents":-1},{"require_model":True},{"paid":True},{"fps":True},
                    {"discovery":True},{"max_reworks":9},{"voices":[2]}]:
            with self.assertRaises(ValueError):
                workflow.config(cfg)

    def test_atomic_claim_and_unique_day(self):
        self.db.create(self.cfg, "a")
        with self.assertRaises(sqlite3.IntegrityError):
            self.db.create(self.cfg, "a")
        self.db.transition(self.jid,"queued","running")
        with self.assertRaises(ValueError):
            self.db.transition(self.jid,"queued","running")

    def test_required_signals(self):
        self.cfg["require_signals"] = True
        with self.assertRaises(ValueError):
            research.collect(self.cfg)

    def test_feeds_and_selection(self):
        items = research.feed("<rss><item><title>月食</title><link>/e</link></item></rss>", "https://example.org/rss")
        self.assertEqual(items[0]["url"],"https://example.org/e")
        self.assertEqual(research.rank(self.db,self.cfg,{"signals":items},{"questions":[]},self.jid)
                         ["selected"]["id"], "tilt")
        with self.assertRaises(ValueError):
            research.feed("<!DOCTYPE rss><rss/>","x")
        with self.assertRaises(ValueError):
            research.web("file:///secret")

    @patch("july.research.web")
    def test_fact_fail_closed(self, web):
        topic = research.catalog(self.cfg)[0]
        self.cfg["verify_online"] = True
        web.return_value = "<script>"+topic["quote"]+"</script>"
        with self.assertRaises(ValueError):
            research.check(topic,self.cfg)
        web.return_value = "<p>"+topic["quote"]+"</p>"
        self.assertTrue(research.check(topic,self.cfg)["fresh"])

    @patch("july.research.web")
    def test_model_does_not_control_files(self, web):
        web.return_value = "A verified source excerpt for a story."
        self.cfg["article_hosts"] = ["example.org"]
        router = Mock()
        obj = {"title":"这里发生了什么","quote":web.return_value,"claim":"证据","hook":"测试？",
               "question":"能复现吗？","shots":[{"camera":"推近","label":"镜头","file":"secret"}]*4}
        router.ask.side_effect = lambda *a, **kw:kw["validate"](obj)
        signals = {"signals":[{"title":"test","url":"https://example.org/a"},
                              {"title":"test","url":"https://untrusted.test/a"}]}
        candidate, = research.discover(self.db,self.cfg,signals,router)
        self.assertNotIn("file", candidate["shots"][0])
        self.assertEqual(web.call_count,1)

    def test_model_fallback(self):
        r = providers.Router(self.db,self.jid,self.cfg,self.root)
        self.assertEqual(r.route("text",[("a", lambda:int("bad")),("b",lambda:"OK")]),"OK")
        self.assertIn("fallback", [x["status"] for x in self.db.history(self.jid)])

    def test_workflow_binding(self):
        graph = {"input_node":"1", "graph":{"1":{"class_type":"CLIPTextEncode","inputs":{}}}}
        self.assertEqual(local_graph.prepare(graph,{"line":"月亮"})["1"]["inputs"]["text"],"月亮")
        graph["graph"]["1"]["class_type"] = "CloudAPI"
        with self.assertRaises(PermissionError):
            local_graph.prepare(graph,{"prompt":"x"})

    def test_deny_spend(self):
        with self.assertRaises(ValueError):
            self.db.charge(self.jid,"x",1)
        jid = self.db.create(workflow.config({"budget_cents":2}))
        with self.assertRaises(PermissionError):
            self.db.charge(jid,"x",1)
        self.assertEqual(self.db.total(jid), 0)

    def test_failed_contract(self):
        pipe = workflow.Pipeline(self.db,self.jid)
        pipe.folder.mkdir()
        with self.assertRaises(RuntimeError):
            pipe.step("writer",lambda:{})
        with self.assertRaises(ValueError):
            pipe.step("trend",lambda:{"mode":"x","signals":"bad"})
        self.assertFalse((pipe.folder/"trend.json").exists())

    def test_no_pool_marks_failed(self):
        jid = self.db.create(workflow.config({"topic":"missing"}))
        with self.assertRaises(ValueError):
            workflow.Pipeline(self.db,jid).run()
        self.assertEqual(self.db.job(jid)["state"], "failed")
        self.assertFalse((self.db.folder(jid)/"delivery").exists())

    def test_approval_gate(self):
        folder = self.db.folder(self.jid)
        folder.mkdir()
        for file in op.BUNDLE:
            (folder/file).write_text("test")
        seal = encode({f:digest(folder/f) for f in op.BUNDLE})
        self.db.transition(self.jid,"queued","review",seal=seal)
        with self.assertRaises(ValueError):
            op.approve(self.db,self.jid,False)
        (folder/"douyin.txt").write_text("tampered")
        with self.assertRaises(ValueError):
            op.approve(self.db,self.jid,True)
        self.assertFalse((folder/"delivery").exists())

    def test_snapshot_learning(self):
        self.db.transition(self.jid,"queued","reported",series="月球观察室",receipt="123456789")
        csv = self.root/"data.csv"
        csv.write_text(HEADER+ROW, "utf-8")
        first = op.ingest(self.db,csv)
        self.assertTrue(first["memory"][0]["lift"]>0)
        self.assertEqual(op.ingest(self.db,csv)["updates"],{})
        csv.write_text(HEADER+ROW+"123456789,200,1100,39,15,6,0.6,TEST_ONLY\n","utf-8")
        result = op.ingest(self.db,csv)
        self.assertEqual(result["memory"][0]["plays"],1100)
        self.assertEqual(result["updates"][self.jid]["new_plays"],100)
        self.assertTrue(research.rank(self.db,self.cfg,{"signals":[]},{"questions":[]},self.jid)
                        ["ranking"][0]["factors"]["strategy"]>0)
        for corrupt in (ROW.replace("0.7","nan"), ROW.replace("1000","-1"),
                        ROW.replace("1000","1001"), ROW.replace("123456789","111111111")):
            csv.write_text(HEADER+corrupt, "utf-8")
            with self.assertRaises(ValueError):
                op.ingest(self.db,csv)

    def test_rework_stays_blocked(self):
        import numpy as np
        def speech(r, shots):
            for i in range(len(shots)):
                (r.folder/f"v{i}.wav").write_bytes(b"fixture")
            return [.1*np.sin(np.arange(48000)*.04)]*len(shots)
        def cut(folder,*args):
            (folder/"master.mp4").write_bytes(b"fixture")
        with patch.object(providers.Router,"narrate",speech), patch("july.audio.mix"), \
             patch("july.edit.render",cut), patch("july.qa.inspect",return_value={"pass":False,"errors":["audio_level"]}) as check:
            result = workflow.Pipeline(self.db,self.jid).run()
        self.assertEqual(check.call_count,2)
        self.assertEqual(result["state"],"rejected")
        self.assertFalse((self.db.folder(self.jid)/"manifest.json").exists())
        with self.assertRaises(ValueError):
            op.approve(self.db,self.jid,True)
