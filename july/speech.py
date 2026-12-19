"""Optional local Mandarin production voice and independent recognition of the final AAC mix."""
import os
import re
import wave
from pathlib import Path

import numpy as np

from .media import samples

NUM="零一二三四五六七八九"


def mandarin(n):
    if not 0<=n<=99999999:
        raise ValueError("旁白数字超出范围")
    if n<10:
        return NUM[n]
    for base,unit in ((10000,"万"),(1000,"千"),(100,"百"),(10,"十")):
        if n>=base:
            high,low=divmod(n,base)
            head=("" if high==1 and base==10 else mandarin(high))+unit
            if not low:
                return head
            bridge="零" if low<base//10 else ""
            if 10<=low<20:
                bridge+="一"
            return head+bridge+mandarin(low)


def expand(text):
    def spoken(m):
        left,_,right=m[0].partition(".")
        return mandarin(int(left))+("点"+"".join(NUM[int(c)] for c in right) if right else "")
    return re.sub(r"[0-9]+(?:\.[0-9]+)?",spoken,text)


def package(env,items):
    try:
        import sherpa_onnx as sherpa
    except ImportError:
        raise RuntimeError("需要安装 sherpa-onnx") from None
    root=Path(os.environ[env]).resolve()
    if not all((root/x).exists() for x in items):
        raise ValueError("本地语音模型资源不完整")
    return sherpa,[str(root/x) for x in items]


def synthesize(paths,lines,speed=1.05,sid=None):
    api,(model,voices,tokens,data,en,zh)=package("JULY_KOKORO_DIR",
        ["model.onnx","voices.bin","tokens.txt","espeak-ng-data","lexicon-us-en.txt","lexicon-zh.txt"])
    voice=api.OfflineTtsKokoroModelConfig(model=model,voices=voices,tokens=tokens,data_dir=data,
                                          lexicon=en+","+zh)
    cfg=api.OfflineTtsConfig(model=api.OfflineTtsModelConfig(kokoro=voice,num_threads=2))
    if not cfg.validate():
        raise ValueError("无效语音模型配置")
    engine=api.OfflineTts(cfg)
    if sid is None:
        sid=int(os.getenv("JULY_KOKORO_SID","41"))
    if sid<0 or sid>=engine.num_speakers:
        raise ValueError("发音人编号超出范围")
    for path,line in zip(paths,lines,strict=True):
        result=engine.generate(text=expand(line),sid=sid,speed=speed)
        values=np.asarray(result.samples)
        if not len(values) or not np.isfinite(values).all():
            raise ValueError("生成旁白无效")
        with wave.open(str(path),"wb") as out:
            out.setparams((1,2,result.sample_rate,0,"NONE",""))
            out.writeframes((np.clip(values,-1,1)*32767).astype("<i2").tobytes())


def clean(text):
    return re.sub(r"[\W_]+","",expand(text)).lower().replace("〇","零")


def differences(a,b):
    """Levenshtein distance, measured in characters."""
    row=list(range(len(b)+1))
    for i,x in enumerate(a,1):
        current=[i]
        for j,y in enumerate(b,1):
            current.append(min(row[j]+1,current[j-1]+1,row[j-1]+(x!=y)))
        row=current
    return row[-1]


def compare(lines,heard):
    report=[]
    for i,(line,asr) in enumerate(zip(lines,heard,strict=True)):
        expected,actual=clean(line),clean(asr)
        numbers=[expand(n) for n in re.findall(r"[0-9]+(?:\.[0-9]+)?",line)]
        observed=re.findall("["+NUM+"十百千万]+(?:点["+NUM+"]+)?",actual)
        # '一圈' may occur between two quantities. Require intact numbers in order.
        missing=[]
        for n in numbers:
            if n in observed:
                observed=observed[observed.index(n)+1:]
            else:
                missing.append(n)
        err=differences(expected,actual)/max(len(expected),1)
        report.append({"shot":i,"heard":asr,"cer":round(err,4),"missing_numbers":missing,
                       "pass":bool(actual and err<=.25 and not missing)})
    return {"pass":bool(report) and all(r["pass"] for r in report),"shots":report}


def inspect(path,shots,fps):
    api,(model,tokens)=package("JULY_PARAFORMER_DIR",["model.int8.onnx","tokens.txt"])
    engine=api.OfflineRecognizer.from_paraformer(paraformer=model,tokens=tokens,num_threads=2)
    decoded=samples(path,seconds=121,rate=16000)
    heard=[]
    for s in shots:
        a=round(16000*s["start"]/fps)
        b=round(16000*(s["start"]+s["frames"])/fps)
        stream=engine.create_stream()
        stream.accept_waveform(16000,decoded[a:b])
        engine.decode_stream(stream)
        heard.append(stream.result.text)
    return compare([s["line"] for s in shots],heard)
