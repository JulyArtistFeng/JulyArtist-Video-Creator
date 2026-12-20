"""Generate a self-contained, private review of one cut with anonymised reference metrics."""
import base64
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from . import comparison, media, openings
from .storage import digest


def sound_events(wave):
    """100 ms windows. Keep time offsets. A loud music accent can also trigger this test."""
    count = len(wave)//4800
    if count<1:
        return [], []
    windows = wave[:count*4800].reshape(count,4800)
    levels = 10*np.log10(np.maximum(np.mean(windows**2,axis=1),1e-12))
    high=[]
    for i in range(0,count,40):
        block = windows[i:i+40]
        power = abs(np.fft.rfft(block*np.hanning(4800),axis=1))**2
        high.extend(power[:,450:1000].sum(axis=1)/(power.sum(axis=1)+1e-12))
    events=[]
    for name, mask, text in (
        ("峰值接近上限",np.max(abs(windows),axis=1)>.99,"检查是否失真，降低混音峰值后重新编码。"),
        ("高频集中",(np.array(high)>.36)&(levels>-30),"回听齿音或尖锐音效。先降低该段高频，保留原声做对照。"),
        ("持续静音",levels<-55,"核对这里是有意留白，还是漏掉了一个声音提示。")):
        edges=np.flatnonzero(np.diff(np.r_[False,mask,False].astype(int)))
        for a,b in zip(edges[::2],edges[1::2]):
            if name=="持续静音" and b-a<8:
                continue
            events.append({"t":int(a)/10,"end":int(b)/10,"title":name,"try":text})
    return np.round(levels,1).astype(float).tolist(),events


def notes(report, wave):
    levels, events = sound_events(wave)
    if not len(levels):
        events.append({"t":0,"title":"未检出音轨","try":"如有对白，请检查导出设置。"})
    for s in report["segments"]:
        if (s["motion"] or 0)<.35 and s["end"]-s["start"]>=1.2:
            events.append({"t":s["start"],"end":s["end"],"title":"变化较少",
                           "try":"检查静止是否在传递信息。若画面仅靠字幕推进，改用明确的角色动作。"})
    return levels,sorted(events,key=lambda e:e["t"])


def reference_files(paths, licensed):
    if paths and not licensed:
        raise PermissionError("请确认具有参考片分析权限")
    if len(paths)>12:
        raise ValueError("单次最多分析 12 部参考片")
    refs=[]
    seen=set()
    for path in paths:
        f=Path(path).resolve()
        if not f.is_file():
            raise ValueError("参考片不是本地文件")
        key=digest(f)
        if key not in seen:
            refs.append(media.analyze(f,seconds=300) | {"sha256":key})
            seen.add(key)
    return refs


def build(source, references, title, expected=None):
    source = Path(source).resolve()
    if not source.is_file():
        raise ValueError("找不到待审视频")
    key=digest(source)
    if expected is not None and expected!=key:
        raise ValueError("母片已更改，请重新生产")
    refs=comparison.unique(references,key)
    report=media.analyze(source,seconds=121)
    if not 3<=report["sample_seconds"]<=120:
        raise ValueError("审片室支持 3 至 120 秒的作品")
    context=comparison.evidence(refs)
    wave=media.samples(source,121) if report["audio_active"] is not None else np.array([])
    levels, alerts=notes(report,wave)
    payload={"title":title[:100],"sha256":key,"film":comparison.card(report),
             "segments":report["segments"],"levels":levels,"alerts":alerts,
             "references":[comparison.card(r) for r in refs],"context":context,
             "ideas":comparison.experiments(report,context)}
    try:
        clips, metadata = openings.compare(source,report)
        payload.update(clips=clips,experiment=metadata)
    except (ValueError,subprocess.CalledProcessError):
        payload.update(clips=[],experiment=None)
    with TemporaryDirectory() as tmp:
        preview=Path(tmp)/"film.mp4"
        media.ff("-i",source,"-t",120,"-map","0:v:0","-map","0:a:0?","-map_metadata","-1",
                 "-map_chapters","-1","-vf","scale=540:960:force_original_aspect_ratio=decrease:force_divisible_by=2,setsar=1",
                 "-c:v","libx264","-preset","veryfast","-crf",20,"-pix_fmt","yuv420p",
                 "-maxrate","2400k","-bufsize","4M","-g",24,"-c:a","aac","-b:a","128k",
                 "-movflags","+faststart",preview)
        if abs(len(media.scan(preview,hz=8))/8-report["sample_seconds"])>.16:
            raise ValueError("代理视频时长不匹配")
        payload["video"]=base64.b64encode(preview.read_bytes()).decode("ascii")
    if digest(source)!=key:
        raise ValueError("原片在分析时发生变化")
    template=Path(__file__).with_name("room.html").read_text("utf-8")
    safe=json.dumps(payload,allow_nan=False,ensure_ascii=False).replace("<","\\u003c")
    return template.replace("__REPORT__",safe).encode("utf-8")


def export(source,output,references,licensed,title):
    if output.exists() or output.suffix.lower()!=".html":
        raise ValueError("请指定新的 HTML 文件")
    page=build(source,reference_files(references,licensed),title or source.stem)
    with output.open("xb") as f:
        f.write(page)
    return {"state":"review","file":str(output)}
