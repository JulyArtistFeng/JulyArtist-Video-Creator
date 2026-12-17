"""Dry voice auditions, de-essing and consented pre-recorded narration."""
import os
import json
from pathlib import Path
import numpy as np
from .media import RATE,samples
from .storage import digest,save


def assess(a):
    if len(a)<RATE//5 or not np.isfinite(a).all():raise ValueError("音频太短或损坏")
    n=960
    blocks=a[:len(a)//n*n].reshape(-1,n)
    power=np.abs(np.fft.rfft(blocks*np.hanning(n),axis=1))**2
    rms=np.sqrt((blocks**2).mean(axis=1))
    active=rms>.01
    if not active.any():raise ValueError("试听音轨没有可用人声")
    frac=power[:,90:200].sum(axis=1)/(1.e-9+power.sum(axis=1))
    harsh=(frac>.38)&active
    return {"seconds":round(len(a)/RATE,3),"high_band_fraction":round(float(harsh.sum()/active.sum()),4),
            "clipped_samples":int((np.abs(a)>.997).sum()),"needs_listening":True}


def soften(a):
    # Gentle split-band dynamics. Keep low frequencies and do not gate quiet consonants.
    import subprocess
    from .media import command
    p=subprocess.run(command("-f","f32le","-ar",RATE,"-ac",1,"-i","pipe:0","-af",
        "highpass=f=65,deesser=i=0.31:m=0.42:f=0.48,equalizer=f=3700:t=q:w=1.3:g=-1.6,"
        "acompressor=threshold=0.16:ratio=2:attack=12:release=125",
        "-f","f32le","pipe:1"),input=a.astype("<f4").tobytes(),capture_output=True,check=True,timeout=30)
    clean=np.frombuffer(p.stdout,dtype="<f4")
    if not len(clean) or abs(len(clean)-len(a))>480:raise ValueError("人声处理时长异常")
    # Never prefer a filter that increased the proportion of harsh frames.
    if assess(clean)["high_band_fraction"]>assess(a)["high_band_fraction"]:
        return a
    return clean*min(.76/max(.001,float(abs(clean).max())),.108/max(.001,float(np.sqrt(np.mean(clean**2)))))


def recorded(paths,lines):
    from .media import ff
    src=Path(os.environ["JULY_NARRATION"]).resolve()
    data=json.loads(src.read_text("utf-8-sig"))
    if data.get("licensed") is not True or not data.get("credit","").strip():
        raise PermissionError("配音录音需授权和署名")
    for dest,line,item in zip(paths,lines,data["clips"],strict=True):
        file=(src.parent/item["file"]).resolve()
        if not file.is_relative_to(src.parent) or item["line"]!=line or digest(file)!=item["sha256"]:
            raise ValueError("录音版本、路径或文案不符")
        if assess(samples(file,20))["clipped_samples"]>24:raise ValueError("录音削波，请重录")
        ff("-i",file,"-ac",1,"-ar",RATE,"-c:a","pcm_s16le",dest)
    return data["credit"]


def audition(folder,voices,text):
    import subprocess
    from .audio import voice
    if not 3<=len(text)<=50:raise ValueError("请提供 3 至 50 个字的试听文案")
    folder.mkdir(parents=True,exist_ok=False)
    result=[]
    for engine in dict.fromkeys(voices):
        if engine not in ("kokoro","piper","sapi","espeak"):continue
        target=folder/engine
        target.mkdir()
        try:
            raw=voice(target,[text],engine)[0]
            fixed=soften(raw)
            import wave
            with wave.open(str(target/"listen.wav"),"wb") as w:
                w.setparams((1,2,RATE,0,"NONE",""))
                w.writeframes((fixed*32767).astype("<i2").tobytes())
            result.append({"engine":engine,"before":assess(raw),"after":assess(fixed),
                           "preview":engine+"/listen.wav","preview_only":engine in ("espeak","sapi")})
        except (ValueError,OSError,KeyError,RuntimeError,subprocess.SubprocessError) as exc:
            result.append({"engine":engine,"unavailable":type(exc).__name__})
    save(folder/"auditions.json",result)
    return {"state":"listen" if any("preview" in r for r in result) else "failed","voices":result}
