import unittest
from july import speech, workflow


class VoiceReview(unittest.TestCase):
    def test_decimal_and_integer_readings(self):
        self.assertEqual(speech.expand("24.6小时，117天，18天，10477圈"),
                         "二十四点六小时，一百一十七天，十八天，一万零四百七十七圈")
        self.assertEqual(speech.mandarin(1010),"一千零一十")
        self.assertEqual(speech.mandarin(15),"十五")
        with self.assertRaises(ValueError):
            speech.expand("123456789")

    def test_critical_quantity_overrides_a_small_character_error(self):
        original=["绕太阳一圈要225天。"]
        self.assertTrue(speech.compare(original,["绕太阳一圈要二百二十五天"])["pass"])
        bad=speech.compare(original,["绕太阳一圈要二百二十六天"])
        self.assertLess(bad["shots"][0]["cer"],.25)
        self.assertFalse(bad["pass"])
        self.assertFalse(speech.compare(original,[""])["pass"])
        self.assertFalse(speech.compare(["先走18天再走117天"],["先走一百一十七天再走十八天"])["pass"])
        with self.assertRaises(ValueError):
            speech.compare(original,[])

    def test_no_unverified_instrumental_substitute(self):
        with self.assertRaises(ValueError):
            workflow.config({"verify_speech":True,"score_only":True})
