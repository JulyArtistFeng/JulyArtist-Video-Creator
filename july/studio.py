"""Loopback-only review and operations desk. No uploads to social platforms."""
import html
import json
import re
import secrets
import threading
import time
from contextlib import closing
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import operations, workflow
from .storage import Studio

LABELS = {"queued":"排队中","running":"制作中","review":"待审片","ready":"待手动发布",
          "reported":"已登记","rejected":"退回","failed":"失败"}
TYPES = {"mp4":"video/mp4","png":"image/png","jpg":"image/jpeg","txt":"text/plain; charset=utf-8",
         "json":"application/json; charset=utf-8","srt":"text/plain; charset=utf-8"}
HELP = {"trend":"检查订阅网络、信号来源和时效设置。",
        "viral":"检查参考片、转录路径和分析许可。",
        "strategy":"当前没有可用的新选题。请补充题库，或核对匹配信号。演练可使用独立工作目录。",
        "fact":"资料未能核对。请检查网络并复核原始出处。",
        "writer":"检查本机模型、开场和每镜口播长度。",
        "sound":"检查配音引擎、音色授权和本地模型路径。",
        "production":"检查素材授权、摘要、时长和视频生成工作流。",
        "editing":"检查中文字体、FFmpeg 与各段素材时长。",
        "qa":"检查成片、独立复审模型及其环境变量。"}


def esc(x):
    return html.escape(str(x),quote=True)


def get(folder,name):
    p=folder/(name+".json")
    return json.loads(p.read_text("utf-8")) if p.is_file() else {}


def page(db,nonce,selected="",message="",busy=False):
    jobs=[dict(r) for r in db.db.execute("SELECT * FROM jobs ORDER BY created DESC LIMIT 80")]
    current=next((x for x in jobs if x["id"]==selected),jobs[0] if jobs else None)
    menu=[]
    for job in jobs:
        jid=job["id"]
        title=get(db.folder(jid),"writer").get("hook",job["topic"] or "正在研究选题")
        cls="active" if job==current else ""
        stamp=datetime.fromtimestamp(job["created"]).strftime("%m.%d  %H:%M")
        menu.append(f'<a href="/?job={jid}" class="job {cls}"><small>{stamp} · {LABELS[job["state"]]}</small>'
                    f'<strong>{esc(title)}</strong></a>')
    markup=Path(__file__).with_name("studio.html").read_text("utf-8")
    def form(action,body="",button="确认",kind="primary"):
        jid=current["id"] if current else ""
        return (f'<form method="post" action="/action"><input type="hidden" name="nonce" value="{nonce}">'
                f'<input type="hidden" name="job" value="{jid}"><input type="hidden" name="action" value="{action}">'
                f'{body}<button class="{kind}">{button}</button></form>')
    active=busy or any(r["state"]=="running" for r in jobs)
    create='<span class="working">正在制作…</span>' if active else form("produce",button="＋  制作下一条")
    detail='<div class="empty"><small>01 / FIRST CUT</small><h1>开始第一条短片</h1><p>用当前配置自动选题、制作和审片。作品会留在本机，等待你确认。</p></div>'
    if current:
        jid=current["id"]
        state=current["state"]
        folder=db.folder(jid)
        writer=get(folder,"writer")
        quality=get(folder,"qa")
        info=get(folder,"fact")
        media=f"/media/{jid}/"
        event=db.db.execute("SELECT role,status FROM events WHERE job=? ORDER BY seq DESC LIMIT 1",(jid,)).fetchone() or ("orchestrator",state)
        playable=state in ("review","ready","reported") and current["seal"]
        title=writer.get("title",current["topic"] or "正在研究选题")
        visual=(f'<video controls playsinline preload="metadata" poster="{media}cover.png" src="{media}master.mp4"></video>'
                if playable else f'<div class="waiting">{LABELS[state]}<br><small>{esc(event[0])} · {esc(event[1])}</small></div>')
        notes=""
        if playable:
            notes=(f'<p class="numbers">{quality["seconds"]:.1f} s　 /　{int(quality["width"])} × {int(quality["height"])}　'
                   f'/　{int(quality["fps"])} fps</p><nav>'
                   + "".join(f'<a href="{media}{key}" target="_blank">{title}</a>' for key,title in
                             [("contact.jpg","分镜图"),("sources.json","事实依据"),("qa.json","质检"),("douyin.txt","发布文案")])
                   +'</nav>')
            notes+='<div class="screen">'+form("room",button="打开逐镜审片室",kind="secondary")+'</div>'
            summary=get(folder,"viral").get("comparison",{})
            ranking=get(folder,"strategy").get("ranking",[])
            if ranking:
                leader=ranking[0]
                hits=leader.get("matches",[])
                signals="".join(f'<p>{esc(x.get("title",""))} · {esc(x.get("source",""))}</p>' for x in hits[:5])
                related=leader.get("context_only",[])
                notes+=('<details><summary>查看选题依据与备选开场</summary>'
                        +f'<p>匹配信号 {len(hits)} 条 · 参考片 {summary.get("samples",0)} 部</p>'
                        +(signals or '<p>暂无匹配信号，按题库或需求选题。</p>')
                        +(''.join(f'<p>仅背景关联，未计分 · {esc(t)}</p>' for t in related[:3]))
                        +''.join(f'<p>{esc(t)}</p>' for t in writer.get("alternatives",[]))
                        +'<p>'+esc(writer.get("decision",""))+'</p></details>')
        elif state in ("failed","rejected"):
            err=db.db.execute("SELECT role,payload FROM events WHERE job=? AND status='error' AND role!='orchestrator' ORDER BY seq DESC LIMIT 1",(jid,)).fetchone()
            notes='<p>检查项　'+esc("、".join(quality.get("errors",[])) or
                         (err[0]+" / "+json.loads(err[1])["type"] if err else "请查看任务日志"))+'</p>'
            notes+='<p>'+esc(HELP.get(err[0],"请查看 history 中的失败步骤。") if err else
                             "已退回。请复核内容和授权，调整配置后再制作。")+'</p>'
        if quality.get("speech"):
            speech=quality["speech"]
            notes+=('<details><summary>查看逐镜语音识别结果</summary>'+
                    "".join(f'<p>{r["shot"]+1:02}　{esc(r["heard"])}　·　字符错误率 {r["cer"]:.1%}</p>'
                            for r in speech["shots"])+'</details>')
        script="".join(f'<li><em>{n:02}</em><span>{esc(s)}</span></li>' for n,s in enumerate(writer.get("lines",[]),1))
        controls=""
        if state=="review":
            controls=form("approve",'<label><input required type="checkbox" name="checked" value="yes"> 已听完整片，确认人声自然、画面清楚，已核对事实、素材权利与 AI 声明</label>',"通过并导出")
            controls+=form("reject",button="退回",kind="secondary")
        if state=="ready":
            controls=('<p>文件已导出到本机任务的 delivery 目录。请在抖音官方客户端确认账号、声明并自行发布。</p>'
                      f'<a href="{media}master.mp4" download>下载已审视频</a>　<a href="{media}cover.png" download>封面</a>'
                      +form("receipt",'<label>发布后的数字作品号<input required type="text" name="item" pattern="[0-9]{8,24}"></label>',"登记作品"))
        if state=="reported":
            controls=form("snapshot",'<p>登记本次观测的累计统计</p><div class="fields">'+
                "".join(f'<label>{label}<input required type="number" min="0" {attrs} name="{key}"></label>'
                    for label,key,attrs in [("播放","plays",""),("赞","likes",""),("评论","comments",""),
                    ("分享","shares",""),("完播率 %","percent",'max="100" step="0.01"')])+'</div>',"保存并复盘")
        proof="已在线比对" if info.get("fresh") else "离线资料"
        detail=f"""<article><div class="preview">{visual}</div><section>
        <small>{esc(current["series"] or "自动选题")}　 /　{LABELS[state]}　 /　{proof}</small>
        <h1>{esc(title)}</h1>{notes}<ol>{script}</ol><div class="actions">{controls}</div>
        <footer>任务 {jid}　 ·　 接口费 {db.total(jid)} 分</footer></section></article>"""
    insights="".join(f'<p><b>{esc(r["series"])}</b> · {r["samples"]} 条 · {r["plays"]} 播放<br>{esc(r["next_action"])}</p>'
                     for r in db.db.execute("SELECT * FROM memory ORDER BY series"))
    values={"nonce":nonce,"notice":('<p class="notice">'+esc(message)+'</p>') if message else "",
            "create":create,"menu":"".join(menu),"review":detail,"count":str(len(jobs)),
            "refresh":'<meta http-equiv="refresh" content="8">' if active and
            (not current or current["state"] in ("running","queued")) else "",
            "insights":insights or "<p>登记作品表现后，这里会显示下一条建议。</p>"}
    return re.sub(r"\{\{(\w+)\}\}",lambda m:values[m[1]],markup).encode()


class Desk(ThreadingHTTPServer):
    def __init__(self, root, cfg, port=8765):
        super().__init__(("127.0.0.1",port),Handler)
        self.root,self.cfg=root,cfg
        self.host=f"127.0.0.1:{self.server_port}"
        self.nonce=secrets.token_urlsafe(32)
        self.lock=threading.Lock()
        self.review_lock=threading.Lock()

    def submit(self,daily=False):
        if not self.lock.acquire(False):
            raise ValueError("已有本地制作任务")
        jid=None
        try:
            if not daily:
                queue=Studio(self.root)
                with closing(queue.db):
                    jid=queue.create(self.cfg)
        except BaseException:
            self.lock.release()
            raise
        def produce():
            db=None
            try:
                db=Studio(self.root)
                if daily:
                    workflow.tick(db,self.cfg)
                else:
                    workflow.Pipeline(db,jid).run()
            except Exception as exc:
                print("制作未完成",type(exc).__name__,flush=True)
            finally:
                try:
                    if db:
                        operations.dashboard(db)
                finally:
                    if db:
                        db.db.close()
                    self.lock.release()
        threading.Thread(target=produce,daemon=False).start()
        return jid


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def end_headers(self):
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        if getattr(self,"is_review",False):
            self.send_header("Content-Security-Policy","sandbox allow-scripts allow-downloads; default-src 'none'; media-src data:; script-src 'unsafe-inline'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        else:
            self.send_header("Content-Security-Policy","default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        super().end_headers()

    def dispatch(self,post):
        if self.headers.get("Host") != self.server.host:
            return self.send_error(403)
        db=Studio(self.server.root)
        try:
            url=urlsplit(self.path)
            if post:
                if url.path=="/review-local":
                    from .drop import LIMIT, receive
                    if (self.headers.get("Origin")!="http://"+self.server.host or
                        self.headers.get_content_type()!="multipart/form-data"):
                        return self.send_error(403)
                    size=int(self.headers.get("Content-Length","0"))
                    if not 0<size<=LIMIT:
                        raise ValueError("文件合计请控制在 80 MB 以内")
                    if not self.server.review_lock.acquire(False):
                        raise ValueError("审片室正在生成，请稍后再试")
                    try:
                        self.connection.settimeout(90)
                        body=receive(self.headers["Content-Type"],self.rfile.read(size),self.server.nonce)
                    finally:
                        self.server.review_lock.release()
                    return self.review_page(body)
                if (url.path!="/action" or self.headers.get("Origin")!="http://"+self.server.host or
                        self.headers.get_content_type()!="application/x-www-form-urlencoded"):
                    return self.send_error(403)
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<4096:
                    return self.send_error(400)
                values=parse_qs(self.rfile.read(size).decode(),keep_blank_values=True)
                data={k:v[0] for k,v in values.items()}
                if not secrets.compare_digest(data.get("nonce","").encode(),self.server.nonce.encode()):
                    return self.send_error(403)
                action,jid=data["action"],data["job"]
                if action=="room":
                    return self.review_room(db,jid)
                if action=="produce":
                    jid=self.server.submit()
                elif action=="approve":
                    operations.approve(db,jid,data.get("checked")=="yes")
                elif action=="receipt":
                    operations.receipt(db,jid,data["item"])
                elif action=="reject":
                    with db.atomic():
                        db.transition(jid,"review","rejected")
                elif action=="snapshot":
                    operations.manual(db,jid,data)
                else:
                    raise ValueError("未知操作")
                self.send_response(303)
                self.send_header("Location","/?job="+jid)
                return self.end_headers()
            if url.path=="/":
                return self.document(db,parse_qs(url.query).get("job",[""])[0])
            m=re.fullmatch(r"/media/([a-f0-9]{16})/([a-z]+\.[a-z0-9]+)",url.path)
            if not m or m[2] not in operations.BUNDLE:
                return self.send_error(404)
            job=db.job(m[1])
            if job["state"] not in ("review","ready","reported") or not job["seal"]:
                return self.send_error(404)
            source=db.folder(m[1])/m[2]
            if source.is_symlink() or source.resolve().parent!=db.folder(m[1]):
                return self.send_error(403)
            if operations.digest(source)!=json.loads(job["seal"])[m[2]]:
                return self.send_error(409)
            self.stream(source)
        except (KeyError,ValueError,PermissionError,FileNotFoundError) as exc:
            self.document(db,"",str(exc) if type(exc) in (ValueError,PermissionError) else "输入或文件无效",400)
        except (ConnectionResetError,BrokenPipeError):
            pass
        except Exception:
            self.send_error(409)
        finally:
            db.db.close()

    def review_room(self,db,jid):
        from .room import build
        job=db.job(jid)
        if job["state"] not in ("review","ready","reported") or not job["seal"]:
            return self.send_error(403)
        source=db.folder(jid)/"master.mp4"
        if source.is_symlink() or source.resolve().parent!=db.folder(jid):
            return self.send_error(403)
        if not self.server.review_lock.acquire(False):
            raise ValueError("审片室正在生成，请稍后再试")
        try:
            body=build(source,get(source.parent,"viral").get("references",[]),
                       get(source.parent,"writer").get("title","逐镜审片"),json.loads(job["seal"])["master.mp4"])
        finally:
            self.server.review_lock.release()
        return self.review_page(body)

    def review_page(self,body):
        self.send_response(200)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.is_review=True
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        self.dispatch(True)

    def do_GET(self):
        self.dispatch(False)

    def document(self,db,selected,message="",status=200):
        body=page(db,self.server.nonce,selected,message,self.server.lock.locked())
        self.send_response(status)
        self.send_header("Content-Type","text/html; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def stream(self,path):
        size=path.stat().st_size
        start,end=0,size-1
        request=self.headers.get("Range")
        if request:
            match=re.fullmatch(r"bytes=(\d+)-(\d*)",request)
            if not match:
                return self.send_error(416)
            start,end=int(match[1]),min(end,int(match[2] or end))
            if start>end:
                return self.send_error(416)
        self.send_response(206 if request else 200)
        if request:
            self.send_header("Content-Range",f"bytes {start}-{end}/{size}")
        self.send_header("Accept-Ranges","bytes")
        self.send_header("Content-Type",TYPES[path.suffix[1:]])
        self.send_header("Content-Length",str(end-start+1))
        self.end_headers()
        with path.open("rb") as f:
            f.seek(start)
            left=end-start+1
            while left>0:
                chunk=f.read(min(left,131072))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left-=len(chunk)


def serve(root,cfg,port,daily,open_browser=False):
    with Desk(root,cfg,port) as desk:
        stop=threading.Event()
        if daily:
            if not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",daily):
                raise ValueError("使用 HH:MM 设置本机运行时间")
            def schedule():
                last=None
                while not stop.is_set():
                    now=datetime.now()
                    if now.strftime("%H:%M")>=daily and now.date()!=last and not desk.lock.locked():
                        try:
                            desk.submit(daily=True)
                            last=now.date()
                        except ValueError:
                            pass
                    stop.wait(20)
            threading.Thread(target=schedule,daemon=True).start()
        print("七月制片室  http://"+desk.host,flush=True)
        if open_browser:
            import webbrowser
            threading.Thread(target=webbrowser.open,args=("http://"+desk.host,),daemon=True).start()
        try:
            desk.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            stop.set()
