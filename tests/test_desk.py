import json
import re
import tempfile
import threading
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from urllib.parse import urlencode
from unittest.mock import patch

import numpy as np

from july import assets, operations, research, workflow
from july.storage import Studio, digest, encode
from july.studio import Desk


class Selection(unittest.TestCase):
    def test_assignment_saves_unique_clip_for_later(self):
        shots=[{"scene":"clip","camera":word,"frames":48} for word in ("机器手臂","手臂")]
        videos=[{"tags":tags,"motion":np.full(30,4.)} for tags in (["机器","手臂"],["机器"])]
        result=assets.assign(shots,videos,24)
        self.assertEqual((result[0][0],result[1][0]),(1,0))

    def test_freeze_and_short_source_excluded(self):
        self.assertIsNone(assets.best_window(np.zeros(40),2))
        self.assertIsNone(assets.best_window(np.ones(8),3))
        self.assertGreater(assets.best_window(np.r_[np.zeros(30),np.ones(20)],2)[0],5)

    def test_authorization(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(PermissionError):
                assets.inspect(Path(tmp),{"licensed":False})
            with self.assertRaises(PermissionError):
                assets.inspect(Path(tmp),{"licensed":True,"credit":"test","expires_at":1})
            with self.assertRaises(ValueError):
                assets.inspect(Path(tmp),{"licensed":True,"credit":"test","file":"../unknown.mp4"})

    @patch("july.research.web")
    def test_freshness_and_duplicates(self,web):
        item="<item><title>test</title><link>/one</link><pubDate>Tue, 01 Dec 2026 11:00:00 GMT</pubDate></item>"
        old=item.replace("/one","/two").replace("01 Dec","01 Oct")
        web.return_value="<rss>"+item+item+old+"</rss>"
        cfg=workflow.config({"max_age_hours":48,"feeds":["https://example.org"]})
        with patch("time.time",return_value=research.timestamp("2026-12-02T11:00:00Z")):
            report=research.collect(cfg)
        self.assertEqual(report["filtered"],2)
        self.assertEqual(report["signals"][0]["weight"],1.5)


class DeskChecks(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db=Studio(temp.name)
        self.addCleanup(self.db.db.close)
        cfg=workflow.config({})
        self.jid=self.db.create(cfg)
        folder=self.db.folder(self.jid)
        folder.mkdir()
        for f in operations.BUNDLE:
            (folder/f).write_bytes(b"mock-media")
        (folder/"qa.json").write_text('{"width":720,"height":1280,"fps":24,"seconds":12}')
        (folder/"sources.json").write_text('{}')
        (folder/"writer.json").write_text('{"title":"<script>invalid</script>","lines":[]}')
        self.seal=encode({f:digest(folder/f) for f in operations.BUNDLE})
        self.db.transition(self.jid,"queued","review",seal=self.seal,series="study")
        self.desk=Desk(temp.name,cfg,0)
        self.addCleanup(self.desk.server_close)
        threading.Thread(target=self.desk.serve_forever,daemon=True).start()
        self.addCleanup(self.desk.shutdown)

    def request(self,path="/",form=None,headers=None):
        conn=HTTPConnection(self.desk.host,timeout=5)
        try:
            default={"Origin":"http://"+self.desk.host,"Content-Type":"application/x-www-form-urlencoded"}
            if form is None:
                conn.request("GET",path,headers=headers or {})
            else:
                body={"nonce":self.desk.nonce,"job":self.jid,**form}
                conn.request("POST",path,urlencode(body),default|(headers or {}))
            r=conn.getresponse()
            return r.status,r.read()
        finally:
            conn.close()

    def test_review_and_real_database_roundtrip(self):
        status,body=self.request()
        self.assertEqual(status,200)
        self.assertNotIn(b"<script>",body)
        self.assertIn(b"&lt;script&gt;",body)
        code,data=self.request("/media/"+self.jid+"/master.mp4",headers={"Range":"bytes=1-4"})
        self.assertEqual((code,data),(206,b"ock-"))
        self.assertEqual(self.request("/action",{"action":"approve"})[0],400)
        for form in ({"action":"approve","checked":"yes"},
                     {"action":"receipt","item":"1234567890123"},
                     {"action":"snapshot","plays":"301","likes":"4","shares":"1","comments":"2","percent":"52.4"}):
            self.assertEqual(self.request("/action",form)[0],303)
        self.assertEqual(operations.analyze(self.db,self.jid)["completion"],.524)
        self.assertEqual(self.db.db.execute("SELECT plays FROM memory").fetchone()[0],301)

    def test_sealed_artifacts_and_request_scope(self):
        self.assertEqual(self.request(headers={"Host":"example.com"})[0],403)
        self.assertEqual(self.request("/action",{"action":"reject","nonce":"bad"})[0],403)
        self.assertEqual(self.request("/action",{"action":"reject"},{"Origin":"https://example.com"})[0],403)
        self.assertEqual(self.request("/media/"+self.jid+"/audit.json")[0],404)
        (self.db.folder(self.jid)/"master.mp4").write_text("changed")
        self.assertEqual(self.request("/media/"+self.jid+"/master.mp4")[0],409)
        self.assertEqual(self.db.job(self.jid)["state"],"review")
