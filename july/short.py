"""Render a standalone director's cut with a custom stereo score and review evidence."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import wave

import numpy as np
from PIL import Image
from .media import binary, analyze, samples, scan, ff
from .storage import digest,save

def soundtrack(folder,duration):
    rate=48000
    t=np.arange(round(duration*rate))/rate
    rng=np.random.default_rng(74)
    out=np.zeros((len(t),2))
    def tone(at,f,d,g,pan=0,fall=0,attack=.018,bell=False):
        i=round(at*rate)
        a=t[:min(round(rate*d),len(t)-i)]
        phase=2*np.pi*(f*a+fall*a*a/2/d)
        env=np.minimum(1,a/attack)*np.exp(-a*(3.4 if bell else 1.9)/d)*np.minimum(1,(d-a)*10)
        y=np.sin(phase+.025*np.sin(21*a))+.23*np.sin(2.003*phase)+.09*np.sin(3.01*phase)
        if bell:y+=.19*np.sin(4.14*phase)*np.exp(-10*a)
        out[i:i+len(a)]+=g*(env*y)[:,None]*np.sqrt([1-pan,1+pan])
    # Rain and distant low-frequency air. Leave room for the blackout.
    for i in range(2):
        noise=rng.normal(0,.009,len(t))
        out[:,i]+=noise-np.roll(noise,1)*.51+np.convolve(noise,np.ones(40)*.19,'same')
    for i,ch in enumerate([(146.83,220,329.63),(116.54,174.61,261.63),(98,146.83,246.94),
                           (130.81,196,293.66),(73.42,110,164.81),(98,146.83,220),(146.83,220,369.99)]):
        at=[0,2,4.21,6.86,9.48,11.76,14][i]
        for j,hz in enumerate(ch):
            tone(at+j*.067,hz,3.27,.061-.009*j,(j-1)*.44,attack=.38)
        tone(at,ch[0]*.5,2.8,.092,attack=.13)
    for at in [.14,.83,1.52]:
        tone(at,871,.18,.072,-.15,-143,.006)
        tone(at,108,.36,.14,0,-67)
    for at in [2.29,4.1,5.17,6.88,9.67,10.48,14.04,14.54]:
        tone(at,160,.16,.085,-.28,-106,.004)
        tone(at,1691,.055,.018,.12,-579,.003)
    for at,hz in [(2.52,440),(3.54,329.63),(4.58,293.66),(5.12,440),(5.77,659.25),
                  (6.92,523.25),(7.09,659.25),(7.42,783.99),(8.12,987.77),(8.39,1174.66),
                  (11.42,1174.66),(12.11,880),(12.84,659.25),(13.49,440),
                  (14.05,587.33),(14.22,880),(14.51,1108.73),(15.36,1174.66)]:
        tone(at,hz,2.18,.065,.52*np.sin(at),bell=True,attack=.008)
    tone(5.9,176,1.01,.055,.29,483,.23)
    tone(9.43,334,.87,.094,-.21,-303)
    tone(13.41,82,.68,.11,-.25,180,.35)
    bed=out.copy()
    for delay,vol in [(.139,.15),(.237,.12),(.393,.08),(.596,.056)]:
        n=int(rate*delay)
        out[n:]+=bed[:-n,::-1]*vol
    out*=np.interp(t,[0,.04,9.82,10.47,11.25,11.83,duration-1,duration],[0,1,1,.085,.095,.85,1,0])[:,None]
    out=np.tanh(out*1.44)
    out*=min(.87/abs(out).max(),.112/np.sqrt(np.mean(out**2)))
    with wave.open(str(folder/'mix.wav'),'wb') as w:
        w.setparams((2,2,rate,0,'NONE',''))
        w.writeframes((out*32767).astype('<i2').tobytes())


def continuity(path,rate):
    """Check the intended light exchange against decoded pixels, without renderer IDs."""
    import cv2
    reader=cv2.VideoCapture(str(path))
    points={2:"awake",5.85:"offering",8.38:"bloom",10.54:"blackout",15.25:"relit"}
    audit={}
    try:
        for t,beat in points.items():
            reader.set(cv2.CAP_PROP_POS_FRAMES,round(t*rate))
            ok,img=reader.read()
            if not ok:raise ValueError("关键帧解码失败")
            b,g,r=cv2.split(cv2.resize(img,(180,320)))
            white=(r>247)&(g>239)&(b>180)
            audit[beat]={"cyan":int(((b>216)&(g>214)&(r<190)).sum()),
                         "light":int(white.sum()),"amber":int(((r>155)&(r.astype(int)>g*1.35)&(b<104)).sum())}
    finally:
        reader.release()
    issues=[]
    if audit["awake"]["cyan"]<15:issues.append("opening_eyes")
    if min(audit[k]["light"] for k in ("offering","bloom","relit"))<45:issues.append("light_missing")
    if audit["blackout"]["light"]>32:issues.append("blackout_missing")
    if min(audit[k]["amber"] for k in ("awake","offering","blackout","relit"))<40:issues.append("shell_palette")
    return audit,issues


def petal_offset(image):
    """Signed distance in a 180 x 320 crop reference. Positive means petals below the core."""
    r,g,b=image[97:213,60:146].astype("f").transpose(2,0,1)
    gold=(r>185)&(g>105)&(b<g*.82)&(r>g*1.1)
    petals=(r>67)&(r<215)&(g<98)&(r>1.6*g)&(r>1.4*b)
    if min(gold.sum(),petals.sum())<70:
        return None
    return float(np.median(np.where(petals)[0])-np.median(np.where(gold)[0]))


def flower_check(path):
    raw=ff("-i",path,"-an","-vf","select='eq(n,66)+eq(n,95)',scale=180:320",
           "-fps_mode","passthrough","-pix_fmt","rgb24","-f","rawvideo","pipe:1")
    offsets=[petal_offset(frame) for frame in np.frombuffer(raw,np.uint8).reshape(-1,320,180,3)]
    return {"petal_offsets":offsets,"drooped":len(offsets)==2 and None not in offsets
            and offsets[0]<0 and offsets[1]>8}


def review(path,marks,rate,insert=False):
    frames=scan(path,hz=8).astype('f')
    wave=samples(path)
    checks=[]
    for i,(a,b) in enumerate(zip(marks,marks[1:])):
        s=frames[round(a*8):round(b*8)]
        motion=np.abs(np.diff(s,axis=0)).mean(axis=(1,2))
        checks.append({"shot":i+1,"center_variation":round(float(s[:,26:100,12:60].std()),2),
                       "moving":round(float(np.mean(motion>.5)),3)})
    audit,errors=continuity(path,rate)
    if insert:
        audit["bud"]=flower_check(path)
        if not audit["bud"]["drooped"]:
            errors.append("flower_droop_missing")
    for q in checks:
        if q["moving"]<.38 or q["center_variation"]<9:errors.append(q["shot"])
    if abs(len(frames)/8-marks[-1])>.14 or abs(len(wave)/48000-marks[-1])>.1:errors.append("duration")
    if not .02<np.sqrt(np.mean(wave**2))<.24 or np.max(abs(wave))>.99:errors.append("audio")
    return {"sha256":digest(path),"fps":rate,"shots":checks,"light_check":audit,"issues":errors,
            "technical_pass":not errors,"state":"review" if not errors else "rejected",
            "human_checks":["角色外形与视线","能否看懂交换的代价","音效是否刺耳","花粉回程是否明确"]}


def run():
    from .firefly import Lens, CUTS as original_cuts, BEATS as original_beats
    p=argparse.ArgumentParser()
    p.add_argument("--lib",required=True)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--width",type=int,choices=[360,720,1080],default=720)
    p.add_argument("--insert",action="store_true",help="加拍花苞低垂的近景")
    p.add_argument("--choice",action="store_true",help="加入收手、低头与抬眼的反应镜头")
    args=p.parse_args()
    if args.choice:
        args.insert=True
    CUTS,BEATS=original_cuts.copy(),original_beats.copy()
    if args.insert:
        CUTS.insert(2,64/24)
        BEATS.insert(2,("花苞垂下","越过机器人肩侧，向花蕊推进","下行音符回应警报"))
    if args.choice:
        CUTS.insert(4,5.25)
        BEATS.insert(3,("犹豫","推近，低头护住电芯，眨眼再望向花","收低配乐，心跳两次后停顿"))
    out=args.output
    out.mkdir(exist_ok=False,parents=True)
    take=False
    if args.choice:
        from .decision import audition
        take=audition(args.lib,out)
    lens=Lens(args.lib,args.width)
    fps=24
    soundtrack(out,CUTS[-1])
    if args.choice:
        from .decision import score_mix, inspect
        score_mix(out/"mix.wav")
    save(out/"board.json",[dict(start=a,end=b,beat=c,camera=d,audio=e) for a,b,(c,d,e) in zip(CUTS,CUTS[1:],BEATS)])
    cmd=[binary(),"-v","error","-nostdin","-f","rawvideo","-pix_fmt","rgb24","-s",f"{lens.w}x{lens.h}",
         "-r",str(fps),"-i","pipe:0","-i",str(out/"mix.wav"),"-c:v","libx264","-crf","16","-preset","fast",
         "-pix_fmt","yuv420p","-c:a","aac","-b:a","192k","-movflags","+faststart",str(out/"master.mp4")]
    mids=[round(fps*(a+b)/2) for a,b in zip(CUTS,CUTS[1:])]
    sheet=Image.new("RGB",(180*len(mids),320))
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for i in range(round(fps*CUTS[-1])):
            image,mask=lens.frame(i/fps,args.insert,take)
            proc.stdin.write(image.tobytes())
            if i in mids:
                sheet.paste(Image.fromarray(image).resize((180,320)),(mids.index(i)*180,0))
                print("shot",mids.index(i)+1,flush=True)
            if i==round(5.87*fps):Image.fromarray(image).save(out/"cover.png")
        proc.stdin.close()
        if proc.wait():raise RuntimeError("encoder failed")
    sheet.save(out/"contact.jpg",quality=95)
    report=review(out/"master.mp4",CUTS,fps,args.insert)
    if args.choice:
        report["performance"]=take
        report["decision"]=inspect(out/"master.mp4")
        report["issues"].extend(report["decision"]["errors"])
        if report["issues"]:
            report.update(technical_pass=False,state="rejected")
    save(out/"qa.json",report)
    save(out/"analysis.json",analyze(out/"master.mp4"))
    (out/"douyin.txt").write_text("它把最后一格电给了一朵花。\\n如果是你，会留下这一格电吗？\\n原创动画《借光》 · AI 辅助制作 #无对白动画",encoding="utf8")
    print(report)
    if report["issues"]:raise SystemExit(2)

if __name__=="__main__":
    run()
