"""Shared media transport. Only local files, never remote FFmpeg protocols."""
import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import ImageFont

RATE = 48000


def binary():
    exe = os.getenv("JULY_FFMPEG") or shutil.which("ffmpeg")
    if exe:
        return exe
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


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


def graphic_changes(frames, hz):
    """Detect paired changes of title and caption, separately from camera cuts."""
    def changes(zone):
        return np.concatenate([np.abs(np.diff(zone[i:i+129].astype("f"),axis=0)).mean(axis=(1,2))
                               for i in range(0,len(zone)-1,128)])
    top = changes(frames[:, :32])
    bottom = changes(frames[:, -32:])
    radius = max(1,round(.2*hz))
    paired = np.array([min(value, bottom[max(0,i-radius):i+radius+1].max())
                       for i,value in enumerate(top)])
    return cut_times(paired * 4, hz)


def analyze(path, transcript="", comments=(), seconds=180, hz=20):
    """Measure the work itself. Popularity must be independently supplied by its owner."""
    if not 1 <= seconds <= 300:
        raise ValueError("分析时长必须在 1 到 300 秒之间")
    if hz not in (5,20):
        raise ValueError("采样率仅支持 5 或 20")
    frames = scan(path, seconds=seconds,hz=hz)
    # Bound temporary memory on long references. Keep adjacent pairs across block boundaries.
    diffs=np.concatenate([np.abs(np.diff(frames[i:i+129].astype("f"),axis=0)).mean(axis=(1,2))
                          for i in range(0,len(frames)-1,128)])
    cuts = cut_times(diffs,hz)
    windows = [0.0, *cuts, len(frames)/hz]
    timeline = []
    for a,b in zip(windows,windows[1:]):
        segment = frames[round(a*hz):round(b*hz)]
        timeline.append({"start":a,"end":b,"brightness":round(float(segment.mean()),2),
                         "contrast":round(float(segment.std()),2)})
    try:
        wave = samples(path, seconds=seconds, rate=8000)
    except subprocess.CalledProcessError:
        wave = np.array([])
    full = len(wave) // 1600
    rms = np.sqrt((wave[:full*1600].reshape(full, 1600)**2).mean(axis=1))
    def stats(a,b):
        i,j=round(a*5),round(b*5)
        level=rms[i:j]
        changes=diffs[round(a*hz):round(b*hz)-1]
        return {"motion":round(float(changes.mean()),3) if changes.size else None,
                "audio_active":round(float((level>.01).mean()),3) if level.size else None,
                "rms_dbfs":round(10*np.log10(max(float((level**2).mean()),1e-12)),2)
                            if level.size else None}
    for item in timeline:
        item.update(stats(item["start"],item["end"]))
    duration=len(frames)/hz
    phases={"opening":stats(0,min(duration,3)), "tail":stats(max(0,duration-3),duration)}
    if duration>6:
        phases["body"]=stats(3,duration-3)
    return {"file": Path(path).name, "sample_seconds": duration, "sample_cap_s": seconds,
            "sample_hz":hz,"phases":phases, "median_segment_s":round(float(np.median(np.diff(windows))),2),
            "opening_motion": phases["opening"]["motion"], "cut_candidates_s": cuts,
            "graphic_changes_s": graphic_changes(frames,hz), "segments": timeline, "cuts_in_opening": sum(s <= 3 for s in cuts),
            "estimated_shot_s": round(duration / (len(cuts) + 1), 2),
            "audio_active": round(float((rms > .01).mean()), 3) if full else None,
            "opening_text": transcript.strip()[:65], "ending_text": transcript.strip()[-65:],
            "questions": [s[:90] for s in comments if "?" in s or "？" in s][:8]}

def cut_times(diffs, hz=5):
    """Local contrast change is a candidate cut, never ground truth."""
    found = []
    for i,v in enumerate(diffs):
        window = diffs[max(0,i-hz):i+hz+1]
        median = np.median(window)
        threshold = max(6., median*2.6, median+4*np.median(np.abs(window-median)))
        if v <= threshold:
            continue
        if found and (i-found[-1])/hz < .55:
            if v > diffs[found[-1]]:
                found[-1] = i
        else:
            found.append(i)
    return [round((i+1)/hz,2) for i in found]
