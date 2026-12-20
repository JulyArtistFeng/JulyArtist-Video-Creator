"""Console interface. Never submits a social post."""
import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from . import media,operations,research,workflow
from .storage import Studio


def parser():
    p = argparse.ArgumentParser(prog="july",description="七月 · 本地短视频制片室")
    p.add_argument("--root",default=os.getenv("JULY_HOME","studio"))
    p.add_argument("--config",help="本地 JSON 配置")
    p.add_argument("--voice-profile",help="盲听选择的 Kokoro 音色设置")
    subs = p.add_subparsers(dest="cmd",required=True)
    desk = subs.add_parser("studio",help="启动本地制片室")
    desk.add_argument("--port",type=int,default=8765)
    desk.add_argument("--open",action="store_true",help="服务启动后用默认浏览器打开")
    desk.add_argument("--daily",metavar="HH:MM",help="服务运行时每日按本机时间制作一次")
    for cmd in ("doctor","verify","list","memory","dashboard","tick","research","queue","work"):
        subs.add_parser(cmd)
    create = subs.add_parser("run")
    create.add_argument("--topic")
    create.add_argument("--repeat",action="store_true")
    for cmd in ("approve","reject","receipt","history","retry"):
        s = subs.add_parser(cmd)
        s.add_argument("job")
        if cmd=="approve":
            s.add_argument("--reviewed-rights-facts-aigc",action="store_true",required=True)
        if cmd=="receipt":
            s.add_argument("item_id")
        if cmd=="retry":
            s.add_argument("--recover-interrupted",action="store_true")
    metrics=subs.add_parser("metrics")
    metrics.add_argument("csv")
    metrics.add_argument("--mapping",help="自有累计统计 CSV 的列名及单位配置")
    listen=subs.add_parser("audition")
    listen.add_argument("folder",type=Path)
    listen.add_argument("--line",default="你听，雨停了。它却把最后一格电，给了这朵花。")
    opening = subs.add_parser("openings", help="生成三秒开场离线盲测页")
    opening.add_argument("file", type=Path)
    opening.add_argument("output", type=Path)
    opening.add_argument("--alternative", type=float, help="替代镜头起点，单位秒")
    opening.add_argument("--cut", type=float, help="替换长度，单位秒")
    room = subs.add_parser("room",help="生成离线审片室")
    room.add_argument("file",type=Path)
    room.add_argument("output",type=Path)
    room.add_argument("--reference",action="append",type=Path,default=[])
    room.add_argument("--analysis-rights",action="store_true")
    room.add_argument("--title")
    a = subs.add_parser("analyze")
    a.add_argument("file")
    a.add_argument("--transcript")
    return p


def execute(db,args):
    settings = research.read_json(args.config) if args.config else {}
    if getattr(args,"voice_profile",None):
        from .casting import prepare
        if "recorded" in settings.get("voices",[]):
            raise ValueError("已有授权录音配置，请移走音色设置后再启动")
        settings.update(prepare(research.read_json(args.voice_profile)))
    cfg = workflow.config(settings)
    cmd = args.cmd
    if cmd=="studio":
        from .studio import serve
        serve(db.root,cfg,args.port,args.daily,args.open)
        return {"state":"closed"}
    if cmd=="audition":
        from .audition import audition
        return audition(args.folder.resolve(),cfg["voices"],args.line)
    if cmd=="doctor":
        return {"ffmpeg":media.binary(),"font":media.font_path(),"voices":cfg["voices"],
                "espeak":shutil.which("espeak-ng"),"windows_sapi_candidate":sys.platform=="win32",
                "piper":shutil.which("piper"),"local_models_configured":cfg["models"],
                "paid_calls":False,"auto_upload":False}
    if cmd=="verify":
        return verify_sources(cfg)
    if cmd=="research":
        return research.collect(cfg)
    if cmd=="room":
        from .room import export
        return export(args.file,args.output,args.reference,args.analysis_rights,args.title)
    if cmd=="openings":
        from .openings import screening
        return screening(args.file, args.output, args.alternative, args.cut)
    if cmd=="analyze":
        txt = Path(args.transcript).read_text("utf-8-sig") if args.transcript else ""
        from .editorial import study
        data=media.analyze(Path(args.file).resolve(),txt)
        return data | {"technique":study(data,txt,[])}
    if cmd=="queue":
        return {"queued":db.create(cfg)}
    if cmd=="work":
        first = db.db.execute("SELECT id FROM jobs WHERE state='queued' ORDER BY created LIMIT 1").fetchone()
        return workflow.Pipeline(db,first[0]).run() if first else {"queue":"empty"}
    if cmd=="run":
        if args.topic:
            cfg["topic"] = args.topic
        if args.repeat:
            cfg["allow_repeat"] = True
        return workflow.Pipeline(db,db.create(cfg)).run()
    if cmd=="tick":
        return workflow.tick(db,cfg)
    if cmd=="metrics":
        from .imports import ingest
        mapping=research.read_json(args.mapping) if args.mapping else cfg["metrics_mapping"]
        return ingest(db,args.csv,mapping)
    if cmd=="list":
        return [dict(r) for r in db.db.execute("SELECT id,topic,series,state,slot FROM jobs ORDER BY created DESC")]
    if cmd=="history":
        return db.history(args.job)
    if cmd=="memory":
        return [dict(r) for r in db.db.execute("SELECT * FROM memory")]
    if cmd=="retry":
        job = db.job(args.job)
        if args.recover_interrupted:
            with db.atomic():
                db.transition(args.job,"running","failed")
        elif job["state"] not in ("failed","rejected"):
            raise ValueError("仅重试失败或退回任务")
        replacement = cfg if args.config else json.loads(job["config"])
        jid = db.create(replacement)
        db.event(jid,"orchestrator","retry",{"previous":args.job})
        return workflow.Pipeline(db,jid).run()
    if cmd=="approve":
        return {"manual_delivery":operations.approve(db,args.job,args.reviewed_rights_facts_aigc)}
    if cmd=="receipt":
        operations.receipt(db,args.job,args.item_id)
        return {"state":"reported","verified_by_api":False}
    if cmd=="reject":
        with db.atomic():
            db.transition(args.job,"review","rejected")
        return {"state":"rejected"}
    return {"dashboard":str(db.root/"index.html")}


def verify_sources(cfg):
    """Probe trusted sources independently. Do not call models or reserve a production slot."""
    from urllib.parse import urlsplit
    settings = cfg | {"verify_online":True,"require_signals":False}
    result = research.collect(settings)
    counts = {url:sum(s["source"]==url for s in result["signals"]) for url in cfg["feeds"]}
    checks = []
    if cfg["observatory"]:
        from . import planetary
        for world in planetary.worlds():
            try:
                proof = planetary.verify(world["key"],True)
                checks.append({"id":world["key"],"status":"matched","hashes":proof["hashes"]})
            except (OSError,ValueError) as exc:
                checks.append({"id":world["key"],"status":"unverified","error":type(exc).__name__})
    for item in research.catalog(settings) if not (cfg["discovery"] or cfg["observatory"]) else []:
        try:
            evidence = research.check(item,settings)
            checks.append({"id":item["id"],"host":urlsplit(evidence["url"]).hostname,
                           "status":"matched","sha256":evidence["document_sha256"]})
        except (OSError, ValueError) as exc:
            checks.append({"id":item["id"],"status":"unverified","error":type(exc).__name__})
    passed = all(counts.values()) and not result["feed_errors"] and all(
        x["status"]=="matched" for x in checks)
    return {"state":"verified" if passed else "failed","retrieved_at":result["time"],
            "feed_counts":[{"host":urlsplit(k).hostname,"items":v} for k,v in counts.items()],
            "feed_errors":result["feed_errors"],"source_cards":checks}


def main():
    args = parser().parse_args()
    db = Studio(args.root)
    try:
        result = execute(db,args)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        if isinstance(result,dict) and result.get("state") in ("rejected","failed"):
            raise SystemExit(2)
    except Exception as exc:
        message = str(exc) if type(exc) in (ValueError,RuntimeError,PermissionError) else type(exc).__name__
        print("操作未完成 · "+message,file=sys.stderr)
        raise SystemExit(1) from None
    finally:
        operations.dashboard(db)
        db.db.close()
