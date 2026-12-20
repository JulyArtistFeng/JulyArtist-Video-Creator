"""Lay one approved line over an existing cut, with sample-based ducking and no video transcode."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
import wave

import numpy as np

from . import media
from .storage import digest, save


def duck(stereo, line, start):
    rate = media.RATE
    a = round(start * rate)
    b = a + len(line)
    if a < 0 or b > len(stereo) or not rate//3 <= len(line) <= rate*15:
        raise ValueError("旁白长度或起点超出时间线")
    if not np.isfinite(line).all() or not np.isfinite(stereo).all():
        raise ValueError("音频数据无效")
    energy = np.sqrt(np.mean(line**2))
    if energy < .002 or np.max(abs(line)) > .998:
        raise ValueError("旁白静音或削波，需先复核")
    gain = min(.121/energy, .59/np.max(abs(line)))
    lo, hi = max(0,a-round(rate*.12)), min(b+round(rate*.42), len(stereo))
    output = stereo.copy()
    x = np.arange(lo,hi)
    ramp = np.minimum((x-lo)/max(1,a-lo), (hi-x)/max(1,hi-b))
    output[lo:hi] *= (1-.72*np.sin(np.clip(ramp,0,1)*np.pi/2)**2)[:,None]
    edge = np.ones(len(line))
    edge[:480] = np.linspace(0,1,480)
    edge[-480:] = edge[:480][::-1]
    output[a:b] += (line*gain*edge)[:,None]
    output *= min(1,.90/max(.01,float(abs(output).max())))
    return output


def overlay(source, recording, folder, start, credit):
    if not credit.strip() or not 0 <= start <= 120:
        raise ValueError("请提供旁白署名和有效时间")
    source, recording = source.resolve(), recording.resolve()
    raw = media.ff("-i",source,"-t",121,"-vn","-ac",2,"-ar",media.RATE,"-f","f32le","pipe:1")
    stereo = np.frombuffer(raw,"<f4").reshape(-1,2)
    if not 1 <= len(stereo)/media.RATE <= 120.05:
        raise ValueError("支持 1 到 120 秒有声作品")
    line = media.samples(recording,seconds=16)
    mixed = duck(stereo, line, start)
    folder.mkdir(parents=True,exist_ok=False)
    with TemporaryDirectory() as temp:
        track = Path(temp)/"mix.wav"
        with wave.open(str(track),"wb") as stream:
            stream.setparams((2,2,media.RATE,0,"NONE",""))
            stream.writeframes((mixed*32767).astype("<i2").tobytes())
        movie = folder/"preview.mp4"
        media.ff("-i",source,"-protocol_whitelist","file,pipe","-i",track,"-map","0:v:0","-map","1:a:0",
                 "-c:v","copy","-c:a","aac","-b:a","192k","-map_metadata","-1","-movflags","+faststart",movie)
    decoded = media.samples(movie,seconds=121)
    if (abs(len(decoded)-len(stereo)) > .05*media.RATE or np.max(abs(decoded)) >= .998
            or not np.array_equal(media.scan(source,hz=8),media.scan(movie,hz=8))):
        raise ValueError("合成后音轨或画面不一致")
    info = {"state":"review","source":digest(source),"recording":digest(recording),
            "preview":digest(movie),"credit":credit,"start_s":start,"end_s":start+len(line)/media.RATE,
            "audio_peak":float(np.max(abs(decoded))),"video":"stream_copy"}
    save(folder/"dialogue.json",info)
    return info


if __name__=="__main__":
    p=argparse.ArgumentParser()
    for item in ("source","recording","folder"):
        p.add_argument(item,type=Path)
    p.add_argument("--start",type=float,default=.08)
    p.add_argument("--credit",required=True)
    p.add_argument("--licensed",action="store_true",required=True,help="确认有权合成试听")
    args=p.parse_args()
    print(overlay(args.source,args.recording,args.folder,args.start,args.credit))
