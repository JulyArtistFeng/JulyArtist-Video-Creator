import importlib.util
import tempfile
import unittest
import wave
from pathlib import Path

import numpy as np

from july.decision import assess, score_mix
from july.short import soundtrack


class DecisionSound(unittest.TestCase):
    def test_breath_has_space_and_preserves_duration(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            soundtrack(folder, 16.5)
            path = folder / "mix.wav"
            score_mix(path)
            with wave.open(str(path), "rb") as f:
                self.assertEqual(f.getnchannels(), 2)
                self.assertEqual(f.getframerate(), 48000)
                self.assertEqual(f.getnframes(), 792000)
                raw = np.frombuffer(f.readframes(f.getnframes()), "<i2")
            x = raw.astype(float).reshape(-1, 2) / 32768
            self.assertLess(abs(x).max(), .84)
            self.assertGreater(x.std(), .02)
            def level(a, b):
                return x[round(48000*a):round(48000*b)].std()
            self.assertLess(level(4.74, 4.91), .75*min(level(4.34, 4.68),level(5.32, 5.70)))


@unittest.skipUnless(importlib.util.find_spec("cv2"), "install .[film] for eye tracking")
class DecisionPose(unittest.TestCase):
    def test_lost_eye_flat_and_clipped_gaze(self):
        def face(y, x=50):
            frame = np.zeros((320, 180, 3), np.uint8)
            frame[y:y+13, x:x+10] = [100, 235, 249]
            frame[y:y+13, 114:124] = [100, 235, 249]
            return frame
        a, b = face(120), face(150)
        self.assertTrue(assess([a,b,b,a])["valid"])
        for bad in (face(150, 114), face(150, 1), a, np.zeros_like(a)):
            self.assertFalse(assess([a,bad,b,a])["valid"])
