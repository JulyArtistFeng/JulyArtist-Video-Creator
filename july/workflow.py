"""Single-account production queue. Validate each agent boundary before advancing."""
import json
import sqlite3
import sys
import time
from datetime import date
from pathlib import Path

from . import lab,audio,edit,operations,providers,qa,research,planetary,assets
from .storage import digest,encode,save

DEFAULT = {
    "feeds":[],"signals":"","references":[],"catalog":"","focus":[],"topic":"",
    "verify_online":False,"require_signals":False,"allow_repeat":False,
    "models":[],"vision_models":[],"require_model":False,"budget_cents":0,
    "voices":["piper","sapi","espeak"] if sys.platform=="win32" else ["piper","espeak"],
    "model_cover":False,"model_music":False,"width":720,"fps":24,
    "max_reworks":1,"metrics_inbox":"","discovery":False,"article_hosts":[],
    "series":"今日新知","style":"冷暖对照，真实运动，连续光照","character":"同一位原创卡通讲解员",
    "experiments":False,"seed":7,"observatory":False,"score_only":False,"asset_pool":"","max_age_hours":0,"metrics_mapping":{},
    "verify_speech":False,"voice_mastering":False,"pitch_room":False,"observations":"","voice_profile":{}
}

CONTRACTS = {
    "trend": ((), {"signals":list,"mode":str}),
    "viral": (("trend",), {"references":list,"questions":list}),
    "strategy": (("trend","viral"), {"ranking":list,"selected":dict}),
    "fact": (("strategy",), {"url":str,"claim":str,"excerpt":str,"method":str}),
    "writer": (("strategy","fact","viral"), {"lines":list,"hook":str,"origin":str}),
    "storyboard": (("writer",), {"shots":list}),
    "director": (("storyboard",), {"style":str,"character":str,"shots":list}),
    "sound": (("director",), {"timeline":list,"voice_hashes":list}),
    "production": (("director","sound"), {"assets":dict,"renderer":str}),
    "editing": (("sound","production"), {"sha256":str,"attempt":int}),
    "qa": (("editing","fact"), {"pass":bool,"errors":list}),
    "publishing": (("qa",), {"seal":dict,"delivery":str})
}


def config(overrides):
    if set(overrides)-set(DEFAULT):
        raise ValueError("未知配置项 "+str(set(overrides)-set(DEFAULT)))
    cfg = DEFAULT | overrides
    if any(type(v) is not type(DEFAULT[k]) for k,v in cfg.items()):
        raise ValueError("配置类型错误")
    keys = ("feeds","focus","voices","models","vision_models","article_hosts")
    if any(not isinstance(s,str) for k in keys for s in cfg[k]):
        raise ValueError("列表项必须是字符串")
    if cfg["require_model"] and not cfg["models"]:
        raise ValueError("需要指定本地模型")
    if cfg["voice_profile"]:
        from .casting import profile
        profile(cfg["voice_profile"])
        if cfg["voices"]!=["kokoro"] or cfg["score_only"] or not cfg["verify_speech"]:
            raise ValueError("选定音色必须单独使用 Kokoro 并开启回听")
    if "recorded" in cfg["voices"] and cfg["voices"]!=["recorded"]:
        raise ValueError("授权录音需要单独指定，不允许自动换配音")
    if cfg["pitch_room"] and (not cfg["models"] or not (cfg["discovery"] or cfg["catalog"])):
        raise ValueError("多方案创作需配置本机模型以及动态发现或自有题库")
    if cfg["score_only"] and cfg["verify_speech"]:
        raise ValueError("纯配乐无法核听旁白")
    if cfg["experiments"] and (cfg["catalog"] or cfg["observatory"] or cfg["discovery"] or
            cfg["model_music"] or cfg["asset_pool"]):
        raise ValueError("计算实验使用独立选题、台词和配乐")
    if cfg["observatory"] and (cfg["discovery"] or cfg["catalog"]):
        raise ValueError("行星计算不能与动态文章或外部题库共用")
    if cfg["discovery"]:
        if not (cfg["models"] and cfg["feeds"] and cfg["article_hosts"]) or cfg["catalog"]:
            raise ValueError("动态选题需要模型、订阅源和正文域名白名单，且不能同时指定题库")
        cfg["require_model"] = True
    if cfg["budget_cents"]<0 or not 0<=cfg["max_reworks"]<=2:
        raise ValueError("预算或重试次数无效")
    if not 0<=cfg["max_age_hours"]<=8760:
        raise ValueError("订阅时效须在一年内")
    if cfg["width"] not in (720,1080) or cfg["fps"] not in (24,25,30):
        raise ValueError("仅接受 720 或 1080 竖屏及 24、25、30 fps")
    return cfg


class Pipeline:
    def __init__(self,studio,jid):
        self.studio,self.jid = studio,jid
        self.cfg = config(json.loads(studio.job(jid)["config"]))
        self.folder = studio.folder(jid)
        self.outputs = {}
        self.router = providers.Router(studio,jid,self.cfg,self.folder)

    def step(self,name,fn):
        inputs,expected = CONTRACTS[name]
        if not set(inputs).issubset(self.outputs):
            raise RuntimeError("缺少前置产物 "+name)
        self.studio.event(self.jid,name,"start",{"inputs":list(inputs)})
        t = time.monotonic()
        try:
            result = fn()
            if not isinstance(result,dict) or any(type(result.get(k)) is not v for k,v in expected.items()):
                raise ValueError("输出合同无效 "+name)
            path = self.folder/(name+".json")
            save(path,result)
            self.outputs[name] = result
            self.studio.event(self.jid,name,"ok",{"sha256":digest(path),"elapsed_s":round(time.monotonic()-t,3)})
            return result
        except Exception as exc:
            self.studio.event(self.jid,name,"error",{"type":type(exc).__name__})
            raise

    def run(self):
        db,jid,cfg,folder = self.studio,self.jid,self.cfg,self.folder
        with db.atomic():
            db.transition(jid,"queued","running")
        try:
            folder.mkdir(parents=True,exist_ok=True)
            report = self.produce()
        except Exception as exc:
            if db.job(jid)["state"]=="running":
                with db.atomic():
                    db.event(jid,"orchestrator","error",{"type":type(exc).__name__})
                    db.transition(jid,"running","failed")
            raise
        finally:
            if folder.exists():
                save(folder/"cost.json",{"external_api_cents":db.total(jid),"budget_cents":cfg["budget_cents"],
                     "excludes":["electricity","hardware","human time","unmetered third-party plugins"],
                     "calls":[dict(r) for r in db.db.execute("SELECT * FROM costs WHERE job=?",(jid,))]})
                save(folder/"audit.json",db.history(jid))
        return {"job":jid,"state":db.job(jid)["state"],"folder":str(folder),"qa":report}

    def produce(self):
        db,jid,cfg,route,folder = self.studio,self.jid,self.cfg,self.router,self.folder
        trend = self.step("trend",lambda:research.collect(cfg))
        refs = self.step("viral",lambda:research.reverse(cfg,trend,route))
        proposals = research.discover(db,cfg,trend,route) if cfg["discovery"] else None
        if cfg["experiments"]:
            proposals=lab.propose(cfg["seed"])
        if cfg["observatory"]:
            proposals = planetary.candidates(cfg)
        with db.atomic():
            picked = self.step("strategy",lambda:research.rank(db,cfg,trend,refs,jid,proposals))
            topic = picked["selected"]
            db.db.execute("UPDATE jobs SET topic=?,series=? WHERE id=?",(topic["id"],topic["series"],jid))
        if cfg["experiments"]:
            topic=lab.develop(topic,picked["strategy"],refs)
            fact=self.step("fact",lambda:lab.fact(topic))
            picked=picked | {"selected":topic}
        elif cfg["observatory"]:
            fact = self.step("fact",lambda:planetary.verify(topic["world"],cfg["verify_online"]))
            topic = planetary.develop(topic,fact,"结论前置" in picked["strategy"])
            picked = picked | {"selected":topic}
        else:
            fact = self.step("fact",lambda:research.check(topic,cfg))
        draft = self.step("writer",lambda:providers.script(picked,fact,refs,cfg,route))
        if draft["origin"]=="pitch_room" or cfg["experiments"]:
            topic=topic | {"hook":draft["hook"],"title":draft["title"]}
        board = self.step("storyboard",lambda:providers.storyboard(topic,draft))
        plan = self.step("director",lambda:providers.direct(topic,board))

        def speak(repair_indices=(),speed=1.05):
            if cfg["score_only"]:
                self.clips = None
                items=[]
                for sh in plan["shots"]:
                    sec=max(2.5,len(sh["line"])/5.8)
                    items.append(range(round(sec*audio.RATE)))
                return {"timeline":edit.timing(plan["shots"],items,cfg["fps"]),
                        "voice_hashes":[],"mode":"instrumental"}
            if repair_indices:
                from . import speech
                paths=[folder/f"v{i}.wav" for i in range(len(plan["shots"]))]
                db.charge(jid,"kokoro-repair",0)
                speech.synthesize([paths[i] for i in repair_indices],
                    [plan["shots"][i]["line"] for i in repair_indices],speed=speed,sid=cfg["voice_profile"].get("sid"))
                self.clips=audio.load_clips(paths)
            else:
                self.clips = route.narrate(plan["shots"])
            from .audition import assess,soften
            if cfg["voice_mastering"]:
                self.clips=[soften(x) for x in self.clips]
            timing=edit.timing(plan["shots"],self.clips,cfg["fps"])
            if cfg["voices"]==["recorded"]:
                timing[0]["credit"]=" · ".join(filter(None,[timing[0].get("credit"),(folder/"narrator.txt").read_text("utf-8")]))
            return {"timeline":timing,"mode":"narrated","acoustics":[assess(x) for x in self.clips],
                    "voice_hashes":[digest(folder/f"v{i}.wav") for i in range(len(self.clips))]}

        timeline = self.step("sound",speak)["timeline"]
        if sum(s["frames"] for s in timeline)>cfg["fps"]*120:
            raise ValueError("超过两分钟上限")
        def acquire():
            if cfg["asset_pool"] and not hasattr(self,"assets"):
                timeline[:]=assets.match(timeline,cfg["asset_pool"],cfg["fps"])
            self.assets = route.footage(timeline,topic)
            return {"assigned":[{"shot":i,"tags":s["matched_tags"],"offset":s["offset"]} for i,s in
                                enumerate(timeline) if s.get("matched_tags")],
                    "assets":{k:{"filename":v.name,"sha256":digest(v)} for k,v in self.assets.items()},
                    "renderer":"simulation" if cfg["experiments"] else "observatory" if cfg["observatory"] else
                               "licensed_or_model" if "0" in self.assets else "orbital"}

        def review():
            result = qa.inspect(folder,timeline,cfg)
            if cfg["experiments"]:
                if timeline[-1]["line"]!=fact["claim"] or lab.fact(topic)!=fact:
                    result["errors"].append("experiment_mismatch")
                    result["pass"]=False
                result["scope"]="technical_and_recomputed_answer"
            if cfg["observatory"]:
                result["errors"].extend(planetary.audit(fact,timeline))
                result["pass"]=not result["errors"]
                result["scope"]="technical_and_orbital_consistency"
            if result["pass"] and cfg["verify_speech"]:
                from . import speech
                db.charge(jid,"paraformer",0)
                result["speech"]=speech.inspect(folder/"master.mp4",timeline,cfg["fps"])
                if not result["speech"]["pass"]:
                    result["pass"]=False
                    result["errors"].append("speech_mismatch")
            if result["pass"] and cfg["vision_models"]:
                result["editor"] = route.critique(timeline,fact)
                if not result["editor"]["pass"] or result["editor"]["issues"]:
                    result["pass"] = False
                    result["errors"].append("editorial")
            return result

        self.step("production",acquire)
        for attempt in range(1+cfg["max_reworks"]):
            def cut():
                audio.mix(folder,timeline,self.clips,cfg["fps"],self.assets.get("music"),bool(attempt))
                edit.render(folder,topic,timeline,cfg,self.assets,bool(attempt))
                return {"sha256":digest(folder/"master.mp4"),"attempt":attempt}
            self.step("editing",cut)
            report = self.step("qa",review)
            save(folder/f"review-{attempt}.json",report)
            if report["pass"]:
                break
            if attempt<cfg["max_reworks"]:
                db.event(jid,"orchestrator","rework",{"issues":report["errors"]})
                if ("speech_mismatch" in report["errors"] and cfg["observatory"]
                        and cfg["voices"]==["kokoro"]):
                    failed=[r["shot"] for r in report["speech"]["shots"] if not r["pass"]]
                    speed=(.94,.88)[attempt]
                    db.event(jid,"sound","retake",{"shots":failed,"speed":speed})
                    timeline=self.step("sound",lambda:speak(failed,speed))["timeline"]
                    if sum(s["frames"] for s in timeline)>cfg["fps"]*120:
                        raise ValueError("重新配音后超过两分钟上限")
                    self.step("production",acquire)
                if any(e.startswith(("frozen","editorial","flat")) for e in report["errors"]):
                    if any(s["scene"]=="clip" and not s.get("file") for s in timeline):
                        for s in timeline:
                            s["prompt"] += "保持主体身份，强化真实动作和连续运镜，避免静帧。"
                        self.step("production",acquire)
        if report["pass"]:
            package = self.step("publishing",lambda:operations.package(folder,topic,fact,report,timeline))
            with db.atomic():
                db.transition(jid,"running","review",seal=encode(package["seal"]))
        else:
            with db.atomic():
                db.transition(jid,"running","rejected")
        return report


def tick(db,cfg):
    if cfg["metrics_inbox"]:
        from .imports import ingest
        for path in sorted(Path(cfg["metrics_inbox"]).glob("*.csv")):
            ingest(db,path,cfg["metrics_mapping"])
    slot = date.today().isoformat()
    with db.atomic():
        row = db.db.execute("SELECT id,state FROM jobs WHERE slot=?",(slot,)).fetchone()
        if row:
            return dict(row)
    try:
        jid = db.create(cfg,slot)
    except sqlite3.IntegrityError:
        other = db.db.execute("SELECT id,state FROM jobs WHERE slot=?",(slot,)).fetchone()
        if not other:
            raise
        return dict(other)
    return Pipeline(db,jid).run()
