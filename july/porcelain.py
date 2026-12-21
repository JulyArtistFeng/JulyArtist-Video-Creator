"""Local 3D print test. The package geometry is deliberately explicit."""
import ctypes as ct
import math
import os
import subprocess
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from .media import command, RATE

# azimuth, distance, elevation, roll, focal length, target x/y, key x, exposure
MOVES = [
    (1.75, [.98,4,.38,-.38,5,.36,2.8,-3,.48], [.51,4.4,.25,-.22,5,.23,2.71,-.85,1.3]),
    (2, [-.68,4.6,.14,.25,3.8,-.21,1.02,-2,.62], [-.24,4.8,.08,.15,3.7,-.14,1.73,-.62,1.16]),
    (1.5, [.21,6,.78,.17,3.9,0,2.52,-.3,1.14], [1.36,7,.96,.05,3.8,0,2.5,-1,1]),
    (2, [.77,6,.09,-.16,2.18,.32,.68,-1.5,.94], [.15,7,.21,-.05,2.35,.1,1.22,-.76,1.1]),
    (3.75, [-.18,10,.18,0,1.92,0,1.35,-1.4,.82], [.025,9,.12,0,1.98,0,1.36,-.51,1.14]),
]


def camera(t):
    left = t
    for length, a, b in MOVES:
        if left < length:
            u = left / length
            u = .36*u+.64*u*u*(3-2*u)
            return np.array([t, *(np.array(a)*(1-u)+np.array(b)*u)], 'f')
        left -= length
    raise ValueError('out of shot')


def render(lib, pool, label, t, height):
    w = height*16//9
    out = np.empty((height,w,3),'f')
    cam = camera(t)
    def rows(y):
        lib.cup(w,height,y,min(height,y+24),ct.c_void_p(cam.ctypes.data),
                ct.c_void_p(label.ctypes.data),ct.c_void_p(out.ctypes.data))
    list(pool.map(rows, range(0,height,24)))
    im = np.sqrt(out/(out+.68))*265
    bloom = Image.fromarray((np.maximum(im-166,0)*2).astype('uint8'))
    glow = bloom.resize((w//6,height//6)).filter(ImageFilter.GaussianBlur(height/160)).resize((w,height))
    im += np.asarray(glow)*.24
    return foliage(Image.fromarray(im.clip(0,255).astype('uint8')),t)


def frames(label, times, height):
    if height not in (270,540,720,1080):
        raise ValueError("height")
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(8) as pool:
        path = Path(tmp)/'cup.so'
        subprocess.run([os.getenv('CC','cc'),'-O3','-ffast-math','-shared','-fPIC',
                        Path(__file__).with_suffix('.c'),'-lm','-o',path], check=True)
        lib = ct.CDLL(str(path))
        lib.cup.restype = None
        with Image.open(label) as source:
            im = ImageOps.exif_transpose(source).convert('RGB').resize((1024,1024))
        pixels = np.ascontiguousarray(im)
        for t in times:
            yield render(lib,pool,pixels,t,height)


def foliage(frame, t):
    # Out-of-focus bamboo in the foreground. Angular movement follows the dolly.
    layer = Image.new('RGBA',(640,360))
    pen = ImageDraw.Draw(layer)
    for side, y, length, offset in [(1,5,240,0),(-1,336,191,1),(-1,-55,180,3)]:
        x = 320+side*(338+44*math.sin(t*.9+offset)+camera(t)[1]*107)
        for j in range(6):
            angle = .37*j-.45+.09*math.sin(1.7*t+j)
            points = []
            for k in list(range(21))+list(reversed(range(21))):
                u = k/20
                a = u*length*(.78+.19*math.cos(j*7))
                b = 32*u*u + (1 if len(points)<21 else -1)*math.sin(u*math.pi)*12
                points.append((x-side*(a*math.cos(angle)-b*math.sin(angle)),
                               y+side*(a*math.sin(angle)+b*math.cos(angle))))
            pen.polygon(points,(3,18+3*j,16+2*j,198))
    layer = layer.filter(ImageFilter.GaussianBlur(8)).resize(frame.size)
    frame.paste(layer,(0,0),layer)
    return frame


def score(path, voice=None):
    rng = np.random.default_rng(954)
    audio = np.zeros((11*RATE,2))
    def put(start, data, pan=0):
        i = round(start*RATE)
        clip = data[:len(audio)-i]
        audio[i:i+len(clip)] += clip[:,None]*np.sqrt([1-pan,1+pan])
    time = np.arange(len(audio))/RATE
    for channel in (-.75,.75):
        wind = np.interp(time,np.arange(33001)/3000,rng.standard_normal(33001))
        put(0,wind*.009*(1+.8*np.cos(time*2.4+channel)),channel)
        for f in [73.416,110,146.83,220,329.63]:
            put(0,.029*np.sin(2*np.pi*(f+channel*.22)*time+.38*np.sin(time))*
                (.5-.44*np.cos(time*1.71)),channel)
    for i,(start,f) in enumerate([(0,587.33),(1.75,440),(3.75,880),(4.2,1174.66),
                                   (5.25,293.66),(7.25,146.83),(7.37,440),(8,659.25),(8.5,880)]):
        for h in [1,2,3.013,5.12]:
            put(start,.117/h*np.sin(2*np.pi*f*h*time)*(1-np.exp(-time*188))*
                np.exp(-time*h*.95),.45*math.cos(i*h))
    for start in [.03,1.76,5.26,7.26]:
        put(start,.18*np.sin(2*np.pi*(48*time-6*np.exp(-time*16)))*np.exp(-4*time))
        for j in range(36):
            t = time[:9200]
            put(start+rng.exponential(.21),.027*np.sin((rng.uniform(300,1700)+1200*t)*
                2*np.pi*t)*np.exp(-32*t)*np.minimum(1,480*t),rng.uniform(-1,1))
    if voice:
        from .media import samples
        take = samples(voice,seconds=3.6)
        if len(take)>3.35*RATE or not len(take) or np.max(abs(take))<.005:
            raise ValueError('尾句为空或超过 3.35 秒')
        audio *= (1-.63*np.clip((time-7.1)*3,0,1))[:,None]
        put(7.4,take*.49/np.max(abs(take)))
    audio *= np.clip(np.minimum(time*80,(11-time)*1.38),0,1)[:,None]
    with wave.open(str(path),'wb') as stream:
        stream.setparams((2,2,RATE,0,'NONE',''))
        stream.writeframes((np.tanh(audio*1.17)*29000).astype('<i2').tobytes())


def film(label, output, height=720, voice=None):
    with tempfile.TemporaryDirectory() as tmp:
        music = Path(tmp)/'score.wav'
        score(music,voice)
        w = height*16//9
        args = command('-f','rawvideo','-pixel_format','rgb24','-s',f'{w}x{height}',
                       '-framerate',24,'-i','pipe:0','-i',music,'-pix_fmt','yuv420p',
                       '-c:v','libx264','-crf',15,'-c:a','aac','-b:a','224k',
                       '-movflags','+faststart',output)
        with subprocess.Popen(args,stdin=subprocess.PIPE) as proc:
            for frame in frames(label,np.arange(264)/24,height):
                proc.stdin.write(frame.tobytes())
            proc.stdin.close()
            if proc.wait():
                raise RuntimeError('编码失败')


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('label',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--voice',type=Path)
    parser.add_argument('--height',type=int,default=720)
    film(**vars(parser.parse_args()))
