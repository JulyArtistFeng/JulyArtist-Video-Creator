"""Aggregate observations with explicit provenance. Do not infer reach from editing speed."""
from collections import defaultdict
import math
from statistics import median


def unique(rows, exclude=None):
    seen = {}
    for r in rows:
        key = r["sha256"]
        if key == exclude:
            continue
        if key in seen and r.get("retention") != seen[key].get("retention"):
            raise ValueError("同一参考片的留存数据冲突")
        seen.setdefault(key, r)
    return list(seen.values())


def card(row):
    return {"seconds":row["sample_seconds"], "median":row["median_segment_s"],
            "cuts":row["cut_candidates_s"], "opening":row["cuts_in_opening"],
            "db":row["phases"]["opening"]["rms_dbfs"]}


def evidence(rows, exclude=None):
    refs = unique(rows, exclude)
    groups = defaultdict(list)
    for i,r in enumerate(refs):
        item = r.get("retention")
        if item is None:
            continue
        cohort, plays, retained = (item.get(k) for k in ("cohort","starts","at_3s"))
        if (not isinstance(cohort,str) or not cohort.strip() or len(cohort)>80
            or type(plays) is not int or type(retained) is not int or not 0<=retained<=plays
            or not 1<=plays<=10**12 or r["sample_seconds"]<3):
            raise ValueError("留存数据需要同口径组名、播放起始数及三秒人数")
        groups[cohort.strip()].append((i,plays,retained))
    pairs = []
    for group in groups.values():
        # One title per observation. Do not pool audiences or let one big video win by scale.
        def interval(n,k):
            p,z=k/n,1.96
            m=(p+z*z/(2*n))/(1+z*z/n)
            d=z*math.sqrt((p*(1-p)+z*z/(4*n))/n)/(1+z*z/n)
            return m-d,m+d
        valid = sorted(((k/n,i,n,k) for i,n,k in group if n>=100),reverse=True)
        if len(valid)<2:
            continue
        high,low = valid[0],valid[-1]
        if interval(*high[2:])[0] <= interval(*low[2:])[1]:
            continue
        pairs.append({"higher":high[1]+1,"lower":low[1]+1,
                      "difference_pp":round(100*(high[0]-low[0]),1),
                      "opening_cut_difference":refs[high[1]]["cuts_in_opening"]-refs[low[1]]["cuts_in_opening"]})
    return {"samples":len(refs),"with_retention":sum(map(len,groups.values())),
            "median_segment_s":median(r["median_segment_s"] for r in refs) if refs else None,
            "median_opening_cuts":median(r["cuts_in_opening"] for r in refs) if refs else None,
            "pairs":pairs,"note":"仅为同组样本对照，不能据此推断因果或预测播放量。"}


def experiments(current, refs):
    result=[]
    med=refs["median_segment_s"]
    if med is not None:
        ratio=current["median_segment_s"]/max(.05,med)
        longest=max(current["segments"],key=lambda s:s["end"]-s["start"])
        if ratio>=1.25:
            text="保留台词与配乐，在最长段插入一次视线所指物的近景。比较观众能否更早说出行动动机。"
        elif ratio<=.8:
            text="找出相邻的重复信息，合并一次切换。盲看时检查观众是否更容易跟上动作。"
        else:
            text="保持现有段长，只更换第一镜的景别。比较先见角色表情与先见关键物件的效果。"
        result.append({"t":longest["start"] if ratio>=1.25 else 0,
            "title":"剪辑节奏","why":f"本片段长中位数 {current['median_segment_s']:.2f} 秒，参考组为 {med:.2f} 秒。",
            "try":text})
    opening=current["phases"]["opening"]
    body=current["phases"].get("body",{})
    if opening["rms_dbfs"] is not None and body.get("rms_dbfs") is not None:
        delta=opening["rms_dbfs"]-body["rms_dbfs"]
        result.append({"t":0,"title":"听第一句","why":f"前三秒相对中段的平均电平差为 {delta:+.1f} dB。",
            "try":"把开场配乐降低 3 dB，保留原声。用手机小音量试听两版的辅音。" if delta>2 else
            "只听前三秒，检查声音能否定位动作。再静音看一次，检查第一镜是否仍然成立。"})
    if refs["pairs"]:
        pair=max(refs["pairs"],key=lambda p:p["difference_pp"])
        result.append({"t":0,"title":"同组留存对照",
            "why":f"参考 {pair['higher']} 与 {pair['lower']} 的三秒留存相差 {pair['difference_pp']} 个百分点。",
            "try":"把两版的首个问题出现时间标出来，下一次只改变提问时机。样本差异不能证明原因。"})
    result.append({"t":max(0,current["sample_seconds"]-3),"title":"回看结尾",
        "why":"最后三秒是复核开场承诺的窗口。","try":"请首次观看的人复述开场的问题与结尾的答案。若两者无关，换成能看见结果的动作。"})
    return result
