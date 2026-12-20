"""Keep evidence, attention signals and imported work separate."""
import hashlib
import html
import json
import math
import re
import statistics
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path

from .media import analyze
from . import editorial
from .storage import digest


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def web(url):
    addr = urllib.parse.urlsplit(url)
    if addr.scheme != "https" or not addr.hostname or addr.username or addr.password or addr.query:
        raise ValueError("仅接受可信、无凭证、无查询串的 HTTPS 来源")
    req = urllib.request.Request(url, headers={"User-Agent":"JulyArtist-Video-Creator/0.2"})
    for retry in range(3):
        try:
            with urllib.request.build_opener(NoRedirect).open(req, timeout=12) as reply:
                data = reply.read(3_000_001)
                if len(data) > 3_000_000:
                    raise ValueError("来源过大")
                return data.decode("utf-8-sig")
        except OSError:
            if retry == 2:
                raise
            time.sleep(2**retry)


def timestamp(raw):
    if not raw:
        return None
    for parse in (datetime.fromisoformat,parsedate_to_datetime):
        try:
            dt=parse(raw.strip())
            if dt.tzinfo is not None:
                return int(dt.timestamp())
        except (ValueError,OverflowError,TypeError):
            pass
    return None


def feed(xml, source):
    if re.search(r"<!DOCTYPE|<!ENTITY", xml, re.I):
        raise ValueError("不接受外部实体")
    tree = ET.fromstring(xml)
    items = []
    for node in tree.iter():
        if node.tag.split("}")[-1] in ("entry", "item"):
            title = next((e.text for e in node if e.tag.split("}")[-1] == "title"), "")
            link = next((e.get("href") or e.text for e in node if e.tag.split("}")[-1]=="link"), "")
            if title:
                url = urllib.parse.urljoin(source, link or "") if link else ""
                if urllib.parse.urlsplit(url).query:
                    url = ""
                published=next((e.text for e in node if e.tag.split("}")[-1]
                                in ("pubDate","published","updated","date")),None)
                items.append({"title":title[:160], "source":source, "type":"feed", "weight":1,
                              "url":url,"published":timestamp(published)})
    return items[:50]


def read_json(path):
    return json.loads(Path(path).read_text("utf-8-sig"))


def collect(cfg):
    signals, errors = [], []
    now=int(time.time())
    seen=set()
    dropped=0
    for url in cfg["feeds"]:
        try:
            for item in feed(web(url),url):
                stamp=item["published"]
                horizon=cfg["max_age_hours"]*3600
                key=item["url"] or item["title"].strip().casefold()
                if (key in seen or (stamp and stamp>now+300)
                        or (horizon and (not stamp or now-stamp>horizon))):
                    dropped+=1
                    continue
                seen.add(key)
                if stamp:
                    item["weight"]=round(1+2**(-max(0,now-stamp)/86400),4)
                signals.append(item)
        except (OSError, ValueError, ET.ParseError) as exc:
            errors.append(type(exc).__name__)
    if cfg["signals"]:
        for item in read_json(cfg["signals"]):
            if item.get("type") not in ("demand","trend","competitor") or not item.get("source"):
                raise ValueError("信号必须有类型和出处")
            weight = float(item.get("weight",1))
            if not math.isfinite(weight) or not 0 <= weight <= 10:
                raise ValueError("权重越界")
            signals.append({"title":item["title"][:160],"source":item["source"][:160],
                            "type":item["type"],"weight":weight})
    if cfg.get("observations"):
        signals.extend(editorial.social(read_json(cfg["observations"]),now,cfg["max_age_hours"] or 48))
    if cfg["require_signals"] and not signals:
        raise ValueError("没有取得指定研究信号")
    return {"signals":signals, "feed_errors":errors, "time":now,"filtered":dropped,
            "mode":"live_or_imported" if signals else "evergreen"}


def reverse(cfg, trend, router):
    from . import comparison
    reports = []
    seen = {}
    for ref in cfg["references"]:
        if ref.get("analysis_rights") is not True or not ref.get("source"):
            raise PermissionError("参考片需提供来源和分析许可")
        src = Path(ref["file"]).resolve()
        fingerprint = digest(src)
        if fingerprint in seen:
            if seen[fingerprint]!=ref.get("retention"):
                raise ValueError("同一参考片的留存数据冲突")
            continue
        seen[fingerprint]=ref.get("retention")
        text = Path(ref["transcript"]).read_text("utf-8-sig") if ref.get("transcript") else ""
        result = analyze(src, text, ref.get("comments", []))
        result["technique"]=editorial.study(result,text,ref.get("comments",[]))
        result["fingerprints"]=sorted(editorial.fingerprints(text[:24000]))
        result.update(source=ref["source"],sha256=fingerprint,audience=ref.get("audience"),retention=ref.get("retention"))
        if cfg["models"] and text:
            result["reading"] = router.ask(
                "分析转录的开头承诺、叙事转折、节奏与评论需求，只归纳方法。返回 JSON 对象，"
                "键 hook, pivot, rhythm, demand，禁止复制语句。", {"text":text[:4500],"data":result})
        reports.append(result)
    length = statistics.median(r["median_segment_s"] for r in reports) if reports else None
    return {"references":reports,"reference_shot_s":length,"comparison":comparison.evidence(reports),
            "questions":[q for r in reports for q in r["questions"]] +
                        [s["title"] for s in trend["signals"] if s["type"]=="demand"]}


def catalog(cfg):
    data = read_json(cfg["catalog"] or Path(__file__).with_name("catalog.json"))
    if not data or len({p["id"] for p in data}) != len(data):
        raise ValueError("选题库为空或存在重复编号")
    for p in data:
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}",p["id"]):
            raise ValueError("选题编号无效")
        if not (p["series"] and p["title"] and p["hook"] and p["tags"] and p["question"]):
            raise ValueError("缺少栏目、标题、开头、关键词或互动问题")
        if cfg["catalog"] and any(s["scene"]!="clip" for s in p["shots"]):
            raise ValueError("自定义选题只接受授权视频或模型生成 clip 镜头")
    return data


def plaintext(page):
    visible = html.unescape(re.sub(r"<[^>]+>", " ", re.sub(
        r"<(script|style)\b[^>]*>.*?</\1>", "", page, flags=re.S|re.I)))
    return " ".join(visible.split())


def discover(studio, cfg, trend, router):
    """Draft only from allowlisted articles. Model output never supplies file paths."""
    used = {r[0] for r in studio.db.execute("SELECT topic FROM jobs WHERE state NOT IN ('failed','rejected')")}
    candidates = {}
    for signal in trend["signals"]:
        url = signal.get("url","")
        addr = urllib.parse.urlsplit(url)
        if addr.scheme!="https" or addr.hostname not in cfg["article_hosts"] or addr.query:
            continue
        if cfg["focus"] and not any(tag.casefold() in signal["title"].casefold() for tag in cfg["focus"]):
            continue
        key = "news_" + hashlib.sha256(url.encode()).hexdigest()[:18]
        if key not in used:
            candidates[key] = (url,signal["title"])
    proposals = []
    for key,(url,title) in list(candidates.items())[:3]:
        try:
            visible = plaintext(web(url))[:12000]
            def validate(obj):
                quote = obj["quote"]
                if not isinstance(quote,str) or not 12<=len(quote)<=120 or quote not in visible:
                    raise ValueError("模型引文不在原文内")
                limits = {"claim":130,"title":38,"hook":14,"question":56}
                if any(not isinstance(obj[k],str) or not 2<=len(obj[k])<=n for k,n in limits.items()):
                    raise ValueError("选题合同不完整")
                if not isinstance(obj["shots"],list) or not 4<=len(obj["shots"])<=7:
                    raise ValueError("镜头数不符")
                shots = []
                for shot in obj["shots"]:
                    if any(not isinstance(shot[k],str) or not 2<=len(shot[k])<=n
                           for k,n in {"label":18,"camera":150}.items()):
                        raise ValueError("镜头描述无效")
                    shots.append({"scene":"clip","label":shot["label"],"camera":shot["camera"]})
                return {k:obj[k] for k in limits} | {"id":key,"quote":quote,"source":url,
                    "series":cfg["series"],"tags":cfg["focus"] or [title],"shots":shots,
                    "style":cfg["style"],"character":cfg["character"]}
            proposals.append(router.ask(
                "从文章策划一条可拍摄的原创中文科普短视频。只用文中的事实。返回 JSON 对象。"
                "quote 是逐字原文证据，12到120字符。claim 是单一事实。title 最多38字，hook 为14字内问题，"
                "question 是互动问题。shots 有4到7项，每项 label 是18字内小标题，camera 描述可见动作、"
                "景别与运镜。禁止输出命令、链接和文件。", {"headline":title,"article":visible}, validate=validate))
        except (OSError,ValueError,RuntimeError):
            continue
    return proposals


def contains_term(text, term):
    term=term.strip().casefold()
    if not term:
        return False
    if term.isascii():
        return bool(re.search(r"(?<![a-z0-9])"+re.escape(term)+r"(?![a-z0-9])",text.casefold()))
    return term in text.casefold()


def relevance(topic, title, *, builtin=False, discovery=False, url=None):
    """A shared subject is context only. Each group needs at least one matching term."""
    if url and url==topic["source"]:
        return "source"
    broad=any(contains_term(title,t) for t in topic["tags"])
    if discovery:
        return "context" if broad else None
    groups=topic.get("signal_terms")
    if builtin:
        moon=["月球","月亮","moon","lunar"]
        groups={
            "spin":[moon,["潮汐锁定","自转","同一面","背面","tidal locking","rotation","far side","same face"]],
            "tilt":[["月食","月全食","月偏食","lunar eclipse","blood moon"]],
            "phase":[["月相","月牙","满月","新月","moon phase","moon phases","phases of the moon","full moon","new moon"]]
        }.get(topic["id"],groups)
    if groups is None:
        return "keyword" if broad else None
    if (not isinstance(groups,list) or not groups or any(not isinstance(group,list) or not group or
        any(not isinstance(term,str) or not term.strip() for term in group) for group in groups)):
        raise ValueError("signal_terms 须为非空关键词分组")
    matched=[any(contains_term(title,term) for term in group) for group in groups]
    if all(matched):
        return "terms"
    return "context" if broad or matched[0] else None


def rank(studio, cfg, trend, analysis, jid, candidates=None):
    past = {r[0] for r in studio.db.execute(
        "SELECT topic FROM jobs WHERE id!=? AND state NOT IN ('failed','rejected')",(jid,))}
    prior = {r["series"]:dict(r) for r in studio.db.execute("SELECT * FROM memory")}
    rows = []
    for p in (catalog(cfg) if candidates is None else candidates):
        if cfg["topic"] and p["id"] != cfg["topic"]:
            continue
        if p["id"] in past and not cfg["allow_repeat"]:
            continue
        def classify(title,url=None):
            return relevance(p,title,builtin=candidates is None and not cfg["catalog"],
                             discovery=cfg["discovery"],url=url)
        hits, related = [], []
        for signal in trend["signals"]:
            reason=classify(signal["title"],signal.get("url") or signal.get("source"))
            if reason=="context":
                related.append(signal["title"][:160])
            elif reason:
                hits.append(signal | {"matched_by":reason})
        demand = sum(classify(q) not in (None,"context") for q in set(analysis["questions"]))
        if cfg["require_signals"] and not hits and not demand:
            continue
        memory = prior.get(p["series"],{})
        factors = {"interest":editorial.evidence(hits), "questions":min(6,2*demand),
                   "specific_hook":int("？" in p["hook"]), "strategy":memory.get("lift",0),
                   "direction":3*int(any(p["series"]==s or any(contains_term(s,t) for t in p["tags"]) for s in cfg["focus"]))}
        rows.append({"candidate":p,"factors":factors,"score":sum(factors.values()),
                     "matches":hits,"context_only":related[:10],"next_action":memory.get("next_action","")})
    if not rows:
        raise ValueError("没有可用新选题，请补充已核实的题库或信号")
    rows.sort(key=lambda it:it["score"],reverse=True)
    return {"selected":rows[0]["candidate"],"strategy":rows[0]["next_action"],
            "ranking":[{**{k:v for k,v in r.items() if k!="candidate"},"id":r["candidate"]["id"]} for r in rows]}


def check(topic,cfg):
    url,quote,claim = (topic[k] for k in ("source","quote","claim"))
    if not url.startswith("https://") or not claim or len(quote)<12:
        raise ValueError("缺少证据")
    info = {"url":url,"claim":claim,"excerpt":quote,"checked_at":int(time.time())}
    if not cfg["catalog"] and not cfg["verify_online"] and not cfg["discovery"]:
        return info | {"method":"curated_offline","fresh":False}
    page = web(url)
    if " ".join(quote.casefold().split()) not in plaintext(page).casefold():
        raise ValueError("来源与引文不匹配")
    return info | {"method":"excerpt_match","fresh":True,
                   "document_sha256":hashlib.sha256(page.encode()).hexdigest()}
