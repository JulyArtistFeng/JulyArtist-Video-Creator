"""Cross-topic production and paired cut localisation on identical encoded files."""
import argparse
import json
import re
import subprocess
from pathlib import Path

from july import lab, media, workflow
from july.storage import Studio, digest, save


def score(truth, found, tolerance=.15):
    # Maximum chronological one-to-one matching within a fixed tolerance.
    i=j=tp=0
    while i<len(truth) and j<len(found):
        if found[j]<truth[i]-tolerance:
            j+=1
        elif found[j]>truth[i]+tolerance:
            i+=1
        else:
            tp+=1
            i+=1
            j+=1
    return {"tp":tp,"fp":len(found)-tp,"fn":len(truth)-tp}


def detect(path):
    from scenedetect import detect as scenes, ContentDetector, AdaptiveDetector
    analysis=media.analyze(path)
    results={"JulyArtist":analysis["cut_candidates_s"], "GraphicChanges":analysis["graphic_changes_s"]}
    args=media.command("-i",path,"-v","info","-an","-vf","select='gt(scene,0.30)',showinfo","-f","null","-")
    log=subprocess.run(args,capture_output=True,check=True,timeout=180).stderr.decode(errors="replace")
    results["FFmpeg"]=list(map(float,re.findall(r"pts_time:\s*([0-9.]+)",log)))
    for detector in (ContentDetector(),AdaptiveDetector()):
        found=scenes(str(path),detector,show_progress=False)
        results[type(detector).__name__]=[a.get_seconds() for a,b in found[1:]]
    return results


def benchmark(root):
    rows=[]
    totals={}
    for audit in sorted(root.glob("*/qa.json")):
        folder=audit.parent
        def read(name):
            return json.loads((folder/(name+".json")).read_text("utf-8"))
        qa=read("qa")
        path=folder/"master.mp4"
        if not qa["pass"] or qa["sha256"]!=digest(path):
            raise ValueError("失效或未通过审核的成片")
        shots=read("sound")["timeline"]
        truth=[s["start"]/qa["fps"] for s in shots[1:]]
        found=detect(path)
        for name,times in found.items():
            total=totals.setdefault(name,dict(tp=0,fp=0,fn=0))
            for key,value in score(truth,times).items():
                total[key]+=value
        rows.append(dict(kind=shots[0]["kind"],file=qa["sha256"],planned=truth,found=found,
                         opening=read("writer")["hook"],writer=read("writer")["origin"]))
    if set(r["kind"] for r in rows)!=set(lab.KINDS):
        raise ValueError("题材覆盖不足")
    for d in totals.values():
        d["f1"]=round(2*d["tp"]/(2*d["tp"]+d["fp"]+d["fn"]),4)
    save(root/"comparison.json",dict(tolerance_s=.15,rows=rows,totals=totals))
    print("RESULT",json.dumps(totals),flush=True)


def batch(root,seed,model=""):
    db=Studio(root)
    try:
        for _ in lab.KINDS:
            cfg=workflow.config(dict(score_only=True,experiments=True,seed=seed,
                                     models=[model] if model else [],require_model=bool(model)))
            result=workflow.Pipeline(db,db.create(cfg)).run()
            if result["state"]!="review":
                raise ValueError(result["qa"])
            folder=Path(result["folder"])
            draft=json.loads((folder/"writer.json").read_text("utf-8"))
            if model and draft["origin"]!="local_model_and_computed":
                raise ValueError("模型未执行")
            print("TAKE",draft["origin"],draft["hook"],result["qa"]["seconds"],flush=True)
    finally:
        db.db.close()


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("root",type=Path)
    p.add_argument("--seed",type=int,default=37)
    p.add_argument("--model",default="")
    p.add_argument("--compare-only",action="store_true")
    a=p.parse_args()
    if not a.compare_only:
        batch(a.root,a.seed,a.model)
    benchmark(a.root)
