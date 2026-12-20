"""Attention evidence, reference diagnosis and independent script selection."""
import hashlib
import math
import re
from statistics import median
from urllib.parse import urlsplit
import numpy as np

def canon(s):
    return re.sub(r'[\W_]+','',s.casefold())


def fingerprints(s):
    s=canon(s)
    return {hashlib.sha256(s[i:i+10].encode()).hexdigest()[:20] for i in range(len(s)-9)}


def social(rows,now,hours=48):
    """One latest observation per URL. Never divide lifetime views by a short interval."""
    samples={}
    for r in rows:
        if r.get("type") not in ("trend","competitor","demand"):
            raise ValueError("未知来源类型")
        src=r["source"].strip()
        if not src or not canon(r["title"]):
            raise ValueError("缺少出处或标题")
        ts=r["observed_at"]
        if type(ts)!=int or ts>now+300:
            raise ValueError("观测时间无效")
        if now-ts>3600*hours:continue
        key=(src,canon(r["title"]) if r["type"]=="demand" else "")
        if "views" in r and (type(r["views"]) is not int or not 0<=r["views"]<=10**15):
            raise ValueError("累计播放数无效")
        if ("previous_at" in r)!=("previous_views" in r) or ("previous_at" in r and "views" not in r):
            raise ValueError("播放增量字段不完整")
        bucket=samples.setdefault(key,{})
        if ts in bucket and r!=bucket[ts]:
            raise ValueError("相同时间存在冲突观测")
        bucket[ts]=r
    out=[]
    for bucket in samples.values():
        ts=max(bucket)
        r=bucket[ts]
        age=max(0,now-ts)/3600
        velocity=None
        previous=r.get("previous_at")
        old=r.get("previous_views")
        if "previous_at" in r:
            if type(previous) is not int or type(old) is not int:
                raise ValueError("播放增量字段类型错误")
            if previous in bucket and bucket[previous].get("views",old)!=old:
                raise ValueError("前次观测与记录不一致")
        elif "views" in r and r["type"]!="demand":
            times=[t for t,s in bucket.items() if 300<=ts-t<=86400 and
                   "views" in s and s["type"]==r["type"] and canon(s["title"])==canon(r["title"])]
            if times:
                previous=max(times)
                old=bucket[previous]["views"]
        if previous is not None:
            gap=ts-previous
            if not 300<=gap<=86400 or not 0<=old<=r["views"]:
                raise ValueError("播放增量区间无效")
            velocity=(r["views"]-old)*3600/gap
            if not math.isfinite(velocity):raise ValueError("播放增量异常")
        w=(1+min(4,math.log10(1+(velocity or 0))))*2**(-age/12)
        out.append({k:r[k] for k in ("source","title","type","observed_at")}|
                   {"weight":round(w,4),"views_per_hour":velocity,"baseline_at":previous,"age_hours":round(age,2)})
    return sorted(out,key=lambda x:-x["weight"])


def evidence(hits):
    # Do not let ten reposts of one headline or one outlet dominate the score.
    strongest={}
    titles=set()
    for h in sorted(hits,key=lambda h:-h["weight"]):
        name=canon(h["title"])
        if name in titles:continue
        titles.add(name)
        outlet=urlsplit(h["source"]).hostname or h["source"]
        strongest.setdefault(outlet,h["weight"])
    return round(min(15,sum(strongest.values())),4)


def study(measured,text,comments):
    duration=measured["sample_seconds"]
    sections=measured["segments"]
    open3=measured["phases"]["opening"]
    body=measured["phases"].get("body",{})
    ratio=open3["motion"]/max(.1,body["motion"]) if body.get("motion") else None
    pauses=[[s["start"],s["end"]] for s in sections if s.get("audio_active")==0 and s["end"]-s["start"]>=.4]
    lines=[s.strip() for s in re.split(r'[。！？!?\n]+',text) if s.strip()]
    pivots=[i+1 for i,s in enumerate(lines) if re.search('但是|其实|直到|没想到|然而|却|结果|原来',s)]
    asked=list(dict.fromkeys(s for s in comments if re.search('为什么|怎么|求解|[?？]',s)))
    opening=None
    if lines:
        opening=("疑问" if re.search("怎么|为何|为什么|难道|吗|谁",lines[0]) else
                 "反差" if re.search("居然|却|竟然|反而|明明",lines[0]) else "陈述或动作")
    return {"opening_form":opening,"pivot_sentences":pivots,"sentence_count":len(lines),
            "opening_motion_ratio":round(ratio,2) if ratio is not None else None,
            "opening_cuts":measured["cuts_in_opening"],"quiet_segments":pauses,
            "median_shot":measured["median_segment_s"],"audience_questions":len(asked),
            "cut_density_per_10s":round(10*len(measured["cut_candidates_s"])/duration,2),
            "experiment":"先展示结果，随后解释原因" if ratio and ratio>1.2 else "第一镜建立异常，延迟一镜揭晓原因"}


def pitch(topic,fact,analysis,router,validate):
    """Explore multiple premises, then run a separate grounded editorial pass."""
    refs=[r["technique"] for r in analysis["references"] if "technique" in r]
    reject=set().union(*(r.get("fingerprints",[]) for r in analysis["references"]))
    data={"事实":fact["claim"],"短引文":fact["excerpt"],"问题":analysis["questions"][:5],
          "镜头":[s["label"] for s in topic["shots"]],"拆解指标":refs[:3],"同组对照仅作创作假设":analysis.get("comparison",{})}
    options=[]
    used=set()
    for angle in ["先给观众看反常结果，再追问原因","请观众猜一个可验证的选择，再用画面揭晓","先呈现代价，再转到关键证据"]:
        try:
            draft=router.ask("原创中文短视频编剧。只用给出的证据，不写未经证实的数字、人物、原因或收益。"
                 "每镜一句，第一句用12字以内的具体问题，末句直接回答。每镜给出可见动作、景别、运镜和声音动机。"
                 "仅返回 JSON，lines 是口播数组，directions 是等长对象数组，每项包含 camera、sound。",data|{"角度":angle})
            lines=validate(draft)
            cues=draft["directions"]
            if len(cues)!=len(lines) or len(lines[0])>13 or not lines[0].endswith(("?","？")):continue
            if any(not isinstance(c[k],str) or not 2<=len(c[k])<=120 for c in cues for k in ("camera","sound")):continue
            if len({canon(x["camera"]) for x in cues})<3:continue
            if canon(lines[0]) in used or reject & fingerprints("".join(lines)):continue
            numbers=lambda t:set(re.findall(r'\d+(?:\.\d+)?',t))
            if numbers("".join(lines))-numbers(data["事实"]+" "+data["短引文"]):continue
            used.add(canon(lines[0]))
            options.append({"lines":lines,"directions":[{k:c[k] for k in ("camera","sound")} for c in cues],"angle":angle})
        except (ValueError,RuntimeError,KeyError,TypeError,IndexError):
            continue
    if len(options)<2:raise ValueError("合格方案不足两份，停止制作")
    answer=router.ask("独立审稿，仅根据证据检查各方案，拒绝无依据陈述、承诺未兑现、镜头无法呈现或重复开场。"
        "只返回 JSON，winner 为从0开始的整数，无合格者用-1；reason 写选择与淘汰理由。",data|{"候选":options})
    idx=answer.get("winner")
    if type(idx)!=int or not 0<=idx<len(options) or not isinstance(answer.get("reason"),str) or len(answer["reason"])<5:
        raise ValueError("独立审稿未通过")
    return options[idx]|{"alternatives":[d["lines"][0] for d in options],"decision":answer["reason"]}
