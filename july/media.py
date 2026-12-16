"""Shared media transport. Only local files, never remote FFmpeg protocols."""
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import ImageFont

RATE = 48000


def binary():
    return os.getenv("JULY_FFMPEG") or shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()


def command(*args):
    return [binary(), "-nostdin", "-v", "error", "-y", "-protocol_whitelist", "file,pipe",
            *map(str, args)]


def ff(*args, timeout=180):
    return subprocess.run(command(*args), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          timeout=timeout, check=True).stdout


def samples(path, seconds=180, rate=RATE):
    raw = ff("-i", path, "-t", seconds, "-vn", "-ac", 1, "-ar", rate, "-f", "f32le", "pipe:1")
    return np.frombuffer(raw, dtype="<f4")


@lru_cache(maxsize=1)
def font_path():
    paths = [os.getenv("JULY_FONT"), "C:/Windows/Fonts/msyhbd.ttc",
             "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
             "/System/Library/Fonts/PingFang.ttc", "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"]
    for p in paths:
        if p and Path(p).is_file():
            f = ImageFont.truetype(p, 32)
            if bytes(f.getmask("月")) != bytes(f.getmask("空")):
                return p
    raise ValueError("请用 JULY_FONT 指定可用的中文字体")


def scan(path, seconds=180, hz=5):
    raw = ff("-i", path, "-t", seconds, "-an", "-vf", f"fps={hz},scale=72:128",
             "-pix_fmt", "gray", "-f", "rawvideo", "pipe:1")
    frames = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 128, 72)
    if len(frames) < hz:
        raise ValueError("视频过短或无法解码")
    return frames


def analyze(path, transcript="", comments=()):
    """Measure the work itself. Popularity must be independently supplied by its owner."""
    frames = scan(path)
    diffs = np.abs(np.diff(frames.astype(np.float32), axis=0)).mean(axis=(1, 2))
    cuts = [round((i + 1) / 5, 1) for i, v in enumerate(diffs) if v > 28]
    try:
        wave = samples(path, rate=8000)
    except subprocess.CalledProcessError:
        wave = np.array([])
    full = len(wave) // 1600
    rms = np.sqrt((wave[:full*1600].reshape(full, 1600)**2).mean(axis=1))
    return {"file": Path(path).name, "sample_seconds": len(frames) / 5, "sample_cap_s": 180,
            "opening_motion": round(float(diffs[:15].mean()), 3), "cut_candidates_s": cuts,
            "estimated_shot_s": round(len(frames) / (5 * (len(cuts) + 1)), 2),
            "audio_active": round(float((rms > .01).mean()), 3) if full else None,
            "opening_text": transcript.strip()[:65], "ending_text": transcript.strip()[-65:],
            "questions": [s[:90] for s in comments if "?" in s or "？" in s][:8]}
