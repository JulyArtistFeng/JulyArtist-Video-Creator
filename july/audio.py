"""Speech providers, a deterministic score and a sidechain-style dialogue mix."""
import json
import os
import subprocess
import wave

import numpy as np

from .media import RATE, samples

# The script is constant. Utterances and paths are data read from a UTF-8 file.
SAPI = r"""
$ErrorActionPreference='Stop'
$v=New-Object -ComObject SAPI.SpVoice
$v.Rate=2
$lines=Get-Content -LiteralPath 'lines.json' -Encoding UTF8 -Raw | ConvertFrom-Json
$i=0
foreach ($line in $lines) {
  $stream=New-Object -ComObject SAPI.SpFileStream
  $stream.Open((Join-Path $pwd ("v"+$i+".wav")),3,$false)
  try {
    $v.AudioOutputStream=$stream
    if ($v.Voice.GetAttribute('Language') -notmatch '(^|;)0?804(;|$)') {
      $v.Voice=$v.GetVoices('Language=804').Item(0)
    }
    [void]$v.Speak($line,16)
  } finally { $stream.Close() }
  $i++
}
"""


def voice(folder, lines, engine, custom=None, profile=None):
    paths = [folder / f"v{i}.wav" for i in range(len(lines))]
    if engine == "recorded":
        from .audition import recorded
        credit=recorded(paths,lines)
        (folder/"narrator.txt").write_text(credit,"utf-8")
    elif engine == "kokoro":
        from .speech import synthesize
        synthesize(paths,lines,**(profile or {}))
    elif engine == "sapi":
        (folder / "lines.json").write_text(json.dumps(lines, ensure_ascii=False), "utf-8")
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", SAPI],
                       cwd=folder, capture_output=True, check=True, timeout=130)
    elif engine == "espeak":
        for path, line in zip(paths, lines):
            subprocess.run(["espeak-ng", "-v", "cmn", "-s", "250", "-w", str(path), "--stdin"],
                           input=line.encode(), capture_output=True, timeout=40, check=True)
    elif engine == "piper":
        for path, line in zip(paths, lines):
            subprocess.run(["piper", "--model", os.environ["JULY_PIPER_MODEL"], "--output_file", str(path)],
                           input=line.encode(), capture_output=True, timeout=90, check=True)
    elif engine == "custom":
        for i, line in enumerate(lines):
            custom("voice", {"line": line}, paths[i])
    else:
        raise ValueError("未知配音供应商")
    return load_clips(paths)


def load_clips(paths):
    clips = []
    for path in paths:
        a = samples(path, 20)
        nz = np.flatnonzero(np.abs(a) > .009)
        if len(nz) < 500 or not .3 < len(a) / RATE < 16:
            raise ValueError("旁白无效")
        a = a[max(0, nz[0]-1800):nz[-1]+3600]
        clips.append(a * min(.82 / np.max(np.abs(a)), .132 / np.sqrt(np.mean(a*a))))
    return clips


def score(n, cues):
    """Original bell motif over a changing bed, with a short filtered sweep for each cut."""
    t = np.arange(n, dtype=np.float32) / RATE
    music = np.zeros(n, dtype=np.float32)
    rng = np.random.default_rng(71)
    for j, start in enumerate(range(0, n, RATE * 3)):
        k = min(n - start, RATE * 5)
        x = t[:k]
        env = np.minimum(x * 2, 1) * np.exp(-.6*x)
        for f in [(110, 164.81, 246.94), (87.31, 130.81, 220), (98, 146.83, 246.94),
                  (82.41, 123.47, 196)][j % 4]:
            music[start:start+k] += .074 * env * np.sin(2*np.pi*f*x + .2*np.sin(4*x))
    for j, idx in enumerate(cues):
        k = min(n - idx, RATE * 2)
        x = t[:k]
        f = [659.26, 493.88, 440, 587.33, 739.99, 880][j % 6]
        ring = np.sin(2*np.pi*f*x) + .36*np.sin(2*np.pi*f*2.002*x)
        sweep = np.sin(2*np.pi*(130*x + 100*(1-np.exp(-4*x))))
        air = np.convolve(rng.normal(size=k), np.ones(18)/18, mode="same")
        music[idx:idx+k] += np.minimum(1, 100*x) * (
            .105*ring*np.exp(-4*x) + (.09*sweep + .20*air)*np.exp(-13*x))
    return music


def soundtrack(n, cues, shots):
    """Original timepiece motif with scene-synchronous ticks and a resolving chord."""
    bed = score(n,cues)*.38
    rng = np.random.default_rng(525)
    for cue,sh in zip(cues,shots,strict=True):
        action=sh.get("action","")
        beat={"spin":.38,"duel":.33,"dawn":1.32}.get(action,.66)
        for k,start in enumerate(range(cue,n,int(beat*RATE))):
            if k*beat>sh["speech_s"]+.25:
                break
            size=min(n-start,int(RATE*1.7))
            t=np.arange(size)/RATE
            pitch=[329.63,440,493.88,659.26,587.33,493.88,440,293.66][k%8]
            if action=="answer":
                pitch=[220,277.18,329.63,440][k%4]
            attack=np.minimum(1,t*125)
            bell=np.sin(2*np.pi*pitch*t)+.23*np.sin(2*np.pi*pitch*2.003*t)
            click=rng.normal(0,.17,size)*np.exp(-t*210)
            bed[start:start+size] += attack*(.077*bell*np.exp(-t*3.2)+click)
        if action in ("dawn","arrival","answer"):
            size=min(n-cue,3*RATE)
            t=np.arange(size)/RATE
            bed[cue:cue+size]+=.088*np.sin(np.pi*t/3)**2*np.sin(2*np.pi*(55*t+6*t*t))
    return bed


def mix(folder, shots, clips, fps, music_file=None, repair=False):
    n = sum(s["frames"] for s in shots) * RATE // fps
    cues = [s["start"] * RATE // fps for s in shots]
    from . import lab
    music = lab.music(n,cues,shots) if shots[0]["scene"]=="lab" else samples(music_file,n/RATE+1) if music_file else (
        soundtrack(n,cues,shots) if clips is None or shots[0]["scene"]=="observatory" else score(n,cues))
    if len(music) < n or not np.isfinite(music).all() or not music.any():
        raise ValueError("配乐长度或内容无效")
    music = music[:n] * (.22 / max(.22, np.abs(music).max()))
    out = np.zeros(n, dtype=np.float32)
    level = .06 if repair else .30
    duck = np.ones(n, dtype=np.float32)
    for start, clip in (zip(cues,clips,strict=True) if clips is not None else ()):
        a = start + int(.14*RATE)
        b = a + len(clip)
        out[a:b] = clip
        duck[start:a] = np.linspace(1., level, a-start)
        duck[a:b] = level
        stop = min(n, b + RATE//4)
        duck[b:stop] = np.linspace(level, 1., stop-b)
    out += music * duck * (.6 if repair else 1.)
    fade = RATE//3
    out[-fade:] *= np.linspace(1, 0, fade)
    out *= min(.9 / np.abs(out).max(), .106 / np.sqrt(np.mean(out*out)))
    with wave.open(str(folder / "mix.wav"), "wb") as f:
        f.setparams((1, 2, RATE, 0, "NONE", ""))
        f.writeframes((np.clip(out, -.94, .94) * 32767).astype("<i2").tobytes())
