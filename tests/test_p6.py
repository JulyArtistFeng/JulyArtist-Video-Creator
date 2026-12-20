import unittest

import numpy as np

from july import lab, workflow, media
from tools.p6 import score


class ExperimentTests(unittest.TestCase):
    def test_many_cases(self):
        outcomes = {key: set() for key in lab.KINDS}
        for seed in range(60):
            for topic in lab.propose(seed):
                take = lab.develop(topic)
                self.assertEqual(len(take["shots"]), 5)
                answer = lab.fact(take)["answer"]
                outcomes[take["kind"]].add(answer)
                self.assertIn(str(answer), take["shots"][-1]["line"])
                with self.assertRaises(ValueError):
                    lab.fact(take | {"answer": "wrong"})
        self.assertEqual(outcomes, {"beats": {2, 3, 4, 5}, "neighbours": {"青", "粉"},
                                    "sprint": {"金车胜", "青车胜", "同时冲线"}})

    def test_audio_spectrum(self):
        topic = lab.develop(lab.propose(7)[0])
        signal = lab.music(144000, [0, 24000, 48000], topic["shots"])
        def peaks(samples):
            return set(np.where(abs(np.fft.rfft(samples)) > 100)[0])
        self.assertEqual(peaks(signal[:48000]), {294})
        self.assertEqual(peaks(signal[-48000:]), {294, 297})

    def test_live_frames(self):
        for item in lab.propose(37):
            shot = lab.develop(item)["shots"][3]
            a = lab.picture(shot, .1, 1.)
            b = lab.picture(shot, .8, 2.)
            self.assertEqual(a.size, (720, 1280))
            self.assertFalse(np.array_equal(a, b))

    def test_conflicts(self):
        for extra in ({"seed": True}, {"observatory": True}, {"model_music": True}):
            with self.assertRaises(ValueError):
                workflow.config({"experiments": True, **extra})

    def test_graphics_require_both_regions(self):
        frames = np.zeros((100,128,72), dtype=np.uint8)
        frames[20:,:32] = 120
        frames[60:,-32:] = 120
        self.assertEqual(media.graphic_changes(frames,20), [])
        frames[62:,:32] = 0
        self.assertEqual(media.graphic_changes(frames,20), [3.1])

    def test_one_to_one(self):
        self.assertEqual(score([1, 2, 3], [.9, 1.05, 2.2, 3.01]), dict(tp=2, fp=2, fn=1))
        self.assertEqual(score([1, 1.1], [1.05]), dict(tp=1, fp=0, fn=1))
        self.assertEqual(score([1], []), dict(tp=0, fp=0, fn=1))
