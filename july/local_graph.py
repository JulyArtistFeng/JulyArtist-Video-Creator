"""Local ComfyUI API bridge. The operator owns and verifies each offline graph."""
import json
import os
import re
import time
import urllib.parse
import urllib.request

from .research import NoRedirect, read_json
from .storage import encode

BASE = "http://127.0.0.1:8188/"
EXTENSIONS = {"image":(".png",".jpg",".jpeg",".webp"),"video":(".mp4",".webm",".mov"),
              "music":(".wav",".flac",".mp3"),"voice":(".wav",".flac",".mp3")}


def prepare(template,spec):
    graph = template["graph"]
    for node in graph.values():
        kind = node["class_type"]
        if re.search("API|Cloud|OpenAI|Gemini|Kling|Luma|Runway|Stability|BFL|Recraft|PixVerse|Vidu",kind,re.I):
            raise PermissionError("拒绝联网或可能计费的节点")
    prompt = spec.get("prompt") or spec.get("line") or spec.get("direction")
    if not prompt:
        raise ValueError("缺少模型输入")
    graph[str(template["input_node"])]["inputs"][template.get("field","text")] = prompt
    if "seconds_node" in template:
        graph[str(template["seconds_node"])]["inputs"][template["seconds_field"]] = spec["seconds"]
    return graph


def generate(kind,spec,target,template_path):
    if os.environ.get("JULY_TRUST_LOCAL")!="1":
        raise PermissionError("请先验证本地离线服务及工作流")
    template = read_json(template_path)
    graph = prepare(template,spec)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect)

    def query(route,data=None):
        req = urllib.request.Request(BASE+route,encode(data).encode() if data else None,
                                     {"Content-Type":"application/json"})
        with opener.open(req,timeout=25) as f:
            return json.loads(f.read(8_000_000))

    pid = query("prompt",{"prompt":graph})["prompt_id"]
    if not re.fullmatch("[a-zA-Z0-9_-]{1,100}",pid):
        raise ValueError("任务编号无效")
    deadline = time.monotonic()+900
    while time.monotonic()<deadline:
        row = query("history/"+pid).get(pid)
        if not row:
            time.sleep(1)
            continue
        if row.get("status",{}).get("status_str")=="error":
            raise ValueError("工作流失败")
        outputs = row["outputs"][str(template["output_node"])]
        for group in ("videos","images","audio","gifs"):
            for item in outputs.get(group,[]):
                if item.get("type")!="output" or not item["filename"].lower().endswith(EXTENSIONS[kind]):
                    continue
                url = BASE+"view?"+urllib.parse.urlencode({k:item.get(k,"") for k in
                                                          ("filename","subfolder","type")})
                if target.is_symlink():
                    raise ValueError("拒绝符号链接")
                with opener.open(url,timeout=90) as f,target.open("wb") as out:
                    while chunk := f.read(1024*1024):
                        if out.tell()+len(chunk)>512*1024*1024:
                            raise ValueError("单个素材过大")
                        out.write(chunk)
                if target.stat().st_size:
                    return target
        raise ValueError("未取得工作流输出")
    raise TimeoutError("工作流超时")
