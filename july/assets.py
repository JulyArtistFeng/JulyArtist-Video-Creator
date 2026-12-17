"""Build an index of authorized local video and assign unique clips across a whole edit."""
import time
from pathlib import Path

import numpy as np

from .media import scan
from .research import read_json
from .storage import digest


def inspect(root, item):
    if item.get("licensed") is not True or not item.get("credit","").strip():
        raise PermissionError("素材缺少授权或署名")
    if "expires_at" in item and not time.time() < int(item["expires_at"]):
        raise PermissionError("素材许可已过期")
    path = (root / item["file"]).resolve()
    if not path.is_relative_to(root) or path.suffix.lower() not in {".mov",".mkv",".mp4",".webm"}:
        raise ValueError("视频文件必须位于素材清单目录中")
    if digest(path) != item.get("sha256"):
        raise ValueError("素材哈希不符")
    if not isinstance(item["tags"],list) or not item["tags"] or not all(
            isinstance(tag,str) and len(tag.strip())>=2 for tag in item["tags"]):
        raise ValueError("每条素材需要有效的内容标签")
    frames = scan(path,hz=5)
    changes = np.abs(np.diff(frames[:,20:96,5:67].astype("f"),axis=0)).mean(axis=(1,2))
    return item | {"path":path,"motion":changes,"length":len(frames)/5}


def best_window(motion,seconds):
    # Leave a decode margin at both ends of the sampled segment.
    n = int(np.ceil(seconds*5))+1
    if n>len(motion):
        return None
    moving=(motion>.55).astype("f")
    total=np.concatenate(([0],np.cumsum(moving)))
    cuts=np.concatenate(([0],np.cumsum(motion>34)))
    scores=(total[n:]-total[:-n]) / n - (cuts[n:]-cuts[:-n])*.22
    idx=int(np.argmax(scores))
    if scores[idx]<.48:
        return None
    return idx/5,float(scores[idx])


def assign(shots, videos, fps):
    """Dynamic programming over at most 12 shots, one use per source hash."""
    options={}
    for key,v in enumerate(videos):
        for i,s in enumerate(shots):
            if s["scene"]!="clip" or s.get("file"):
                continue
            text=" ".join(s.get(k,"") for k in ("camera","label","line")).casefold()
            tags=sorted({tag for tag in v["tags"] if tag.casefold() in text})
            if not tags:
                continue
            match=best_window(v["motion"],s["frames"]/fps)
            if not match:
                continue
            offset,quality=match
            options[key,i]=(min(10,len(tags))*2+quality,offset,tags)
    # Optimize coverage first, then relevance and usable motion. A greedy choice
    # can leave a later shot with no authorized footage.
    states={0:(0,{})}
    for key in range(len(videos)):
        for mask,(score,choices) in list(states.items()):
            for i in range(len(shots)):
                if mask & (1<<i) or (key,i) not in options:
                    continue
                weight,offset,tags=options[key,i]
                new=mask|(1<<i)
                if new not in states or score+weight>states[new][0]:
                    states[new]=(score+weight,choices|{i:(key,offset,tags)})
    return max(states.values(),key=lambda state:(len(state[1]),state[0]))[1]


def match(shots, manifest, fps):
    src=Path(manifest).resolve()
    items=read_json(src)
    if not isinstance(items,list) or not 1<=len(items)<=500:
        raise ValueError("本地素材库需包含 1 到 500 条记录")
    seen={s["sha256"] for s in shots if s.get("file")}
    pool=[]
    for item in items:
        v=inspect(src.parent,item)
        if v["sha256"] not in seen:
            seen.add(v["sha256"])
            pool.append(v)
    matches=assign(shots,pool,fps)
    resolved=[dict(s) for s in shots]
    for idx,(key,offset,tags) in matches.items():
        v=pool[key]
        resolved[idx].update(file=str(v["path"]),credit=v["credit"],sha256=v["sha256"],
                             licensed=True,offset=offset,matched_tags=tags,expires_at=v.get("expires_at"))
    return resolved
