"""Local three-second blind screening. Never edits the source or uploads votes."""
import base64
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import media

FPS = 24
N = 3 * FPS
PIXELS = 540 * 960 * 3 // 2


def plan(report, alternative=None, cut=None):
    cuts = report["cut_candidates_s"]
    if cut is None:
        cut = next((t for t in cuts if .75 <= t <= 2.25), 1.5)
    if not .75 <= cut <= 2.25:
        raise ValueError("替换长度应在 0.75 到 2.25 秒之间")
    length = round(cut * FPS)
    if alternative is None:
        # Leave the ending untouched. Prefer an audible contrast, then motion.
        candidates = [s for s in report["segments"][1:-1]
                      if s["start"] >= 3 and s["end"] - s["start"] >= length/FPS + .05
                      and s["contrast"] >= 12 and (s["motion"] or 0) >= .6]
        if not candidates:
            raise ValueError("没有足够长的候选镜头，请指定 --alternative 秒数")
        reference = report["phases"]["opening"]["rms_dbfs"]
        def difference(s):
            level = s["rms_dbfs"]
            delta = abs(level-reference) if level is not None and reference is not None else 0
            return min(delta, 10) + min(s["motion"], 16) / 8
        alternative = max(candidates, key=difference)["start"] + .05
    if not math.isfinite(alternative) or not 3 <= alternative <= report["sample_seconds"]-length/FPS:
        raise ValueError("候选必须在第 3 秒后且完整落在分析范围内")
    return length, round(alternative * FPS)


def frames(source, start, count):
    result = media.ff("-ss", start/FPS, "-i", source, "-an", "-vf",
                      "fps=24,scale=540:960:force_original_aspect_ratio=decrease:force_divisible_by=2,"
                      "pad=540:960:(ow-iw)/2:(oh-ih)/2,setsar=1", "-frames:v", count,
                      "-pix_fmt", "yuv420p", "-f", "rawvideo", "pipe:1")
    if len(result) != PIXELS * count:
        raise ValueError("预览帧数不足")
    return result


def screening(source, output, alternative=None, cut=None):
    source, output = Path(source).resolve(), Path(output)
    if not source.is_file() or output.suffix.lower() != ".html" or output.exists():
        raise ValueError("请选择本地视频和未使用的 .html 输出路径")
    clips, result = compare(source, media.analyze(source), alternative, cut)
    template = Path(__file__).with_name("openings.html").read_text("utf-8")
    page = template.replace("__CLIPS__", json.dumps(clips)).replace("__START__", f"{result['alternate_start_s']:.2f}")
    with output.open("x", encoding="utf-8") as f:
        f.write(page)
    return {"screening":str(output), **result}


def compare(source, report, alternative=None, cut=None):
    length, start = plan(report, alternative, cut)
    original = frames(source, 0, N)
    insert = frames(source, start, length)
    clips, decoded = [], []
    with TemporaryDirectory() as temp:
        folder = Path(temp)
        raw = folder / "video.yuv"
        for i in range(2):
            with raw.open("wb") as stream:
                if i:
                    stream.write(insert)
                    stream.write(memoryview(original)[length*PIXELS:])
                else:
                    stream.write(original)
            movie = folder / f"{i}.mp4"
            # Same audio bed throughout. Force an IDR at the join for independent decoding.
            media.ff("-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", "540x960",
                     "-framerate", FPS, "-i", raw, "-t", 3, "-protocol_whitelist", "file,pipe",
                     "-i", source, "-map", "0:v:0", "-map", "1:a:0?", "-map_metadata", "-1",
                     "-c:v", "libx264", "-crf", 17, "-preset", "veryfast",
                     "-force_key_frames", str(length/FPS), "-c:a", "aac", "-ac", 2,
                     "-ar", 48000, "-b:a", "160k", "-movflags", "+faststart", movie)
            clips.append(base64.b64encode(movie.read_bytes()).decode("ascii"))
            decoded.append(media.scan(movie, seconds=4, hz=FPS))
        if any(len(x) != N for x in decoded):
            raise ValueError("预览时长不一致")
        changes = np.abs(decoded[0].astype(float) - decoded[1]).mean(axis=(1, 2))
        if changes[:length].mean() < 2 or changes[length:].max() > 1:
            raise ValueError("开场差异过小或共同段不一致，请改选镜头")
    return clips, {"alternate_start_s":start/FPS, "replaced_frames":length,
            "same_tail_frames":N-length, "mean_head_delta":round(float(changes[:length].mean()), 3),
            "max_tail_delta":round(float(changes[length:].max()), 3), "state":"review"}
