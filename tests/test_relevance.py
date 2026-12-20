import tempfile
import unittest

from july import editorial, planetary, research, workflow
from july.storage import Studio


class TopicEvidence(unittest.TestCase):
    def test_context_cannot_qualify_an_orbital_topic(self):
        cfg = workflow.config({"observatory":True,"focus":["金星"]})
        feed={"title":"Venus atmosphere and cloud sampling","type":"feed",
              "source":"https://example.org/news","weight":8}
        with tempfile.TemporaryDirectory() as tmp:
            db=Studio(tmp)
            try:
                jid=db.create(cfg)
                def run(strict, title):
                    return research.rank(db,cfg | {"require_signals":strict},
                        {"signals":[feed | {"title":title}]},{"questions":[]},
                        jid,planetary.candidates(cfg))["ranking"][0]
                item=run(False,feed["title"])
                self.assertEqual(item["id"], "orbit_venus")
                self.assertEqual(item["context_only"],[feed["title"]])
                self.assertEqual(item["factors"]["interest"],0)
                with self.assertRaises(ValueError):
                    run(True,feed["title"])
                self.assertEqual(run(True,"Venus rotation and length of day")["factors"]["interest"],8)
                self.assertEqual(run(True,"为什么金星自转这么慢")["id"],"orbit_venus")
            finally:
                db.db.close()

    def test_ambiguous_keywords_and_custom_groups(self):
        p={"id":"tilt","tags":["eclipse"],"source":"https://example.org"}
        self.assertEqual(research.relevance(p,"solar eclipse",builtin=True),"context")
        self.assertEqual(research.relevance(p,"lunar eclipse",builtin=True),"terms")
        p=p|{"tags":["Mars"],"signal_terms":[["Mars","火星"],["探测器","rover"]]}
        self.assertIsNone(research.relevance(p,"Marshall rover expedition"))
        self.assertEqual(research.relevance(p,"火星探测器"),"terms")
        self.assertEqual(research.relevance(p,"Mars climate"),"context")
        self.assertEqual(research.relevance(p,"Mars rover",discovery=True),"context")
        self.assertEqual(research.relevance(p,"article",discovery=True,url=p["source"]),"source")

    def test_automatic_observation_join(self):
        now=1800000000
        event={"source":"https://example.org/v","type":"competitor","title":"剪辑","observed_at":now,"views":1200}
        older=event|{"observed_at":now-1800,"views":1000}
        for rows in [[event,older],[older,event]]:
            result,=editorial.social(rows,now)
            self.assertEqual(result["views_per_hour"],400)
            self.assertEqual(result["baseline_at"],now-1800)
        for other in [older|{"observed_at":now-50},older|{"title":"变动"}]:
            self.assertIsNone(editorial.social([event,other],now)[0]["views_per_hour"])
        for bad in [event|{"views":False},event|{"previous_at":now-1800,"previous_views":40},
                    event|{"views":10}]:
            with self.assertRaises(ValueError):
                editorial.social([bad,older],now)
