"""Mandarin auditions. Only repeated listening can decide artistic suitability."""
import argparse
import base64
import io
import json
import random
import wave
from pathlib import Path

import numpy as np

from . import audio, audition, speech
from .media import RATE
from .storage import save

LINES = ["最后一格电，你会留给谁？", "它低下头，看见一朵快要枯萎的花。", "灯灭了。可雨里，又亮起了一点光。"]
SPEAKERS = (3, 26, 41, 64, 82, 94)


def profile(data):
    if not isinstance(data, dict) or set(data) != {"sid", "speed"}:
        raise ValueError("音色设置仅接受 sid 和 speed")
    if type(data["sid"]) is not int or not 0 <= data["sid"] < 256:
        raise ValueError("音色编号无效")
    if type(data["speed"]) not in (float, int) or not .8 <= data["speed"] <= 1.2:
        raise ValueError("语速必须在 0.8 到 1.2 之间")
    return data.copy()


def prepare(data):
    choice = profile(data)
    return {"voice_profile": choice, "score_only": False, "voices": ["kokoro"],
            "verify_speech": True, "voice_mastering": True}


def sample(clips):
    chunks, timeline = [], []
    start = 0
    for clip, line, gap in zip(clips, LINES, (.43, .56, .28), strict=True):
        tail = np.zeros(round(gap*RATE), dtype="f")
        duration = len(clip) + len(tail)
        timeline.append({"start":start, "frames":duration, "line":line})
        chunks.extend((clip, tail))
        start += duration
    sound = np.concatenate(chunks)
    sound *= min(.78/np.max(abs(sound)), .095/np.sqrt(np.mean(sound**2)))
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, RATE, 0, "NONE", ""))
        out.writeframes((sound*32767).astype("<i2").tobytes())
    return buf.getvalue(), timeline, audition.assess(sound)


def evaluate(root, choice):
    folder = root / str(choice["sid"])
    folder.mkdir()
    paths = [folder/f"v{i}.wav" for i in range(len(LINES))]
    speech.synthesize(paths, LINES, **choice)
    clips = [audition.soften(x) for x in audio.load_clips(paths)]
    raw, timing, levels = sample(clips)
    file = folder / "performance.wav"
    file.write_bytes(raw)
    audit = speech.inspect(file, timing, RATE)
    eligible = audit["pass"] and not levels["clipped_samples"]
    return {"profile":choice, "audit":audit, "levels":levels, "eligible":eligible,
            "audio":base64.b64encode(raw).decode()}


def build(root, speakers=SPEAKERS, speed=.98):
    choices = [profile({"sid":x, "speed":speed}) for x in speakers]
    if not 2 <= len(set(speakers)) == len(choices) <= 12:
        raise ValueError("选择 2 到 12 个不同音色")
    root.mkdir(parents=True, exist_ok=False)
    takes = [evaluate(root, x) for x in choices]
    random.SystemRandom().shuffle(takes)
    metadata = [{k:v for k,v in take.items() if k != "audio"} for take in takes]
    save(root/"results.json", metadata)
    page = Path(__file__).with_name("casting.html").read_text("utf-8")
    payload = json.dumps(takes, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
    (root/"listen.html").write_text(page.replace("__TAKES__", payload), "utf-8")
    return {"total":len(takes), "eligible":sum(x["eligible"] for x in takes),
            "file":str(root/"listen.html")}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--sid", type=int, nargs="+", default=SPEAKERS)
    parser.add_argument("--speed", type=float, default=.98)
    args = parser.parse_args()
    print(build(args.output, args.sid, args.speed))
