import unittest

import numpy as np

from july import media, qa


class IndependentReview(unittest.TestCase):
    def test_motion_change_not_double_counted(self):
        diffs = np.array([1,2,1,11,14,2,1,1,1,19,1,1,2],dtype="f")
        self.assertEqual(media.cut_times(diffs),[1.,2.])
        self.assertEqual(media.cut_times(np.full(30,25)),[])

    def test_captions_cannot_cross_or_overlap(self):
        shots = [{"frames":24,"start":0,"line":"第一句。"},{"frames":24,"start":24,"line":"第二句。"}]
        good = "1\n00:00:00,050 --> 00:00:00,940\n第一句\n\n2\n00:00:01,050 --> 00:00:01,950\n第二句\n"
        self.assertTrue(qa.caption_times(good,shots,24))
        for bad in [good.replace("00,940","01,070"),good.replace("01,950","01,040"),
                    good.replace("第一","第三"),good.replace("01,050","00,970")]:
            self.assertFalse(qa.caption_times(bad,shots,24))
