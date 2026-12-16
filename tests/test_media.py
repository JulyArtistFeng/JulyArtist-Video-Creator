import tempfile
import unittest
from pathlib import Path

import numpy as np

from july import edit, qa
from july.media import RATE, binary, analyze


class MediaChecks(unittest.TestCase):
    def test_alignment(self):
        shots = edit.timing([{"line":"一二三，测试。"}, {"line":"下一段。"}],
                            [np.ones(RATE*2), np.ones(RATE*3)], 24)
        cues = edit.subtitles(shots, 24)
        self.assertEqual(shots[0]["frames"], shots[1]["start"])
        self.assertLess(cues[0][1], cues[-1][0])
        self.assertEqual(edit.clock(61.001), "00:01:01,001")

    def test_silent_and_frozen_streams_are_rejected(self):
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            master = path/"master.mp4"
            cmd = [binary(), "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                   "color=black:s=720x1280:r=24:d=6", "-c:v", "libx264", "-preset", "ultrafast"]
            subprocess.run(cmd + [master], check=True)
            self.assertFalse(qa.inspect(path, [], {"fps":24})["pass"])
            self.assertIsNone(analyze(master)["audio_active"])
            subprocess.run(cmd[:8] + ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono:d=6"]
                           + cmd[8:] + ["-c:a", "aac", master], check=True)
            (path/"captions.srt").write_text("", "utf-8")
            qa.Image.new("RGB", (720,1280)).save(path/"cover.png")
            report = qa.inspect(path, [{"line":"测试", "frames":144, "start":0}],
                                {"fps":24, "width":720})
            for problem in ("frozen_0", "audio_level", "flat_or_black", "captions"):
                self.assertIn(problem, report["errors"])
