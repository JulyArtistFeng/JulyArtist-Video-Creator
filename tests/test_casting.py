import unittest
import io
import wave
import numpy as np

from july import casting, workflow
from july.media import RATE


class Casting(unittest.TestCase):
    def test_profile_respects_selection_and_prevents_voice_substitution(self):
        cfg=workflow.config(casting.prepare({"sid":64,"speed":.98}))
        self.assertEqual(cfg["voices"],["kokoro"])
        self.assertTrue(cfg["verify_speech"])
        with self.assertRaises(ValueError):
            workflow.config(cfg | {"voices":["kokoro","espeak"]})
        for value in ({"sid": True,"speed":1},{"sid":12,"speed":float("nan")},
                      {"sid":12,"speed":1.0,"file":"other"}):
            with self.assertRaises(ValueError):
                casting.prepare(value)

    def test_preview_and_recognizer_share_boundaries(self):
        tone=np.sin(np.arange(RATE)*2*np.pi*440/RATE)*.5
        raw, timeline, levels=casting.sample([tone]*3)
        with wave.open(io.BytesIO(raw)) as f:
            self.assertEqual(f.getnframes(),sum(x["frames"] for x in timeline))
        self.assertEqual(timeline[1]["start"],timeline[0]["frames"])
        self.assertEqual(levels["clipped_samples"],0)
