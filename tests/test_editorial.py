import unittest
from unittest.mock import Mock
import numpy as np
from july import editorial as e,providers,workflow,audition

class Direction(unittest.TestCase):
    def test_velocity_expires_and_reposts(self):
        now=2000000000
        post=dict(source="https://example.org/1",title="机器人",type="trend",observed_at=now,
                  previous_at=now-3600,previous_views=140,views=1140)
        older=post|{"observed_at":now-200000}
        data=e.social([post,older,post],now)
        self.assertEqual(len(data),1)
        self.assertEqual(data[0]["views_per_hour"],1000)
        self.assertEqual(e.evidence(data+[data[0]|{"source":"https://other.example/a"}]),data[0]["weight"])
        with self.assertRaises(ValueError):
            e.social([post|{"views":120}],now)

    def test_reference(self):
        info={"sample_seconds":12,"segments":[dict(start=1,end=2,audio_active=0)],
            "phases":{"opening":{"motion":4},"body":{"motion":2}},"cuts_in_opening":1,
            "median_segment_s":3,"cut_candidates_s":[2,5]}
        a=e.study(info,"为什么不走？它却停下了。",["怎么拍"])
        self.assertEqual((a["opening_form"],a["pivot_sentences"],a["audience_questions"]),("疑问",[2],1))
        self.assertIsNone(e.study(info,"",[])["opening_form"])
        self.assertTrue(e.fingerprints("这是一个重复出现的长句子")&e.fingerprints("这是一个，重复出现的长句子"))

    def test_pitch_selection_and_rejection(self):
        cfg=workflow.config({"pitch_room":True,"catalog":"unused","models":["local"]})
        shots=[{"label":"证据","camera":"原始镜头"}]*4
        topic=dict(shots=shots,title="问题",hook="为什么？")
        def draft(q):
            return {"lines":[q,"举起灯。","看这里。","还有光。"],
                    "directions":[dict(camera=f"推进镜头{i}",sound="雨声") for i in range(4)]}
        args=({"selected":topic},{"claim":"发光","excerpt":"光"},{"questions":[],"references":[]},cfg)
        router=Mock()
        router.ask.side_effect=[draft("谁在发光？"),draft("灯还亮吗？"),draft("多了90倍？"),dict(winner=1,reason="问句与结尾有呼应")]
        result=providers.script(*args,router)
        self.assertEqual(result["hook"],"灯还亮吗？")
        self.assertEqual(len(result["alternatives"]),2)
        self.assertEqual(providers.storyboard(topic,result)["shots"][1]["camera"],"推进镜头1")
        router.ask.side_effect=[draft("谁在发光？")]*3
        with self.assertRaises(ValueError):providers.script(*args,router)

    def test_camera_changes_near_block_boundary(self):
        from july import media
        from unittest.mock import patch
        frames=np.zeros((320,128,72),dtype=np.uint8)
        frames[128:214]=170
        with patch.object(media,"scan",return_value=frames),patch.object(media,"samples",return_value=np.zeros(128000)):
            report=media.analyze("fixture.mp4")
        self.assertEqual(report["cut_candidates_s"],[6.4,10.7])
        self.assertEqual(report["sample_seconds"],16)
        self.assertEqual(report["segments"][1]["brightness"],170)

    def test_voice_gate(self):
        with self.assertRaises(ValueError):audition.assess(np.zeros(48000))
        high=np.sin(np.arange(48000)*2*np.pi*6000/48000)*.2
        self.assertGreater(audition.assess(high)["high_band_fraction"],.9)
        with self.assertRaises(ValueError):workflow.config({"voices":["recorded","espeak"]})
