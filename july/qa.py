"""Read the deliverable independently. The renderer cannot self-certify a job."""
import re
import subprocess

import numpy as np
from PIL import Image

from .media import RATE, command, ff, samples, scan
from .storage import digest


def inspect(folder, shots, cfg):
    path = folder / "master.mp4"
    fps = cfg["fps"]
    expected = sum(s["frames"] for s in shots) / fps
    errors = []
    # Decode through the final frame. File metadata alone cannot detect a truncated stream.
    proc = subprocess.run(command("-v", "info", "-xerror", "-i", path, "-map", "0:v:0",
                          "-map", "0:a:0", "-f", "null", "-"), capture_output=True, timeout=180)
    info = proc.stderr.decode(errors="replace").split("Output #")[0]
    fmt = re.search(r"Video: h264[^\n]*?yuv420p[^\n]*?(\d{3,4})x(\d{3,4})[^\n]*?([\d.]+) fps", info)
    if proc.returncode or not fmt or "Audio: aac" not in info:
        return {"pass": False, "errors": ["stream_decode_or_codec"]}
    w, h, rate = map(float, fmt.groups())
    if w*16 != h*9 or w != cfg["width"] or w < 720 or rate != fps or rate < 24:
        errors.append("format")
    v = scan(path, seconds=expected+3, hz=8)
    a = samples(path, expected+3)
    runtime = len(v)/8
    if abs(runtime-expected) > .14 or abs(len(a)/RATE-runtime) > .15 or not 6 <= runtime <= 120:
        errors.append("sync_or_duration")
    if not len(a) or not np.isfinite(a).all():
        return {"pass": False, "errors": errors + ["no_audio"]}
    peak = float(np.max(np.abs(a)))
    rms = float(np.sqrt(np.mean(a**2)))
    if peak >= .998 or rms < .017 or rms > .25:
        errors.append("audio_level")
    center = v[:, 30:90, 7:64].astype("f")
    if (center.std(axis=(1, 2)) < 3).mean() > .10:
        errors.append("flat_or_black")
    stats = []
    for i, s in enumerate(shots):
        start, end = s["start"]/fps, (s["start"]+s["frames"])/fps
        scene = center[round(start*8)+1:round(end*8)-1]
        motion = np.abs(np.diff(scene, axis=0)).mean(axis=(1,2))
        activity = float((motion > .45).mean()) if len(motion) else 0.
        if activity < .35:
            errors.append(f"frozen_{i}")
        sound = a[int(start*RATE):int(end*RATE)]
        if not len(sound) or float(np.sqrt(np.mean(sound**2))) < .011:
            errors.append(f"silent_{i}")
        stats.append({"shot": i, "moving_fraction": round(activity, 3)})
    srt = (folder/"captions.srt").read_text("utf-8")
    visible = "".join(s.split("\n",2)[-1] for s in srt.strip().split("\n\n"))
    clean = lambda x: re.sub(r"\W+", "", x)
    if clean(visible) != clean("".join(s["line"] for s in shots)):
        errors.append("captions")
    if not caption_times(srt, shots, fps):
        errors.append("caption_timing")
    with Image.open(folder/"cover.png") as art:
        if art.size != (720,1280):
            errors.append("cover")
        art.verify()
    if not errors:
        contact_sheet(folder,shots,fps)
    return {"pass": not errors, "errors": errors, "sha256": digest(path),
            "width": w, "height": h, "fps": rate, "seconds": runtime,
            "audio_seconds": round(len(a)/RATE, 3), "rms": round(rms, 4), "peak": round(peak, 4),
            "motion": stats, "scope": "technical_only", "human_review_required": True}


def caption_times(srt, shots, fps):
    """Reconcile each subtitle with exactly one shot and its narration."""
    def parse(text):
        if not re.fullmatch(r"\d\d:[0-5]\d:[0-5]\d,\d{3}", text):
            raise ValueError("SRT timestamp")
        h,m,s,ms = map(int,re.split("[:,]",text))
        return 3600*h+60*m+s+ms/1000

    blocks = srt.strip().split("\n\n")
    seen = [""]*len(shots)
    last = 0.
    try:
        for n, block in enumerate(blocks,1):
            idx, span, line = block.split("\n",2)
            start,end = map(parse,span.split(" --> "))
            if idx != str(n) or start < last or end <= start or not line.strip():
                return False
            matches = [k for k,s in enumerate(shots) if s["start"]/fps-.001 <= start
                       and end <= (s["start"]+s["frames"])/fps+.001]
            if len(matches)!=1:
                return False
            seen[matches[0]] += line
            last = end
    except ValueError:
        return False
    clean = lambda s:re.sub(r"\W+","",s)
    return bool(shots) and all(clean(line)==clean(shot["line"]) for line,shot in zip(seen,shots))


def contact_sheet(folder, shots, fps):
    """Seek into the encoded master, not a template or an estimated constant shot length."""
    sheet = Image.new("RGB",(180*len(shots),320))
    for i,shot in enumerate(shots):
        when = (shot["start"]+shot["frames"]/2)/fps
        rgb = ff("-ss",when,"-i",folder/"master.mp4","-an","-frames:v",1,
                 "-vf","scale=180:320","-pix_fmt","rgb24","-f","rawvideo","pipe:1")
        sheet.paste(Image.frombytes("RGB",(180,320),rgb),(180*i,0))
    sheet.save(folder/"contact.jpg",quality=94)
