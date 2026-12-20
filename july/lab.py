"""Procedural editorial experiments. Every answer is derived from the take's parameters."""
import math
import random
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .sky import label

KINDS = ("beats","neighbours","sprint")
URL = "https://github.com/JulyArtistFeng/JulyArtist-Video-Creator/blob/main/july/lab.py"
GOLD="#ffba58"
CYAN="#68f7e5"
PINK="#ff6087"


def propose(seed):
    rng=random.Random(seed)
    base=rng.choice([220,247,294,330])
    delta=rng.randint(2,5)
    vertices=[]
    for i in range(14):
        a=i*2.4+rng.uniform(-.5,.5)
        radius=38+17*i
        vertices.append([round(math.cos(a)*radius),round(math.sin(a)*radius),rng.randrange(2)])
    head=rng.randint(14,27)
    boost=rng.randint(6,14)
    items=[
        ("耳朵实验室",["拍频","音乐","频率","声音"],{"base":base,"other":base+delta},
         ["两种声音，为什么会喘气？","不敲鼓，能听见节拍吗？"]),
        ("算法观察站",["机器学习","分类","近邻","KNN"],{"points":vertices,"k":rng.choice([3,5,7])},
         ["白点该站哪一边？","只问最近的，够吗？"]),
        ("极夜赛道",["竞速","反超","游戏","加速"],{"lead":head,"boost":boost},
         ["只剩两秒，还追得上吗？","领先就稳赢吗？"])]
    result=[]
    for kind,(series,tags,params,hooks) in zip(KINDS,items):
        result.append(dict(id=f"{kind}_{seed}",kind=kind,series=series,tags=tags,
            title=hooks[0],hook=hooks[seed%2],hooks=hooks,params=params,source=URL,
            question="揭晓之前，你选的是哪一个？"))
    return result


def develop(topic, strategy="", refs=None):
    p=topic["params"]
    kind=topic["kind"]
    if kind=="beats":
        a,b=p["base"],p["other"]
        answer=b-a
        lines=["先只听一个音。",f"它每秒振动{a}次。",f"再加入{b}赫兹的音。","听，音量开始一起一伏。",f"两音相差{answer}赫兹，每秒起伏{answer}次。"]
        shots=["单音","振动放大","双音进入","波形叠加","拍频"]
        cameras=["波形从暗部浮现","沿波峰推进","上下分轨","合成包络近景","拉开看完整节拍"]
    elif kind=="neighbours":
        points=sorted(p["points"],key=lambda q:q[0]**2+q[1]**2)
        k=p["k"]
        votes=sum(q[2] for q in points[:k])
        names=["青","粉"]
        answer=names[int(votes>k/2)]
        first=names[points[0][2]]
        lines=["白点没有标签。",f"离它最近的是{first}色。",f"这次让最近的{k}个点投票。",f"青色{k-votes}票，粉色{votes}票。",f"按多数票，白点归入{answer}色。"]
        shots=["未知样本","最近一点",f"K = {k}","计票","分类结果"]
        cameras=["俯视点阵","跟随距离扫描","半径扩张至第 K 点","高亮有效选票","推近中心揭晓"]
    else:
        h,v=p["lead"],p["boost"]
        gap=h-2*v
        answer="同时冲线" if not gap else ("金车胜" if gap>0 else "青车胜")
        lines=[f"金车领先{h}米。","金车秒速十米，离终点二十米。",f"青车加速，每秒多跑{v}米。",f"两秒能追回{2*v}米。",answer+("，正好追平。" if not gap else f"，两秒时相差{abs(gap)}米。")]
        shots=["起始差距","终点倒计时","青车加速","冲刺回放","终点判定"]
        cameras=["顶视双车","对准终点线","低角度追车","俯视慢动作回放","定格终点计量"]
    hook=topic["hooks"][1 if "结论前置" in strategy or (refs or {}).get("reference_shot_s",3) and
                        (refs or {}).get("reference_shot_s",3)<2 else int(topic["hook"]==topic["hooks"][1])]
    result=topic | {"answer":answer,"hook":hook,"style":topic["series"],"character":"同一组实验对象",
        "shots":[dict(scene="lab",kind=kind,params=p,index=i,label=name,camera=camera,line=line)
                 for i,(name,camera,line) in enumerate(zip(shots,cameras,lines,strict=True))]}
    return result


def fact(topic):
    p=topic["params"]
    if topic["kind"]=="beats":
        x=np.arange(48000)/48000
        signal=sum(np.exp(2j*np.pi*f*x) for f in p.values())
        a=abs(signal)
        truth=int(np.sum((a>np.roll(a,1))&(a>np.roll(a,-1))))
    elif topic["kind"]=="neighbours":
        nearest=sorted(p["points"],key=lambda q:math.hypot(*q[:2]))[:p["k"]]
        truth=max(("青","粉"),key=lambda c:sum("青粉"[point[2]]==c for point in nearest))
    else:
        gold=2
        blue=(p["lead"]+20)/(10+p["boost"])
        truth="金车胜" if blue>gold else "青车胜" if blue<gold else "同时冲线"
    if truth!=topic["answer"]:
        raise ValueError("计算与复核答案冲突")
    return {"url":URL,"method":"local_simulation","inputs":p,"answer":truth,
            "claim":topic["shots"][-1]["line"],"excerpt":str(p),"fresh":False}


@lru_cache(maxsize=3)
def background(kind):
    rgb={"beats":(80,32,88),"neighbours":(12,80,87),"sprint":(36,36,106)}[kind]
    y,x=np.mgrid[:1280,:720]
    gradient=np.exp(-((x-380)**2+(y-630)**2)/160000)
    data=gradient[:,:,None]*np.array(rgb)+[6,9,22]+np.random.default_rng(10).normal(0,1.3,(1280,720,1))
    return Image.fromarray(np.clip(data,0,255).astype("uint8"))


def picture(sh,u,t):
    kind,p,i=sh["kind"],sh["params"],sh["index"]
    im=background(kind).copy()
    d=ImageDraw.Draw(im)
    glow=Image.new("RGB",(360,640))
    g=ImageDraw.Draw(glow)
    def dot(x,y,r,col):
        d.ellipse((x-r,y-r,x+r,y+r),col)
        g.ellipse(((x-r)/2,(y-r)/2,(x+r)/2,(y+r)/2),col)
    if kind=="beats":
        beat=p["other"]-p["base"]
        for j in range(6):
            x=np.arange(0,721,3)
            freq=[3,7,5,4,3][i]
            a=np.sin(x/720*freq*6.28-7*t+j*.31)
            b=np.sin(x/720*(freq+beat)*6.28-7*t+j*.31-6.28*beat*t)
            for z,center,col in ([(a,515,CYAN),(b,770,PINK)] if i==2 else
                    [(a if i<2 else (a+b)/2,635,GOLD if i>2 else CYAN)]):
                y=center+z*(85 if i==2 else 195)*(1-j*.068)
                xy=list(zip(x.tolist(),y.tolist()))
                d.line(xy,col,4 if j==0 else 1)
                if j==0:g.line([(a/2,b/2) for a,b in xy],col,6)
        if i>=3:
            for n in range(beat):
                dot(360+(n-(beat-1)/2)*86,365,7+12*abs(math.cos(math.pi*t*beat)),GOLD)
        label(d,(360,884),[str(p["base"])+" Hz","× 1",str(p["other"])+" Hz","A + B",f"Δ  {beat} Hz"][i],38)
    elif kind=="neighbours":
        points=sorted(p["points"],key=lambda q:q[0]**2+q[1]**2)
        k=p["k"]
        scale=[.84,1.63,1.04,1.28,1.50][i]+.08*math.sin(4*t)
        angle=.16*math.sin(t)
        def pos(x,y):
            return 360+scale*(x*math.cos(angle)-y*math.sin(angle)),634+scale*(x*math.sin(angle)+y*math.cos(angle))
        for r in range(50,351,50):
            z=r*scale
            d.ellipse((360-z,634-z,360+z,634+z),None,"#335965",2)
        n=[0,1,1+int(u*(k-1)),k,k][i]
        for j,(x,y,c) in enumerate(points):
            a,b=pos(x,y)
            col=(CYAN,PINK)[c]
            if j<n:d.line((360,634,a,b),col,3)
            dot(a,b,(15 if j<n else 9)+2*math.sin(t*6+j),col)
        col="white" if i<4 else (CYAN,PINK)[int(sum(q[2] for q in points[:k])>k/2)]
        dot(360,634,25+4*math.sin(t*6),col)
        label(d,(360,634),"?" if i<4 else "✓",24,"#061830")
    else:
        sec=[0,0,2*u,2*u,2][i]
        scale=[11,12,11,10,10][i]
        finish=358+28*math.sin(t*2)
        for x in [118,360,602]:
            d.line((x,293,x,984),"#8395be",4)
        for j in range(14):
            y=300+(j*54+t*300)%684
            for x in (140,560):d.rectangle((x,y,x+12,y+18),"#5163aa")
        for j in range(22):
            for r in range(2):
                d.rectangle((118+j*22,finish+r*18,140+j*22,finish+r*18+18),("#dee9ff","#161521")[(j+r)%2])
        for j,(dist,col) in enumerate([(20-10*sec,GOLD),(20+p["lead"]-(10+p["boost"])*sec,CYAN)]):
            x=238+j*242
            y=finish+scale*dist
            d.polygon([(x-30,y+58),(x+30,y+58),(x,y+106+20*math.sin(28*t))],col)
            dot(x,y+40,31,col)
            d.polygon([(x,y),(x-51,y+80),(x-5,y+62),(x+51,y+80)],col)
            d.polygon([(x,y+19),(x-15,y+56),(x+15,y+56)],"#101834")
        label(d,(360,956),f"{sec:04.2f} s",28)
    glow=glow.filter(ImageFilter.GaussianBlur(12)).resize(im.size)
    from PIL import ImageChops
    return ImageChops.add(im,glow)


def layout(im,topic,sh,i,u,progress,caption,cover):
    d=ImageDraw.Draw(im,"RGBA")
    d.rectangle((0,0,720,285),(5,10,20,215))
    d.rectangle((0,986,720,1280),(5,10,20,215))
    label(d,(62,99),topic["series"],27,CYAN,"lm")
    label(d,(651,99),f"0{i+1}   /   05",23,GOLD,"rm")
    label(d,(360,213),topic["hook"] if i==0 else sh["label"],52)
    label(d,(360,1053),caption,38,GOLD)
    d.line((62,1130,654,1130),"#354047",3)
    d.line((62,1130,62+592*progress,1130),CYAN,4)
    label(d,(360,1180),"计算演示   /   AI 辅助制作",18)
    return im


def music(n,cues,shots):
    rate=48000
    x=np.arange(n)/rate
    kind=shots[0]["kind"]
    p=shots[0]["params"]
    if kind=="beats":
        env=np.clip((x-cues[2]/rate)*20,0,1)
        return .12*(np.sin(2*np.pi*p["base"]*x)+env*np.sin(2*np.pi*p["other"]*x))
    race=kind=="sprint"
    out=.053*np.sin(2*np.pi*55*x+3*np.sin(4*x))
    for i,at in enumerate(cues):
        z=x[:n-at]
        if race:
            out[at:]+=.06*np.sin(2*np.pi*(80*z+29*z*z))*np.exp(-z*.85)
        for j in range(7):
            k=at+round(rate*j*(.24 if race else .38))
            if k>=n:break
            z=x[:n-k]
            f=(110,164.81,220,277.18,329.63,440,554.36)[(i+j)%7]
            out[k:]+=.11*np.sin(2*np.pi*f*z)*np.exp(-z*5)*np.minimum(1,z*200)
    return out
