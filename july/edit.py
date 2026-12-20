"""Time narration first, then composite individual moving shots at the final cadence."""
import math
import re
import subprocess
from contextlib import contextmanager

from PIL import Image, ImageDraw, ImageOps

from .media import RATE, command
from . import observatory
from .sky import GOLD, ICE, WHITE, diagram, label


def timing(shots, clips, fps):
    start = 0
    result = []
    for i, (shot, clip) in enumerate(zip(shots, clips, strict=True)):
        hold = .65 if i == len(shots)-1 else .31
        frames = max(round(1.55*fps), math.ceil((len(clip)/RATE+.14+hold)*fps))
        result.append(shot | {"start": start, "frames": frames, "speech_s": round(len(clip)/RATE, 3)})
        start += frames
    return result


def split(line):
    parts = [s for s in re.split("[，。！？、；：]", line) if s]
    out = []
    for p in parts:
        if out and len(out[-1])+len(p) < 12:
            out[-1] += "，" + p
        elif len(p)<=12:
            out.append(p)
        else:
            while len(p)>12:
                center=min(11,len(p)//2)
                def cost(pos):
                    cut_number=p[pos-1].isascii() and (p[pos].isascii() or p[pos] in "天年圈小")
                    return (100*cut_number + abs(center-pos)
                            -3*int(p[pos] in "却要约从才再只自能也又已就")
                            +3*int(p[pos-1] in "约的把从第地"))
                k=min(range(4,min(13,len(p)-2)),key=cost)
                out.append(p[:k])
                p=p[k:]
            out.append(p)
    if not out:
        raise ValueError("空字幕")
    return out


def clock(sec):
    m, ms = divmod(round(sec*1000), 1000)
    h, m = divmod(m, 3600)
    m, s = divmod(m, 60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def subtitles(shots, fps):
    cues = []
    for sh in shots:
        chunks = split(sh["line"])
        total = sum(map(len, chunks))
        elapsed = sh["start"]/fps + .075
        for chunk in chunks:
            end = elapsed + (sh["speech_s"]+.18)*len(chunk)/total
            cues.append((elapsed, end, chunk))
            elapsed = end
    return cues


@contextmanager
def writer(folder, size, fps):
    args = command("-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}",
                   "-r", fps, "-i", "pipe:0", "-i", folder / "mix.wav", "-map", "0:v", "-map", "1:a",
                   "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", 17,
                   "-threads", 4, "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart",
                   folder / "master.mp4")
    with (folder/"encoder.log").open("wb") as log:
        p = subprocess.Popen(args, stdin=subprocess.PIPE, stderr=log)
        try:
            yield p.stdin
            p.stdin.close()
            if p.wait(timeout=120):
                raise RuntimeError("编码失败")
        finally:
            if p.poll() is None:
                p.kill()
                p.wait()
            p.stdin.close()


def read_clip(path, fps, frames, offset=0):
    proc = subprocess.Popen(command("-ss", float(offset), "-i", path, "-an", "-vf",
        f"fps={fps},scale=720:1280:force_original_aspect_ratio=increase,crop=720:1280",
        "-frames:v", frames, "-pix_fmt", "rgb24", "-f", "rawvideo", "pipe:1"),
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    try:
        for _ in range(frames):
            data = proc.stdout.read(720*1280*3)
            if len(data) != 720*1280*3:
                raise ValueError("镜头不足以覆盖旁白")
            yield Image.frombytes("RGB", (720,1280), data)
    finally:
        if proc.poll() is None:
            proc.kill()
        proc.wait()
        proc.stdout.close()


def overlay(im, topic, sh, i, u, progress, caption, cover=False):
    if sh["scene"]=="lab":
        from .lab import layout
        return layout(im,topic,sh,i,u,progress,caption,cover)
    if sh["scene"]=="observatory":
        return observatory.layout(im,topic,sh,i,u,progress,caption,cover)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle((54, 87, 64, 111), 4, GOLD)
    label(d, (82, 98), topic["series"], 23, ICE, "lm", 340)
    label(d, (625, 98), f"{i+1:02}  /  {len(topic['shots']):02}", 21, ICE, "rm")
    d.line((55, 137, 630, 137), (185, 219, 235, 76), 2)
    d.line((55, 137, 55+575*progress, 137), GOLD, 3)
    title = topic["hook"] if i == 0 else sh["label"]
    label(d, (348, 216+int(15*(1-u)**6)), title, 68 if i == 0 else 51, GOLD if i == 0 else WHITE)
    if caption:
        d.rounded_rectangle((47, 944, 645, 1040), 26, (2,7,20,176))
        label(d, (346, 990), caption, 43, WHITE, width=570)
    footer = "AI 辅助制作" if sh["scene"] == "clip" else "轨道示意 · 非等比例    /    AI 辅助制作"
    label(d, (344, 1097), footer, 20, ICE)
    return im


def render(folder, topic, shots, cfg, assets, repair=False):
    fps, width = cfg["fps"], cfg["width"]
    size = (width, width*16//9)
    cues = subtitles(shots, fps)
    srt = "".join(f"{i}\n{clock(a)} --> {clock(b)}\n{s}\n\n"
                  for i, (a,b,s) in enumerate(cues, 1))
    (folder/"captions.srt").write_text(srt, "utf-8")
    total = sum(sh["frames"] for sh in shots)
    with writer(folder, size, fps) as out:
        for i, sh in enumerate(shots):
            frames = sh["frames"]
            external = assets.get(str(i))
            src = read_clip(external, fps, frames, sh.get("offset",0)) if external else None
            try:
                for j in range(frames):
                    u = j / (frames-1)
                    t = (sh["start"]+j)/fps
                    if src:
                        base = next(src)
                    elif sh["scene"]=="lab":
                        from .lab import picture
                        base=picture(sh,u,t)
                    elif sh["scene"]=="observatory":
                        base = observatory.picture(sh,u,t)
                    else:
                        base = diagram(sh["scene"], u*u*(3-2*u), t)
                    if external:
                        base = ImageOps.autocontrast(base, cutoff=.2, preserve_tone=True) if repair else base
                    if i == 0 and j == frames//2:
                        still = base.copy()
                        if assets.get("cover"):
                            still = ImageOps.fit(Image.open(assets["cover"]).convert("RGB"), (720,1280))
                        overlay(still, topic, sh, i, u, 1, topic["title"], True).save(folder/"cover.png")
                    cap = next((c for a,b,c in cues if a <= t < b), "")
                    im = overlay(base, topic, sh, i, u, (t*fps+1)/total, cap)
                    if size != im.size:
                        im = im.resize(size, Image.Resampling.LANCZOS)
                    out.write(im.tobytes())
            finally:
                if src:
                    src.close()
