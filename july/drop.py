"""Receive local MP4 previews via the loopback studio. Discard bytes after review."""
from email import policy
from email.parser import BytesParser
import secrets
from tempfile import TemporaryDirectory
from pathlib import Path

from . import room

LIMIT=80*1024*1024


def receive(content_type, body, nonce):
    if len(body)>LIMIT or len(content_type)>250 or any(c in content_type for c in "\r\n"):
        raise ValueError("文件合计请控制在 80 MB 以内")
    msg=BytesParser(policy=policy.default).parsebytes(b"Content-Type: "+content_type.encode("ascii")+b"\r\n\r\n"+body)
    if msg.get_content_type()!="multipart/form-data" or not msg.is_multipart() or msg.defects:
        raise ValueError("请重新选择待审文件")
    parts=list(msg.iter_parts())
    if len(parts)>7:
        raise ValueError("最多导入三部参考片")
    fields={}
    files=[]
    for part in parts:
        key=part.get_param("name",header="content-disposition")
        if part.is_multipart() or part.defects or part.get_content_disposition()!="form-data":
            raise ValueError("不支持嵌套内容")
        if part["Content-Transfer-Encoding"]:
            raise ValueError("仅接受浏览器直接提交的视频")
        data=part.get_payload(decode=True)
        if key in ("nonce","rights"):
            if key in fields or len(data)>128:
                raise ValueError("表单字段重复或超长")
            fields[key]=data
        elif key in ("source","references"):
            if not data and key=="references":
                continue
            if len(data)<16 or data[4:8]!=b"ftyp":
                raise ValueError("请选用标准 MP4 文件")
            files.append((key,data))
        else:
            raise ValueError("未知表单字段")
    if not secrets.compare_digest(fields.get("nonce",b""),nonce.encode()) or fields.get("rights")!=b"yes":
        raise PermissionError("请确认有权在本机分析所选视频")
    if sum(k=="source" for k,_ in files)!=1 or len(files)>4:
        raise ValueError("请选择一部自己的短片，最多三部参考片")
    with TemporaryDirectory() as temp:
        refs=[]
        for i,(key,data) in enumerate(files):
            path=Path(temp)/f"clip{i}.mp4"
            path.write_bytes(data)
            if key=="source":
                source=path
            else:
                refs.append(path)
        return room.build(source,room.reference_files(refs,True),"本地短片")
