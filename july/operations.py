"""Manual delivery and analysis of first-party cumulative snapshots."""
import csv
import html
import json
import re
import shutil
import time
import io
from pathlib import Path

from .storage import digest,save

BUNDLE = ("master.mp4","cover.png","captions.srt","douyin.txt","sources.json","qa.json","contact.jpg")


def package(folder,topic,evidence,qa,shots):
    if not qa["pass"] or digest(folder/"master.mp4")!=qa["sha256"]:
        raise ValueError("质检未通过或视频已更改")
    credits = list(dict.fromkeys(s["credit"] for s in shots if s.get("credit")))
    copy = "\n".join([topic["title"],topic["question"],"资料来源 "+" ".join(evidence.get("sources",[evidence["url"]])),
                      *credits,"AI 辅助制作","#"+topic["series"]])
    if len(copy)>1000:
        raise ValueError("发布文案过长")
    (folder/"douyin.txt").write_text(copy,"utf-8")
    expiry=[int(s["expires_at"]) for s in shots if s.get("expires_at") is not None]
    save(folder/"sources.json",{"evidence":evidence,"credits":credits,
                                "expires_at":min(expiry) if expiry else None})
    seal = {f:digest(folder/f) for f in BUNDLE}
    save(folder/"manifest.json",seal)
    return {"seal":seal,"delivery":"review_only","title":topic["title"]}


def verify(studio,jid,state):
    job = studio.job(jid)
    if job["state"]!=state or not job["seal"]:
        raise ValueError("当前状态禁止交付")
    folder = studio.folder(jid)
    if {f:digest(folder/f) for f in BUNDLE}!=json.loads(job["seal"]):
        raise ValueError("审核后文件已变动，请重新生产")
    return folder


def approve(studio,jid,confirmed):
    if not confirmed:
        raise ValueError("需要完成事实、成片、权利和声明审核")
    with studio.atomic():
        folder = verify(studio,jid,"review")
        expires=json.loads((folder/"sources.json").read_text("utf-8")).get("expires_at")
        if expires is not None and time.time()>=expires:
            raise PermissionError("素材授权已过期，请更新许可后重新生产")
        dest = folder/"delivery"
        staging = folder/"pending"
        staging.mkdir(exist_ok=False)
        try:
            for f,expected in json.loads(studio.job(jid)["seal"]).items():
                shutil.copyfile(folder/f,staging/f)
                if digest(staging/f)!=expected:
                    raise ValueError("交付期间文件已变动")
            staging.rename(dest)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        studio.transition(jid,"review","ready")
        studio.event(jid,"publishing","approved",{"editorial_and_rights":True,"uploaded":False})
    return str(dest)


def receipt(studio,jid,item):
    if not re.fullmatch(r"\d{8,24}",item):
        raise ValueError("请使用抖音作品链接中的纯数字作品编号")
    with studio.atomic():
        folder = verify(studio,jid,"ready")
        if any(digest(folder/"delivery"/f)!=v for f,v in json.loads(studio.job(jid)["seal"]).items()):
            raise ValueError("交付文件已改变")
        studio.transition(jid,"ready","reported",receipt=item)
        studio.event(jid,"publishing","user_reported",{"item":item,"verified_by_api":False})


def analyze(studio,jid):
    data = [dict(r) for r in studio.db.execute(
        "SELECT * FROM metrics WHERE job=? ORDER BY observed DESC LIMIT 2",(jid,))]
    row = data[0]
    rate = (row["likes"]+row["comments"]+row["shares"])/row["plays"] if row["plays"] else None
    return {"plays":row["plays"],"completion":row["complete"],"engagement_per_view":rate,
            "new_plays":row["plays"]-data[1]["plays"] if len(data)>1 else None,
            "observed":row["observed"],"source":row["source"]}


def learn(studio):
    rows = studio.db.execute("""
        SELECT j.series,m.* FROM metrics m JOIN jobs j ON m.job=j.id
        WHERE m.observed=(SELECT max(observed) FROM metrics WHERE job=m.job)
    """).fetchall()
    cohorts = {}
    for row in rows:
        cohorts.setdefault(row["series"],[]).append(row)
    for series,group in cohorts.items():
        views = sum(r["plays"] for r in group)
        completions = sum(r["plays"]*r["complete"] for r in group)
        actions = sum(r["comments"]+r["shares"]+r["likes"] for r in group)
        # Editorial smoothing parameters, not platform benchmarks.
        retention = (completions+200)/(views+500)
        interaction = min(.2,(actions+15)/(views+500))
        lift = round(max(-2,min(2,4*(retention-.4)+6*(interaction-.03))),4)
        action = ("样本少，先保留方向并测试另一种开头" if views<300 else
                  "将结论前置，缩短铺垫" if retention<.4 else
                  "保留节奏，尝试更具体的互动问题" if interaction<.03 else "保留开场结构，换新问题")
        studio.db.execute("INSERT OR REPLACE INTO memory VALUES(?,?,?,?,?)",
                          (series,len(group),views,lift,action))
    return {"memory":[dict(r) for r in studio.db.execute("SELECT * FROM memory ORDER BY series")]}


def ingest(studio,path):
    with Path(path).open(encoding="utf-8-sig",newline="") as f:
        return ingest_file(studio,f)


def manual(studio,jid,data):
    job=studio.job(jid)
    if job["state"]!="reported":
        raise ValueError("请先登记作品")
    text=io.StringIO()
    writer=csv.writer(text)
    writer.writerow(["item_id","observed_at","plays","likes","comments","shares","completion_rate","source"])
    writer.writerow([job["receipt"],int(time.time()),*(int(data[k]) for k in
                     ("plays","likes","comments","shares")),float(data["percent"])/100,"manual"])
    text.seek(0)
    return ingest_file(studio,text)


def ingest_file(studio,f):
    updates = set()
    with studio.atomic():
        rows = csv.DictReader(f)
        required = {"item_id","observed_at","plays","likes","comments","shares","completion_rate","source"}
        if not required.issubset(rows.fieldnames or []):
            raise ValueError("指标文件列不完整")
        for row in rows:
            link = studio.db.execute("SELECT id FROM jobs WHERE receipt=? AND state='reported'",
                                     (row["item_id"],)).fetchone()
            if not link:
                raise ValueError("未知或未登记作品")
            jid = link[0]
            observed,plays,likes,comments,shares = [int(row[k]) for k in
                ("observed_at","plays","likes","comments","shares")]
            complete = float(row["completion_rate"])
            if not (0<observed<=time.time()+300 and 0<=complete<=1 and
                    min(plays,likes,comments,shares)>=0 and row["source"].strip()):
                raise ValueError("指标或时间无效")
            record = (jid,observed,plays,likes,comments,shares,complete,row["source"])
            old = studio.db.execute("SELECT * FROM metrics WHERE job=? AND observed=?",(jid,observed)).fetchone()
            same_exported_counts=(old and old["source"].startswith("owner_csv:")
                                  and record[-1].startswith("owner_csv:") and tuple(old)[:-1]==record[:-1])
            if old and tuple(old)!=record and not same_exported_counts:
                raise ValueError("同一快照存在冲突")
            if not old:
                studio.db.execute("INSERT INTO metrics VALUES(?,?,?,?,?,?,?,?)",record)
                updates.add(jid)
        stats = {jid:analyze(studio,jid) for jid in sorted(updates)}
        memory = learn(studio)
        for jid,report in stats.items():
            studio.event(jid,"performance","ok",report)
            studio.event(jid,"learning","ok",memory)
    return {"updates":stats,**memory}


def dashboard(studio):
    esc = lambda val:html.escape(str(val))
    cards = []
    for r in studio.db.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT 60"):
        jid,state = r["id"],r["state"]
        folder = studio.folder(jid)
        qa = json.loads((folder/"qa.json").read_text("utf-8")) if (folder/"qa.json").exists() else {}
        detail = ""
        if r["seal"]:
            detail = f"""<video controls preload="none" poster="{jid}/cover.png" src="{jid}/master.mp4"></video>
            <div><a href="{jid}/douyin.txt">文案</a> · <a href="{jid}/sources.json">依据</a> ·
            <a href="{jid}/qa.json">质检</a> · <a href="{jid}/storyboard.json">分镜</a></div>"""
        cards.append(f"""<section><small>{jid}</small><h2>{esc(r["topic"] or "等待选题")} · {esc(state)}</h2>
            {detail}<p>{esc(qa.get("seconds","—"))} 秒 · 接口费用 {studio.total(jid)} 分</p></section>""")
    notes = "".join(f"<p>{esc(r['series'])} · {r['samples']} 条 · {r['plays']} 播放 · {esc(r['next_action'])}</p>"
                    for r in studio.db.execute("SELECT * FROM memory"))
    body = """<!doctype html><html lang="zh"><meta charset="UTF-8"><meta name="viewport" content="width=device-width">
    <title>七月 · 制片室</title><style>body{background:#091424;color:#ecf3f9;margin:5%;font:16px system-ui}
    small,a{color:#ffce7c}section{border-top:1px solid #386071;padding:18px 0}
    main{display:grid;gap:26px;grid-template-columns:repeat(auto-fit,minmax(255px,1fr))}
    video{width:100%;max-height:53vh;background:#060b14;margin:0 0 15px}p{color:#aac2d3}</style>
    <small>JULYARTIST / VIDEO CREATOR</small><h1>制片室</h1>
    <p>本地审片 · 先核对事实、画面、声音、权利和平台声明，再交付。reported 表示用户已登记回执。</p>"""
    save_page = studio.root/"index.html"
    save_page.write_text(body+notes+"<main>"+"".join(cards)+"</main></html>","utf-8")
