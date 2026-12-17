"""A small orthographic planet renderer and articulated pilot. All artwork is procedural."""
from functools import lru_cache
from math import cos, sin, pi, tau
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from .media import font_path
from .sky import noise
from .planetary import quantity

WARM = "#ffce7a"
ICE = "#8aebed"
PAPER = "#fff6e5"


@lru_cache(maxsize=60)
def face(px):
    path = font_path()
    return ImageFont.truetype(path, px, index=2 if "NotoSansCJK" in path else 0)


def lettering(im, xy, text, px, fill=PAPER, anchor="mm", width=610):
    d = ImageDraw.Draw(im)
    while px>16 and d.textlength(text,face(px))>width:
        px -= 1
    x,y=xy
    d.text((x+1,y+3),text,"#051123",face(px),anchor=anchor,stroke_width=2)
    d.text(xy,text,fill,face(px),anchor=anchor,stroke_width=1,stroke_fill="#0b1527")


@lru_cache(maxsize=1)
def stars():
    rng = np.random.default_rng(75)
    y,x = np.mgrid[0:1420,0:920].astype("f")
    clouds = noise(640,[(5,.58),(12,.29),(32,.15),(76,.11),(200,.08),(420,.05)],rng)
    field = np.asarray(Image.fromarray(clouds.astype("f")).resize((920,1420)))
    fog = np.exp(-((y+x*.95-1030+field*165)/221)**2)
    bg = [3,8,21]+(fog*np.clip(field+.5,0,2))[...,None]*[25,45,61]
    bg += np.exp(-((x-780)**2+(y-675)**2)/70000)[...,None]*[74,27,26]
    bg += rng.normal(size=field.shape)[...,None]*1.2
    im=Image.fromarray(np.clip(bg,0,255).astype("uint8"))
    d=ImageDraw.Draw(im)
    for i in range(2600):
        x,y=rng.integers(0,920),rng.integers(0,1420)
        v=int(rng.integers(70,235))
        d.point((x,y),(v,v,min(255,v+40)))
        if i<110:
            d.ellipse((x-1,y-1,x+1,y+1),(v,v,230))
        if i<21:
            d.line((x-5,y,x+5,y),"#769bae")
            d.line((x,y-7,x,y+7),"#a4c2d7")
            d.ellipse((x-1,y-1,x+1,y+1),PAPER)
    return im


@lru_cache(maxsize=1)
def aura():
    y,x=np.mgrid[-1:1:301j,-1:1:301j]
    a=np.exp(-5*(x*x+y*y))
    return Image.fromarray((a*225).astype("uint8"))


def glow(im,x,y,r,color):
    x,y,r=round(x),round(y),int(r)
    im.paste(color,(x-r,y-r,x+r,y+r),aura().resize((r*2,r*2)))


@lru_cache(maxsize=4)
def texture(world):
    rng=np.random.default_rng(sum(map(ord,world)))
    octave=[(6,.36),(19,.27),(46,.16),(105,.09),(255,.055),(700,.04)]
    row=noise(1024,octave,rng)
    y,x=np.mgrid[0:1024,0:1024]
    if world in ("venus","jupiter"):
        flow=y+13*np.sin(8*tau*x/1024+row*3)+row*25
        wind=np.zeros_like(row)
        for k in range(5):
            n=2**k
            wind += np.sin(flow*.034*n+x*.006*n+row*3)*(.42/n**.6)
        if world=="jupiter":
            v=.51+.19*np.sin(.053*flow)+.37*wind+.16*row
            storm=((x-670)/85)**2+((y-600)/33)**2
            v-=.45*np.exp(-storm)
            ramp=[[71,30,23],[173,90,58],[221,178,141],[252,232,203]]
        else:
            v=.49+.36*wind+.28*row+.10*np.sin((x+y)*.064+row*5)
            ramp=[[96,42,14],[200,101,35],[253,191,93],[255,239,191]]
    else:
        v=.52+.50*row+.08*np.sin((x+y)*.011)
        if world=="mercury":
            for _ in range(1900):
                cx,cy=rng.integers(0,1024,2)
                rad=int(3+rng.pareto(1.5)*5)%36+1
                sub=v[max(cy-rad-3,0):cy+rad+4,max(cx-rad-3,0):cx+rad+4]
                by,bx=np.indices(sub.shape)
                dx=bx+max(cx-rad-3,0)-cx
                dy=by+max(cy-rad-3,0)-cy
                dist=np.hypot(dx,dy)/rad
                sub+=.24*np.exp(-((dist-1)*6)**2)-.23*np.maximum(1-dist**2,0)
            ramp=[[25,27,36],[99,89,86],[182,169,151],[242,231,211]]
        else:
            v=np.where(abs(y-512)>425+row*36,1,v)
            ramp=[[44,17,19],[128,48,22],[235,115,68],[245,216,187]]
    # A mirrored second half keeps the longitudinal seam continuous.
    rgb=np.stack([np.interp(v,[0,.32,.69,1],channel) for channel in zip(*ramp)],axis=2)
    return np.concatenate([rgb,rgb[:,::-1]],axis=1).astype("uint8")


@lru_cache(maxsize=3)
def projection(n):
    y,x=np.mgrid[-1:1:complex(n),-1:1:complex(n)].astype("f")
    z=np.sqrt(np.maximum(0,1-x*x-y*y))
    latitude=np.int32((.5+np.arcsin(y)/pi)*1023)
    longitude=np.int32(np.arctan2(x,z)/tau*2048)
    rim=(1-z)**3
    sun=np.maximum(0,x*.79-y*.56+z*.2)
    shadow=.03+.97*np.power(sun,.58)
    emission=rim[...,None]*sun[...,None]*np.array([104,123,151],dtype="f")
    emission+=np.clip(1-sun*9,0,1)[...,None]*np.array([0,5,15],dtype="f")
    alpha=np.clip(255*(1-x*x-y*y)*n*.3,0,255).astype("uint8")
    return latitude,longitude,shadow[...,None],emission,alpha


def planet(im,sh,x,y,r,turn):
    n=512 if r>170 else 256 if r>75 else 120
    lat,lon,shadow,emission,alpha=projection(n)
    world=sh["world"]
    rgb=texture(world)[lat,(lon+int(2048*turn))%2048]*shadow+emission
    rgba=np.dstack((np.minimum(rgb,255).astype("uint8"),alpha))
    tile=Image.fromarray(rgba)
    x,y,r=round(x),round(y),round(r)
    glow(im,x+r*.48,y-r*.48,r*1.37,sh["color"])
    tile=tile.resize((2*r,2*r),Image.Resampling.BILINEAR)
    im.paste(tile,(x-r,y-r),tile)


def pilot(im,x,y,size,t,angle=0):
    """Separate tail, gloves, visor, eyebrows and eyes respond to elapsed time."""
    tile=Image.new("RGBA",(640,640))
    d=ImageDraw.Draw(tile)
    blue,ink,cream,red="#197282","#102435","#fff2cc","#ed6d34"
    def circle(cx,cy,r,c,edge=None,w=3):
        d.ellipse((cx-r,cy-r,cx+r,cy+r),c,edge,w)
    wave=sin(t*3)
    # Sway the tail independently of the pressure suit.
    tip=194+23*wave
    d.polygon([(286,505),(207,527),(110,498),(62,438),(42,tip+108),
               (114,tip+153),(181,406),(250,409)],red,ink,7)
    d.polygon([(42,tip+108),(114,tip+153),(147,402),(104,394),(106,430),(64,413)],cream)
    for dx in (-1,1):
        ax=320+dx*79
        d.rounded_rectangle((ax-21,416,ax+21,556),18,blue,ink,7)
        d.rounded_rectangle((ax-35,514,ax+35,564),20,cream,ink,7)
        ay=392+dx*wave*21
        d.line((ax,411,ax+dx*58,ay),ink,51)
        d.line((ax,411,ax+dx*58,ay),blue,38)
        circle(ax+dx*62,ay,29,cream,ink,6)
    d.rounded_rectangle((216,312,424,501),62,blue,ink,10)
    d.rounded_rectangle((256,402,384,469),18,ink)
    d.arc((267,416,356,460),180,350,ICE,5)
    circle(359,436,9,WARM)
    circle(320,234,191,"#163b55",ink,11)
    circle(320,234,182,"#173649","#aef8ff",8)
    for dx in (-1,1):
        circle(320+dx*181,241,43,ink)
        circle(320+dx*181,241,32,blue,cream,4)
    ey=sin(t*1.9)*6
    def points(pts):
        return [(320+a,b+ey) for a,b in pts]
    for dx in (-1,1):
        d.polygon(points([(dx*136,224),(dx*115,95),(dx*39,158)]),red)
        d.polygon(points([(dx*110,198),(dx*103,126),(dx*60,164)]),"#7e2931")
    d.polygon(points([(-137,208),(-82,151),(0,137),(82,151),(137,208),(151,270),
                      (67,332),(0,358),(-67,332),(-151,270)]),red)
    for dx in (-1,1):
        d.polygon(points([(0,293),(dx*64,264),(dx*146,244),(dx*151,270),(dx*67,332),
                          (0,358)]),cream)
        cx=320+dx*71+sin(t*2)*6
        cy=229+ey
        if t%3.7<.13:
            d.arc((cx-18,cy-12,cx+18,cy+9),0,180,ink,7)
        else:
            d.ellipse((cx-13,cy-22,cx+13,cy+18),ink)
            circle(cx+5,cy-12,5,PAPER)
        d.line((cx-16,cy-37,cx+16,cy-39+dx*5),ink,6)
    d.polygon(points([(-24,274),(24,274),(0,300)]),ink)
    circle(207,149+ey,9,"#ffcb4e","#fff5aa")
    d.arc((153,65,487,399),204,294,"#e4ffff",10)
    d.arc((162,76,478,392),31,69,"#66bfc8",5)
    d.arc((166,80,474,388),217,238,"#faffff",15)
    tile=tile.rotate(angle+sin(t*2)*4,Image.Resampling.BICUBIC)
    tile=tile.resize((size,size),Image.Resampling.LANCZOS)
    im.paste(tile,(int(x-size/2),int(y-size/2+10*wave)),tile)


def clock_duel(im,sh,u,t):
    d=ImageDraw.Draw(im)
    m=sh["numbers"]
    ratios=m["turns_per_orbit"]
    r=220
    x,y=339,574
    for rad,c,part in [(r,WARM,u),(r-38,ICE,u*ratios)]:
        box=(x-rad,y-rad,x+rad,y+rad)
        d.ellipse(box,outline="#324259",width=4)
        # For rapid rotation show progress towards the year's total, not a strobing hand.
        shown=u if ratios>4 else part
        a=(shown%1)*360
        if shown>=1 and abs(a)<.01:
            a=360
        d.arc(box,-90,a-90,c,11)
        q=tau*shown
        cx,cy=x+rad*sin(q),y-rad*cos(q)
        d.ellipse((cx-10,cy-10,cx+10,cy+10),c)
    planet(im,sh,x,y,126,t*.04)
    lettering(im,(x,853),f"公转  {u:.2f} 圈",30,WARM)
    amount=f"{u*ratios:.2f}" if ratios<4 else str(round(u*ratios))
    caption=f"累计自转  {amount} / {round(ratios)} 圈" if ratios>4 else f"自转  {amount} 圈"
    lettering(im,(x,900),caption,30,ICE)


def picture(sh,u,t):
    a=sh["action"]
    m=sh["numbers"]
    dx,dy=int(83+65*sin(.18*t)),int(65+54*cos(.29*t))
    im=stars().crop((dx,dy,dx+720,dy+1280))
    d=ImageDraw.Draw(im)
    color=sh["color"]
    for j in range(17):
        x,y=(163*j+19*t)%750,(j*323+24*t)%1280
        d.ellipse((x,y,x+2,y+2),"#acc6da")
    if a=="arrival":
        planet(im,sh,530-u*122,632-96*u,346-78*u,.5-.14*u)
        pilot(im,157+u*81,790-u*16,round(356-37*u),t,-13)
    elif a=="orbit":
        x,y,r=338,571,231
        for j in range(0,360,5):
            d.arc((x-r,y-r,x+r,y+r),j,j+2,"#b9b093",3)
        d.arc((x-r,y-r,x+r,y+r),-90,-90+360*u,WARM,5)
        glow(im,x,y,188,"#ff641c")
        for j in range(46):
            q=j*.59+t*.04
            length=76+9*sin(j*12+2*t)
            d.line((x+cos(q)*60,y+sin(q)*60,x+cos(q)*length,y+sin(q)*length),"#ffc077",2)
        d.ellipse((x-61,y-61,x+61,y+61),"#ffefb8")
        px,py=x+sin(u*tau)*r,y-cos(u*tau)*r
        planet(im,sh,px,py,49,t*.06)
        lettering(im,(341,877),"公转一圈  ≈  "+quantity(m["year_days"]),33,WARM)
    elif a=="spin":
        sign=-1 if m["retrograde"] else 1
        r=237
        x,y=345,568
        planet(im,sh,x,y,r,.25+sign*u)
        # Gold point is attached to a fixed longitude and disappears behind the limb.
        p=-tau*sign*u
        for i in range(21):
            b=-pi/2+i*pi/20
            bx,by=x+r*sin(b),y+46*cos(b)
            d.ellipse((bx-2,by-2,bx+2,by+2),ICE)
        if cos(p)>0:
            px,py=x+sin(p)*r,y+46*cos(p)
            d.ellipse((px-14,py-14,px+14,py+14),outline=PAPER,width=4)
            d.ellipse((px-7,py-7,px+7,py+7),WARM)
        lettering(im,(341,877),"自转一圈  ≈  "+quantity(abs(m["spin_days"])),33,ICE)
    elif a=="duel":
        clock_duel(im,sh,min(1,u*1.11),t)
    elif a=="dawn":
        x=340+108*sin(u*pi)
        y=750-218*sin(u*pi)
        glow(im,x,y,310,"#f76118")
        glow(im,x,y,151,"#ffbb52")
        d.ellipse((x-52,y-52,x+52,y+52),"#fffaca")
        for j in range(10):
            r=873+j*2
            d.arc((340-r,1560-r,340+r,1560+r),236,304,color,3)
        d.ellipse((-533,687,1213,2433),"#0c192b")
        for j in range(3):
            pts=[(i,750+65*j+34*sin(i*.014+u*3+j)+13*cos(i*.04+t*.8)) for i in range(-10,740,5)]
            d.polygon(pts+[(740,1180),(-10,1180)],["#1d2d40","#122031","#071021"][j])
        lettering(im,(340,855),"平均太阳日  ≈  "+quantity(m["solar_day"]),33,WARM)
    else:
        planet(im,sh,300-u*61,540+u*14,229-79*u,.1+.15*u)
        pilot(im,488-u*70,722+15*sin(t),round(360+118*u),t,13)
    return im


def layout(im,topic,sh,i,u,progress,caption,cover):
    d=ImageDraw.Draw(im,"RGBA")
    lettering(im,(57,99),topic["series"],25,ICE,"lm",350)
    lettering(im,(631,99),sh["world"].upper()+"    /    "+str(i+1).zfill(2),20,PAPER,"rm",255)
    d.line((57,140,633,140),(169,216,224,77),2)
    d.line((57,140,57+progress*576,140),WARM,3)
    lettering(im,(345,214),sh["label"],68 if i==0 else 53,PAPER)
    if caption:
        d.rounded_rectangle((40,953,649,1047),30,(3,11,23,217))
        lettering(im,(345,996),caption,42,WARM if cover else PAPER,width=566)
    lettering(im,(345,1099),"时间按地球计   ·   示意动画   ·   AI 辅助制作",20,"#9bb5cc")
    return im
