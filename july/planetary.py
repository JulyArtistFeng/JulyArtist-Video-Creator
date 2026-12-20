"""Turn measured orbital data into falsifiable comparisons, with no model arithmetic."""
import hashlib
import math
import re
import time
from html.parser import HTMLParser
from pathlib import Path

from . import research

TABLE = "https://ssd.jpl.nasa.gov/planets/phys_par.html"
DAY_PER_YEAR = 365.25


class Rows(HTMLParser):
    """Read visible table cells. Ignore superscript references and uncertainty lines."""
    def __init__(self):
        super().__init__()
        self.rows = []
        self.row = []
        self.field = None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = []
        if tag in ("td", "th"):
            self.field = []

    def handle_data(self, data):
        if self.field is not None:
            self.field.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self.field is not None:
            self.row.append(" ".join(" ".join(self.field).split()))
            self.field = None
        if tag == "tr" and self.row:
            self.rows.append(self.row)


def number(cell):
    found = re.match(r"^([-+]?\s*\d+(?:\.\d+)?)", cell.replace("−","-").strip())
    if found is None:
        raise ValueError("无法读取行星表")
    return float(found.group(1).replace(" ", ""))


def worlds():
    return research.read_json(Path(__file__).with_name("worlds.json"))


def measurements(world):
    spin, orbit = world["spin_days"], world["orbit_years"] * DAY_PER_YEAR
    if not all(math.isfinite(x) and .01 < abs(x) < 1e5 for x in (spin, orbit)) or orbit <= 0:
        raise ValueError("无效周期")
    if abs(orbit-spin)<1e-6:
        raise ValueError("同步自转需要单独处理")
    return {"spin_days":spin, "year_days":orbit, "solar_day":1/abs(1/spin-1/orbit),
            "turns_per_orbit":abs(orbit/spin), "retrograde":spin<0}


def candidates(cfg):
    result = []
    for body in worlds():
        n = body["name"]
        result.append({"id":"orbit_"+body["key"],"series":cfg["series"],"source":body["url"],
                       "tags":[n,body["key"],"自转","公转","行星"],"hook":f"{n}的钟怎么走？",
                       "signal_terms":[[n,body["key"]],["公转","自转","昼夜","一年","一天","solar day",
                           "length of day","orbital period","rotation","rotates","retrograde spin"]],
                       "world":body["key"],"title":n+"的两只钟"})
    return result


def verify(name, online):
    body = next(w for w in worlds() if w["key"] == name)
    hashes = {}
    if online:
        table = research.web(TABLE)
        parser = Rows()
        parser.feed(table)
        rows = [row for row in parser.rows if len(row)>=7 and row[0].casefold()==name]
        if len(rows)!=1:
            raise ValueError("JPL 行星数据行缺失或重复")
        spin, years = map(number, rows[0][5:7])
        if (not math.isclose(spin,body["spin_days"],rel_tol=.0005) or
                not math.isclose(years,body["orbit_years"],rel_tol=.0005)):
            raise ValueError("JPL 周期发生变化，等待核查")
        article = research.web(body["url"])
        visible = research.plaintext(article).casefold()
        for phrase in (body["spin_check"],body["year_check"]):
            if phrase.casefold() not in visible:
                raise ValueError("NASA 正文无法确认数据")
        hashes = {u:hashlib.sha256(p.encode()).hexdigest() for u,p in ((TABLE,table),(body["url"],article))}
        body = body | {"spin_days":spin, "orbit_years":years}
    metrics = measurements(body)
    for field, value in (("spin_check",abs(metrics["spin_days"])),("year_check",metrics["year_days"])):
        check = body[field]
        shown = float(check.split()[0].replace(",",""))
        if "hours" in check:
            value *= 24
        tolerance = .051 if "." in check else .51
        if abs(shown-value)>tolerance:
            raise ValueError("两个来源的数值超出舍入误差")
    return {"url":body["url"],"sources":[TABLE,body["url"]],"checked_at":int(time.time()),
            "method":"live_numeric_crosscheck" if online else "curated_numeric_snapshot",
            "fresh":online, "hashes":hashes,"world":body,
            "claim":body["name"]+"的恒星自转周期与公转周期对照",
            "excerpt":body["spin_check"]+" / "+body["year_check"],"numbers":metrics,
            "formula":"year=365.25*orbital_years, mean_solar_day=1/abs(1/signed_spin_days-1/year)"}


def quantity(days):
    if days > 3:
        return f"{round(days):,}天".replace(",","")
    return f"{days*24:.1f}小时"


def develop(topic, evidence, early=False):
    """Branch on physical relationships. The same quantities drive animation, copy and review."""
    m, body = evidence["numbers"], evidence["world"]
    n, sidereal, year = body["name"], abs(m["spin_days"]), m["year_days"]
    year_text, spin_text = quantity(year), quantity(sidereal)
    sun_text = quantity(m["solar_day"])
    if sidereal > year:
        hook = f"{n}先过完一年？"
        lead = f"{n}绕完太阳，自己还没转完一圈。"
        question = "数自转和数正午，你会用哪一种来计时？"
        journey = [
            ("orbit","绕太阳一圈",f"一整个{n}年，约合地球上的{year_text}。"),
            ("spin","对准远方的星",f"金星相对恒星转一圈，大约需要{spin_text}。"),
            ("duel","谁先抵达终点",f"新年到了，自转还差约{round(sidereal-year)}天。"),
            ("dawn","换一只钟",f"从正午到下个正午，平均却只要约{sun_text}。"),
            ("answer","两种计时",f"因为{n}反向自转，两种转动一起改变太阳的方位。")]
    elif m["solar_day"] > year:
        hook = f"{n}一天过两年？"
        lead = f"留在{n}等下个正午，要过约两个{n}年。"
        question = "如果只看手表，你能猜到下次正午吗？"
        journey = [
            ("spin","相对恒星",f"{n}自转一圈，约合地球上的{spin_text}。"),
            ("orbit","追着太阳跑",f"它绕太阳一圈，只要约{year_text}。"),
            ("duel","还得再转", "自转一圈后，太阳的方向已经变了。"),
            ("dawn","再一次正午", f"一个平均太阳日，长达约{sun_text}。"),
            ("answer","两次新年",f"这正好约等于{round(m['solar_day']/year)}个{n}年。")]
    else:
        fast = sidereal < .7
        hook = f"{n}一年转几圈？" if fast else f"{n}的生日要等多久？"
        question = f"如果搬去{n}，你想用哪里的日历？"
        lead = f"等过一个{n}年，能看它自己转多少圈？" if fast else f"搬去{n}，生日也会跟着变慢吗？"
        journey = [
            ("spin","星空作刻度",f"{n}自转一圈，差不多是{spin_text}。"),
            ("orbit","换成公转",f"可它绕太阳一圈，要约{year_text}。"),
            ("duel","两只钟一起走",f"转完这一年，它自己已转了约{round(m['turns_per_orbit'])}圈。"),
            ("answer","一圈才算一年",f"用{n}的日历，过一年要等约{year/DAY_PER_YEAR:.1f}个地球年。")]
    if early:
        if sidereal > year:
            lead=f"{n}过新年时，自转一圈还差约{round(sidereal-year)}天。"
            journey=journey[:2]+journey[3:]
        elif m["solar_day"] > year:
            lead=f"一个{n}太阳日，约等于两个{n}年。"
            journey=journey[:2]+[journey[3],("answer","再看太阳","它自转的同时还在公转，太阳的方向也在变。")]
        else:
            lead=(f"{n}绕太阳一圈，自己已转约{round(m['turns_per_orbit'])}圈。"
                  if fast else f"等一个{n}年，要约{year/DAY_PER_YEAR:.1f}个地球年。")
            journey=journey[:2]+[("dawn","抬头看太阳",f"这里一个平均太阳日，约合{sun_text}。"),
                                 ("answer","回到起点",journey[-1 if fast else 2][2])]
    camera = {"arrival":"观察舱近景，前景漂移，狐狸抬头望向行星",
              "spin":"近景跟拍，星空固定，标记随行星转动",
              "orbit":"拉到轨道俯视全景，以恒星为中心追踪公转",
              "duel":"双轨对照，分别追踪两个时钟的进度",
              "dawn":"低机位扫过地平线，光晕逐渐越过暗面",
              "answer":"拉回观察舱，主角转头，行星渐远"}
    shots = []
    for action,label,line in [("arrival",hook,lead), *journey]:
        shots.append({"scene":"observatory","action":action,"camera":camera[action],"line":line,"label":label,
                      "world":body["key"],"numbers":m,"color":body["color"],"name":n})
    return topic | {"hook":hook,"title":hook+" 看两只钟如何走完一圈","question":question,
                    "shots":shots,"character":"橙色短毛的狐狸宇航员，左耳金色耳钉，青色舱外服",
                    "style":"深蓝太空，琥珀色轮廓光，行星表面随自转变化",
                    "structure":"answer_first" if early else "question_first"}


def audit(evidence, shots):
    expected = measurements(evidence["world"])
    issues = []
    for i, shot in enumerate(shots):
        if shot.get("numbers") != expected or shot.get("world") != evidence["world"]["key"]:
            issues.append(f"world_mismatch_{i}")
    # The factual body has to match the recalculated narration. Only the opening may be model-written.
    variants = [develop({},evidence,early)["shots"] for early in (False,True)]
    for variant in variants:
        if len(variant)==len(shots) and all(
            a["action"]==b["action"] and a["label"]==b["label"] and
            (i==0 or a["line"]==b["line"]) for i,(a,b) in enumerate(zip(shots,variant))):
            break
    else:
        issues.append("story_evidence_mismatch")
    return issues
