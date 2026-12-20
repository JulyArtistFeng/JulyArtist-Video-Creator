"""Last light. An original articulated short, in metres, seconds and linear RGB."""
import ctypes as ct
from concurrent.futures import ThreadPoolExecutor
from math import sin,cos,pi
import os
from pathlib import Path
import cv2
import numpy as np

cv2.setNumThreads(1)
v=lambda *a: np.array(a,dtype=float)
def unit(x): return x/np.linalg.norm(x)
def blend(a,b,t): return a+(b-a)*t
def ease(t,a,b):
    x=max(0,min(1,(t-a)/(b-a)))
    return x*x*(3-2*x)
def rot(y=0,z=0,x=0):
    a,b=cos(y),sin(y)
    c,d=cos(z),sin(z)
    e,f=cos(x),sin(x)
    return np.array([[a,0,b],[0,1,0],[-b,0,a]]) @ np.array([[c,-d,0],[d,c,0],[0,0,1]]) @ np.array([[1,0,0],[0,e,-f],[0,f,e]])

CUTS=[0,1.75,4.25,6.9,9.1,11.25,14,16.5]
BEATS=[
 ("电量告急","微距后移，红灯映上面罩","三声低电量警报"),
 ("看见枯花","低机位横移，视线引向右下","雨滴与舵机"),
 ("交出光核","跟拍手心向右伸出，光核脱手","电容放电与升调"),
 ("花开","从花蕊近景拉开，花瓣依次伸展","玻璃琴泛音"),
 ("熄灭","切回眼睛，视线下落，头部失去支撑","电机失速后留白"),
 ("回赠","全景看花粉逆风返回胸前","反向重现三音动机"),
 ("重启","眼部特写推进，金色眼睛重新亮起","高八度回应")]
BLACK=v(.017,.028,.043)
COPPER=v(.99,.205,.018)
GOLD=v(1,.54,.08)
WHITE=v(.92,.78,.57)
TEAL=v(.07,.38,.34)
ICE=v(.13,.85,1)
I=np.eye(3)

def stage(t, insert=False, choice=False):
    objects=[]
    def ell(p,r,color,gloss=.42,emit=0,R=I,tag=2):
        objects.append((np.asarray(p),np.broadcast_to(r,3),R,color,gloss,emit,tag))
    def rod(a,b,r,color,tag=2):
        u=unit(b-a)
        w=unit(np.cross(u,v(0,0,1) if abs(u[2])<.96 else v(0,1,0)))
        ell((a+b)/2,[r,np.linalg.norm(b-a)/2+r*.47,r],color,.64,0,np.array([w,u,np.cross(w,u)]).T,tag)
    # A glance at the cell and a protective pull-in precede the offer.
    doubt=(ease(t,4.12,4.57)-ease(t,4.76,5.23)) if choice else 0.
    resolve=(ease(t,4.89,5.22)-ease(t,5.25,5.82)) if choice else 0.
    reach=ease(t,5.04,6.31) if choice else ease(t,4.15,6.12)
    off=ease(t,9.44,10.04)
    on=ease(t,13.98,14.37)
    bow=ease(t,9.7,10.77)-ease(t,14.15,15.45)
    bloom=ease(t,6.87,8.7)
    drift=.023*sin(t*3)*(1-bow)
    body=v(-.40,.70+drift,.02)
    head=body+v(.045+.13*bow,.657-.19*bow,.071+.14*bow)
    R=rot(.13+.38*ease(t,1.4,3.15)-.32*on,-.07-.14*reach+.22*on+.033*sin(t*3),.01+.16*reach+.49*bow)
    # Each option uses the same rig and lighting.
    yaw,tilt,look,pan,dolly={
        "guarded":(.36,.28,.078,0.,0.),
        "measured":(.21,.215,.035,-.24,-.06),
        "close":(.165,.235,.041,-.32,-.21)
    }.get(choice,(.36,.28,.078,0.,0.))
    if choice:
        head+=v(-.045,-.052,.055)*doubt
        R=rot(-yaw*doubt,.087*doubt-.038*resolve,tilt*doubt-.055*resolve)@R
    def part(p,r,col,gl=.48,em=0,tag=2):
        ell(head+R@v(*p),r,col,gl,em,R,tag)
    for side in [-1,1]:
        x=-.4+.19*side
        ell(v(x,.123,.095),[.194,.13,.25],BLACK)
        ell(v(x,.17,.14),[.179,.125,.215],COPPER)
        ell(v(x,.33,.01),[.118,.235,.13],BLACK)
        ell(v(x,.318,.128),[.074,.074,.03],WHITE)
    ell(body,[.371,.427,.308],COPPER,.76)
    ell(body+v(0,.349,0),[.265,.137,.261],BLACK)
    ell(body+v(0,.344,0),[.245,.064,.273],WHITE)
    # Brass collar around a removable power cell
    core=body+v(.027,.014,.298)
    ell(core,[.197,.195,.069],BLACK,.61)
    ell(core+v(0,0,.039),[.165,.165,.06],WHITE,.65)
    ell(core+v(0,0,.067),[.143,.143,.053],BLACK,.21)
    blink=(1-ease(t,4.85,5.24))*(.04+4*max(0,cos((t-.035)*9.1))**4)
    for i in [-1,0,1]:
        ell(core+v(i*.061,0,.119),[.022,.062,.012],GOLD if on else v(.055,.002,.001),.11,
            (blink*19 if i==-1 else 0)+on*3,tag=4)
    # Shell, inset black visor, circular side transducers, serial paint
    part((0,0,0),[.632,.505,.494],COPPER,.73)
    part((0,-.016,.167),[.586,.436,.396],BLACK,.65)
    part((0,-.017,.195),[.56,.405,.387],v(.013,.034,.052),.39)
    for side in (-1,1):
        part((side*.608,0,-.04),[.102,.224,.21],BLACK,.45)
        part((side*.666,0,-.04),[.078,.19,.168],WHITE,.44)
        part((side*.727,0,-.04),[.034,.109,.104],COPPER,.57)
        part((side*.754,0,-.04),[.018,.059,.054],BLACK)
        for j in range(3):
            part((side*(.389+j*.026),-.119,.449-j*.02),[.008,.028,.013],GOLD,.22,.75*(1-off+on))
        xx=side*.191+.04*ease(t,1.8,2.28)
        yy=.018-.074*ease(t,2,3)+.104*on
        xx+=-look*doubt+.033*resolve
        yy+=-.093*doubt+.036*resolve
        openness=(1-off+on)*(1-.43*doubt)
        if choice:
            openness*=min(1,abs(t-4.81)*11)
        for n in [2.28,4.31,9.25,14.53,15.84]:
            openness*=min(1,abs(t-n)*13)
        zz=.195+.387*(max(.1,1-(xx/.56)**2-((yy+.017)/.405)**2))**.5
        if openness>.025:
            part((xx,yy,zz+.006),[.052,.012+.092*openness,.032],blend(ICE,GOLD,on),0,3.7*openness,3)
            part((xx-.014,yy+.038*openness,zz+.033),[.017,.022,.012],WHITE,0,2.2*openness,3)
    aerial=head+R@v(-.26,.412,-.05)
    tip=head+R@v(-.374+.044*sin(t*4),.708,.02)
    rod(aerial,tip,.023,BLACK)
    ell(aerial,.074,BLACK)
    ell(tip,.075,GOLD if on else v(.92,.046,.009),.53,blink+on*2)
    hand=blend(core+v(.10,-.085,.169),v(.455,.79,.28),reach)+v(0,.135*sin(reach*pi),0)
    hand+=v(-.091,.077,-.034)*doubt
    hand=blend(hand,v(.121,.227,.32),ease(t,6.38,8.55))
    for side in [-1,1]:
        a=body+v(side*.321,.111,0)
        b=hand if side>0 else v(-.902,.44+.038*sin(t*2),.23)
        elbow=(a+b)/2+v(side*.167,-.108,.044)
        rod(a,elbow,.096,BLACK)
        rod(elbow,b,.111,COPPER)
        ell(a,.141,WHITE)
        ell(elbow,.103,BLACK)
        ell(b,[.142,.095,.116],BLACK,.53)
        for h in range(3):
            ell(b+v((h-1)*.077,.033,.068),[.042,.055,.091],WHITE)
    # Closed petals open progressively around a tilted stem.
    root=v(.753,.034,.00)
    flower=v(.734+.033*sin(4*t),.773+.375*bloom,.066)
    axis=rot(.08,-.62+.86*bloom+.08*sin(t*3),.93+.53*bloom)
    if insert:
        droop=ease(t,64/24,3.65)-ease(t,4.30,6.75)
        flower+=v(.051,-.132,0)*droop
        axis=rot(0,-.68*droop,.43*droop)@axis
    prev=root
    for i in range(1,7):
        g=i/6
        p=blend(root,flower,g)+v(-.137*sin(g*pi),0,0)
        rod(prev,p,.023,TEAL,5)
        prev=p
    for j in [-1,1]:
        ell(root+v(-.079+.125*j,.24+.08*j+.092*bloom,.054),[.186,.059,.096],TEAL,.34,.06*bloom,rot(.4,j*(.16+.46*bloom)),5)
    for j in range(16):
        a=j*pi/4+(j//8)*.37
        g=ease(t,6.86+.035*j,8.1+.04*j)
        r=axis@rot(a,0,.17+g*(1.31 if j<8 else .91))
        size=(.156+.087*g)*(1 if j<8 else .76)
        ell(flower+r@v(0,size*.77,0),[.043+g*.073,size,.047],blend(v(.21,.055,.019),v(.94,.075+.11*(j%3),.025),g),.37,g*(.31+.11*sin(t*5+j)),r,5)
    ell(flower+axis@v(0,.076,0),.109,GOLD,.45,bloom*4,tag=5)
    for i in range(11):
        a=i*2.4
        ell(root+v(.16*cos(a),.024,.14*sin(a)),[.098,.053,.073],BLACK,.85,0,rot(a))
    toss=ease(t,5.92,6.96)
    orb=blend(hand+v(0,.137,0),flower,toss)+v(0,.19*sin(pi*toss),0)
    release=ease(t,5.03,5.48) if choice else ease(t,4.05,4.8)
    give=release*(1-ease(t,6.93,7.24))
    back=ease(t,11.46,13.99)
    ret=blend(flower+v(0,.13,.116),core+v(0,0,.13),back)+v(0,.42*sin(pi*back),.18*sin(2*pi*back))
    returning=ease(t,11.25,11.78)*(1-ease(t,13.97,14.32))
    if give>.01:ell(orb,.094*give,GOLD,.03,14,tag=6)
    if returning>.01:ell(ret,.073*returning,GOLD,.03,16,tag=6)
    lamp=blend(blend(core+v(0,0,.22),orb,release if choice else ease(t,3.98,4.83)),ret,ease(t,11.17,11.52))
    power=.026*blink+.35*give+.28*bloom+.37*returning
    n=next(i for i in range(7) if t<CUTS[i+1])
    u=(t-CUTS[n])/(CUTS[n+1]-CUTS[n])
    cams=[
        (v(-.59+.30*u,.78+.33*u,1.22+1.67*u),core+v(0,.05+.25*u,0),1.55),
        (v(-1.45+1.21*u,.44+.39*u,3.58-.34*u),v(.02,.938,.065),1.15),
        (v(1.03-.47*u,1.31-.34*u,2.53-.23*u),blend(hand,v(.37,.84,.07),u)+v(0,.168,0),1.33),
        (v(1.47-.92*u,.52+1.07*u,1.31+.68*u),flower+v(0,.092,.05),1.34),
        (v(.84-.55*u,1.27+.19*u,1.90+.52*u),head+v(0,-.028,.10),1.29),
        (v(1.62-1.43*u,1.73-.73*u,3.71-.35*u),v(.055,.955,.14),1.19),
        (v(-.79+.96*u,1.11+.39*u,3.62-.95*u),head+v(.065,-.22+.22*u,.083),1.36)]
    if insert and 64/24 <= t < 4.25:
        # Eyeline match. Move along the flower's side of the stage without crossing the axis.
        q=ease(t,64/24,4.25)
        cams[n]=(v(1.12-.39*q,1.21-.36*q,1.52-.36*q),
                 flower+v(-.11+.08*q,.04-.05*q,.04),1.42)
    if choice and 4.25<=t<5.25:
        q=ease(t,4.25,5.25)
        # Both eyes and the hand share the frame. Stay on the flower side.
        cams[n]=(v(.74-.28*q+pan,1.30+.14*q,1.86-.19*q+dolly),
                 v(-.25+(.068*q*q if choice=='measured' else 0),1.09+.15*q,.28),1.36)
    return objects,cams[n],lamp,power,n

class Lens:
    def __init__(self,lib,w=720):
        self.w,self.h=w,w*16//9
        self.trace=ct.CDLL(str(Path(lib).resolve())).trace
        self.trace.argtypes=[ct.c_int]*4+[ct.c_void_p]*2+[ct.c_int,ct.c_void_p]
        self.trace.restype=None
        self.pool=ThreadPoolExecutor(min(8,os.cpu_count() or 2))
        y,x=np.mgrid[0:self.h,0:w].astype('f')
        self.shade=(1-.29*((x/w-.5)**2+(y/self.h-.5)**2)*3)[:,:,None]
        self.rng=np.random.default_rng(107)
        self.lights=self.rng.random((235,4))
        self.rain=self.rng.random((185,4))
        self.city=np.zeros((480,800,3),'f')
        for i in range(82):
            x=int(self.rng.uniform(0,800))
            height=int(self.rng.uniform(12,285))
            width=int(self.rng.uniform(12,48))
            cv2.rectangle(self.city,(x,400-height),(x+width,480),(.001,.005,.016),-1)
            for a in range(x+3,x+width-3,6):
                for z in range(405-height,400,9):
                    if self.rng.random()<.23:
                        c=(.58,.24,.056) if self.rng.random()<.25 else (.01,.11,.19)
                        cv2.rectangle(self.city,(a,z),(a+1,z+3),c,-1)
        self.city=cv2.GaussianBlur(self.city,(0,0),2.7)
    def frame(self,t,insert=False,choice=False):
        objects,(o,target,focal),l,power,n=stage(t,insert,choice)
        w,h=self.w,self.h
        f=unit(target-o)
        r=unit(np.cross(f,v(0,1,0)))
        up=np.cross(r,f)
        F=w*focal
        k=np.array([*o,*f,*r,*up,*l,F,power,t],dtype='f')
        def project(p):
            d=p-o
            z=max(.01,d@f)
            return w*.5+F*(d@r)/z,h*.5-F*(d@up)/z,z
        entries=[]
        for p,rad,R,color,g,e,idx in objects:
            x,y,z=project(p)
            m=max(rad)
            a=(F+max(abs(x-w/2),abs(y-h/2)))*m/max(.01,z-m)+2
            entries.append([*p,*((R.T/rad[:,None]).flatten()),*color,g,e,idx,x-a,y-a,x+a,y+a])
        obj=np.ascontiguousarray(entries,dtype='f')
        assert obj.shape[1]==22 and len(obj)<256
        buf=np.empty((h,w,5),dtype='f')
        def band(i):self.trace(w,h,i,min(i+64,h),k.ctypes.data,obj.ctypes.data,len(obj),buf.ctypes.data)
        list(self.pool.map(band,range(0,h,64)))
        image=buf[:,:,:3].copy()
        bg=buf[:,:,4]==0
        # Out-of-focus windows behind the stage, with parallax under camera motion.
        small=np.zeros((h//3,w//3,3),'f')
        for x,y,z,m in self.lights:
            px=int(((x+f[0]*.72-o[0]*.036*z)%1)*w/3)
            py=int(((y+f[1]*.78)%1)*h/3)
            color=(.89,.32,.08) if m<.26 else (.028,.35,.64)
            cv2.circle(small,(px,py),int((.002+.012*z*z)*w),tuple(c*(.04+.69*m*m) for c in color),-1)
        b=cv2.resize(cv2.GaussianBlur(small,(0,0),2.04),(w,h))
        dx=int(287+f[0]*133-o[0]*9)
        dy=int(43-f[1]*104)
        town=cv2.resize(self.city[dy:dy+350,dx:dx+198],(w,h))
        image[bg]=town[bg]+v(.003,.009,.021)
        # Atmospheric falloff softens the far edge of the wet surface.
        fog=np.minimum(.94,np.maximum(0,(buf[:,:,3]-3)*.105))[:,:,None]
        image=blend(image,town+v(.004,.014,.027).astype('f'),fog)
        b*=.62
        image+=b*bg[:,:,None]
        bloom=ease(t,6.9,8.5)
        fx=np.zeros_like(small)
        for x,y,z,m in self.rain:
            a=int(((x-t*.036*z+f[0]*.4)%1)*w/3)
            d=int(((y+t*(.28+.38*z)+f[1]*.4)%1)*h/3)
            cv2.line(fx,(a,d),(a+1,d-int(w*(.002+.013*z))),(.017*m,.052*m,.09*m),1)
            if bloom and m<.28:
                age=(t-6.9)*(.12+.25*z)
                u,yy,_=project(v(.73-.22*age+.83*age*sin(6.28*x+age),1.06+age*y,.25*cos(x*52)))
                cv2.circle(fx,(int(u/3),int(yy/3)),max(1,int(z*w*.003)),(.95*bloom*y,.38*bloom*y,.042*bloom*y),-1)
        overlay=cv2.resize(cv2.GaussianBlur(fx,(0,0),.68),(w,h))
        image+=overlay*np.where(buf[:,:,4:5]==2,.09,1.).astype('f')
        hot=cv2.resize(np.maximum(image-.72,0),(w//4,h//4),interpolation=cv2.INTER_AREA)
        image+=cv2.resize(.34*cv2.GaussianBlur(hot,(0,0),2.1)+.26*cv2.GaussianBlur(hot,(0,0),8),(w,h))
        image*=self.shade
        image=np.maximum(image,0)
        image=(image*(2.51*image+.03))/(image*(2.43*image+.59)+.14)
        return np.clip(255*np.sqrt(image)+self.rng.normal(0,1.12,(h,w,1)),0,255).astype('uint8'),buf[:,:,4]
