"""Sound and decoded-performance checks for the decision cut."""
import wave
import numpy as np
from .media import ff


def score_mix(path):
    with wave.open(str(path),'rb') as w:
        sr=w.getframerate()
        audio=np.frombuffer(w.readframes(w.getnframes()),'<i2').reshape(-1,2)/32768.
    t=np.arange(len(audio))/sr
    # Give the character room to think. Pull the score back before the blink.
    audio*=np.interp(t,[0,1.6,2,4.08,4.36,4.92,5.45,16.5],
                      [.74,.74,1,1,.18,.18,1,1])[:,None]
    def cue(at,duration,pitch,sweep,level,left,right):
        start=round(at*sr)
        x=t[:round(duration*sr)]
        phase=2*np.pi*(pitch*x+.5*sweep*x*x)
        env=np.sin(np.pi*x/duration)**2
        pan=np.linspace(left,right,len(x))
        sound=level*env*(np.sin(phase)+.24*np.sin(phase*2.01))
        audio[start:start+len(x)]+=sound[:,None]*np.sqrt(np.stack([1-pan,pan],axis=1))
    for at in (4.32,4.55):
        cue(at,.18,110,-198,.126,.39,.4)
    cue(4.94,.57,186,221,.079,.40,.55)
    cue(5.89,1.07,329,300,.078,.26,.84)
    cue(11.46,2.54,660,-130,.064,.84,.22)
    audio*=min(.83/np.max(abs(audio)),.097/np.sqrt(np.mean(audio**2)))
    with wave.open(str(path),'wb') as out:
        out.setparams((2,2,sr,0,'NONE',''))
        out.writeframes((audio*32767).astype('<i2').tobytes())


def inspect(path):
    # Measure visible eye motion and the pause on the encoded file, without
    # access to object IDs, pose controls or the source sound stems.
    raw=ff('-i',path,'-vf','select=between(n\\,102\\,125),scale=180:320',
           '-fps_mode','passthrough','-pix_fmt','rgb24','-f','rawvideo','pipe:1')
    frames=np.frombuffer(raw,np.uint8).reshape(-1,320,180,3)
    eyes=[]
    for f in frames:
        r,g,b=f[30:200].transpose(2,0,1)
        y,x=np.where((r<190)&(g>214)&(b>216))
        eyes.append([len(x),round(float(y.mean()+30),1) if len(x) else None])
    wave_data=ff('-i',path,'-vn','-ar','48000','-ac','2','-f','f32le','pipe:1')
    stereo=np.frombuffer(wave_data,'<f4').reshape(-1,2)
    def rms(a,b):
        return round(float(np.sqrt(np.mean(stereo[round(a*48000):round(b*48000)]**2))),5)
    levels=[rms(a,b) for a,b in [(4.34,4.68),(4.74,4.91),(5.32,5.70)]]
    errors=[]
    if len(eyes)!=24 or min(eyes[7][0],eyes[22][0])<12 or eyes[7][1]-eyes[22][1]<10:
        errors.append('gaze_change')
    if len(eyes)!=24 or eyes[13][0]>.5*eyes[22][0]:
        errors.append('blink')
    if not levels[1]<min(levels[0],levels[2])*.75:
        errors.append('pause')
    if np.max(abs(stereo))>.99 or not np.isfinite(stereo).all():
        errors.append('stereo_peak')
    framing=assess([frames[i] for i in [0,7,10,22]]) if len(frames)==24 else dict(valid=False)
    if not framing['valid']:
        errors.append('eye_framing')
    return dict(eyes=eyes,levels=levels,framing=framing,errors=errors)


def eye_pair(frame):
    """Locate two bright lenses. Include the near-white cores, exclude reflections."""
    import cv2
    r,g,b=frame.astype('i2').transpose(2,0,1)
    mask=((g>203)&(b>215)&(b-r>26)).astype('uint8')
    n,labels,stats,centers=cv2.connectedComponentsWithStats(mask)
    regions=[]
    for i in range(1,n):
        x,y,w,h,area=map(int,stats[i])
        if area>=16 and 42<centers[i,1]<215 and h>=6:
            regions.append((area,float(centers[i,0]),float(centers[i,1]),min(x,180-x-w)))
    if len(regions)<2:
        return None
    a,b=sorted(regions,reverse=True)[:2]
    if abs(a[1]-b[1])<25:
        return None
    return dict(height=round((a[2]+b[2])/2,2),margin=min(a[3],b[3]),
                balance=round(b[0]/a[0],3),area=b[0])


def assess(images):
    import cv2
    pairs=[eye_pair(cv2.resize(f,(180,320),interpolation=cv2.INTER_AREA)) for f in images]
    if None in pairs:
        return dict(valid=False,reason='lost_eye',pairs=pairs)
    drop=min(pairs[1]['height'],pairs[2]['height'])-max(pairs[0]['height'],pairs[-1]['height'])
    space=min(p['margin'] for p in pairs)
    balance=min(p['balance'] for p in pairs)
    valid=drop>=12 and space>=6 and balance>=.32
    score=round(40*balance+min(space,28)+min(drop,32),2)
    return dict(valid=valid,score=score,travel=round(drop,2),pairs=pairs)


def audition(lib,folder):
    from PIL import Image
    from .firefly import Lens
    from .storage import save
    marks=[102,109,112,124]
    takes={}
    sheet=Image.new('RGB',(720,960))
    for i,name in enumerate(('guarded','measured','close')):
        lens=Lens(lib,270)
        try:
            frames=[lens.frame(m/24,True,name)[0] for m in marks]
        finally:
            lens.pool.shutdown()
        takes[name]=assess(frames)
        for j,f in enumerate(frames):
            sheet.paste(Image.fromarray(f).resize((180,320)),(180*j,320*i))
    sheet.save(folder/'takes.jpg',quality=95)
    best=max((k for k in takes if takes[k]['valid']),key=lambda k:takes[k]['score'],default=None)
    save(folder/'takes.json',dict(frames=marks,takes=takes,selected=best))
    if best is None:
        raise RuntimeError('所有表演候选都丢失视线或构图不合格')
    return best
