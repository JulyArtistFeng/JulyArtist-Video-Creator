import unittest
from unittest.mock import patch

import numpy as np

from july.short import flower_check


class InsertReview(unittest.TestCase):
    def test_droop_requires_a_reversal_and_both_markers(self):
        early = np.zeros((320,180,3),np.uint8)
        early[137:150,80:100] = [140,60,24]
        early[155:169,80:100] = [240,156,26]
        late = early[::-1].copy()
        missing = np.zeros_like(early)
        for a,b,expected in [(early,late,True),(late,early,False),(early,early,False),
                             (missing,late,False),(early,missing,False)]:
            with patch("july.short.ff",return_value=a.tobytes()+b.tobytes()):
                self.assertIs(flower_check("test.mp4")["drooped"], expected)
