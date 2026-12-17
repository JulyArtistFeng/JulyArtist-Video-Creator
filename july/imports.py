"""Map a creator's own cumulative CSV export to the common snapshot schema."""
import csv
import io
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import operations
from .storage import digest

FIELDS=("item_id","observed_at","plays","likes","comments","shares","completion_rate")


def observed(text):
    if re.fullmatch(r"[0-9]{9,10}",text):
        return int(text)
    dt=datetime.fromisoformat(text)
    if dt.tzinfo is None:
        raise ValueError("快照时间需要明确时区")
    return int(dt.timestamp())


def count(text):
    if not re.fullmatch(r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+)",text):
        raise ValueError("请使用精确累计计数，不能使用万、千或科学计数法")
    result=int(text.replace(",",""))
    if not 0<=result<2**63:
        raise ValueError("累计计数异常")
    return result


def rate(text,unit):
    try:
        if unit=="ratio" and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?",text):
            value=Decimal(text)
        elif unit=="percent" and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?%?",text):
            value=Decimal(text.removesuffix("%"))/100
        else:
            raise ValueError("完播率与指定单位不符")
    except InvalidOperation:
        raise ValueError("无效完播率") from None
    if not 0<=value<=1:
        raise ValueError("完播率越界")
    return str(value)


def ingest(db,path,mapping):
    if not mapping:
        return operations.ingest(db,path)
    columns=mapping["columns"]
    encoding=mapping.get("encoding","utf-8-sig")
    if (encoding not in ("utf-8-sig","gb18030") or set(columns)!=set(FIELDS)
            or len(set(columns.values()))!=len(FIELDS)
            or any(not isinstance(c,str) or not c.strip() for c in columns.values())
            or mapping.get("scope")!="cumulative"):
        raise ValueError("请明确指定七列累计统计及支持的编码")
    source="owner_csv:"+digest(Path(path))
    buffer=io.StringIO()
    out=csv.writer(buffer)
    out.writerow((*FIELDS,"source"))
    with Path(path).open(encoding=encoding,newline="") as file:
        rows=csv.DictReader(file)
        header=rows.fieldnames or []
        if len(header)!=len(set(header)) or not set(columns.values()).issubset(header):
            raise ValueError("导出表列名不匹配或重复")
        for row in rows:
            if None in row or None in row.values():
                raise ValueError("表格行宽不一致")
            item,when,*numbers,complete=[row[columns[k]].strip() for k in FIELDS]
            if not re.fullmatch(r"[0-9]{8,24}",item):
                raise ValueError("作品号须用原始文本，不能为科学计数法")
            out.writerow([item,observed(when),*map(count,numbers),rate(complete,mapping["unit"]),source])
    buffer.seek(0)
    return operations.ingest_file(db,buffer)
