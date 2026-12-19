import base64
import json
import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from july import media, openings


class Openings(unittest.TestCase):
    def test_selects_contrast_without_revealing_final_shot(self):
        def shot(t, level):
            return dict(start=t, end=t+2, contrast=18, motion=3, rms_dbfs=level)
        report = dict(sample_seconds=12, cut_candidates_s=[1.75, 4, 6, 8, 10],
                      phases={"opening": {"rms_dbfs": -16}},
                      segments=[shot(0,-16),shot(4,-15),shot(6,-22),shot(8,-16),shot(10,-30)])
        self.assertEqual(openings.plan(report), (42,145))
        for start, cut in [(2,1),(11,2),(5,float("nan")),(float("inf"),1),(6,.3)]:
            with self.assertRaises(ValueError):
                openings.plan(report, start, cut)
        report["segments"] = report["segments"][:2]
        with self.assertRaises(ValueError):
            openings.plan(report)

    def test_same_audio_and_common_tail(self):
        with TemporaryDirectory() as root:
            master, page = Path(root)/"master.mp4", Path(root)/"test.html"
            subprocess.run([media.binary(), "-v", "error", "-f", "lavfi", "-i",
                            "testsrc2=s=180x320:r=24:d=6", "-f", "lavfi", "-i",
                            "sine=frequency=440:duration=6", "-c:v", "libx264", "-c:a", "aac", master],
                           check=True)
            info = openings.screening(master, page, alternative=4, cut=1.75)
            self.assertEqual(info["same_tail_frames"], 30)
            self.assertLessEqual(info["max_tail_delta"], 1)
            clips = json.loads(page.read_text("utf-8").split("const sources=")[1].split(",v=")[0])
            audio = []
            for i, data in enumerate(clips):
                file = Path(root)/f"{i}.mp4"
                file.write_bytes(base64.b64decode(data))
                audio.append(media.samples(file).tobytes())
            self.assertEqual(len(audio), 2)
            self.assertTrue(audio[0])
            self.assertEqual(*audio)
            with self.assertRaises(ValueError):
                openings.screening(master, page, 4, 1)
