"""Original orbital illustrations. Coordinates are in a 720 x 1280 design plane."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .media import font_path

GOLD = "#ffd278"
ICE = "#b7e9fc"
WHITE = "#f5f5ef"
TAU = 2 * math.pi


def noise(n, octaves, rng):
    out = np.zeros((n, n))
    for size, gain in octaves:
        field = Image.fromarray(rng.normal(size=(size, size)).astype("f"))
        out += gain * np.array(field.resize((n, n), Image.Resampling.BICUBIC))
    return out


@lru_cache(maxsize=3)
def globe(kind):
    n = 580
    rng = np.random.default_rng(150)
    y, x = np.mgrid[-1:1:complex(n), -1:1:complex(n)]
    rr = x*x + y*y
    z = np.sqrt(np.maximum(0., 1 - rr))
    tex = noise(n, [(7, .56), (17, .32), (40, .18), (99, .1), (300, .08), (580, .06)], rng)
    if kind == "earth":
        ocean = np.array([7, 66, 142]) + z[..., None]*[6, 29, 39]
        land = np.where((tex > -.36)[..., None], ocean, np.array([51, 147, 129]))
        cloud = noise(n, [(12, .6), (31, .4), (70, .25), (170, .18)], rng)
        rgb = land + np.clip((cloud - .24)*170, 0, 178)[..., None]
        light = np.maximum(.06, x*.73-y*.28+z*.6)
        color = rgb*light[..., None] + (1-z[..., None])**3 * [60, 180, 255]
    else:
        height = np.zeros_like(tex)
        for _ in range(1200):
            cx, cy = rng.integers(0, n, 2)
            r = int(2+rng.pareto(1.8)*3) % 38 + 1
            a, b = max(cx-2*r, 0), max(cy-2*r, 0)
            block = height[b:cy+2*r, a:cx+2*r]
            yy, xx = np.indices(block.shape)
            rad = np.hypot(xx+a-cx, yy+b-cy) / r
            block += r * (.26*np.exp(-((rad-1)*5)**2) - .43*np.maximum(0, 1-rad**2))
        gy, gx = np.gradient(height + .45*tex)
        maria = np.clip((tex-.14)*2.5, 0, 1)
        albedo = 208-77*maria+tex*15+np.clip((gx-gy)*62, -88, 58)
        color = albedo[..., None] * ([1.25,.50,.23] if kind == "red" else [1.04,1.01,.94])
    return rr, x, z, y, color


@lru_cache(maxsize=12)
def sphere(kind, angle):
    rr, x, z, y, color = globe(kind)
    if kind != "earth":
        flux = x*math.sin(angle)+z*math.cos(angle)-y*.09
        light = .125 + .94*np.sqrt(np.clip(flux, 0, 1))
        color = color*light[..., None] + (1-z[..., None])**4*[14, 20, 31]
    rgba = np.dstack((np.clip(color, 0, 255), (rr < 1)*255)).astype("uint8")
    return Image.fromarray(rgba)


@lru_cache(maxsize=1)
def field():
    rng = np.random.default_rng(77)
    y, x = np.mgrid[0:1400, 0:810]
    haze = noise(700, [(4, .56), (11, .32), (22, .2), (84, .12), (400, .06)], rng)
    haze = np.asarray(Image.fromarray(haze.astype("f")).resize((810, 1400)))
    band = np.exp(-((y+.99*x-965+100*haze)/220)**2)
    base = [5, 10, 25] + (band*np.maximum(.08, .7+haze))[..., None]*[17, 42, 63]
    base += np.exp(-((x-680)**2+(y-300)**2)/200000)[..., None]*[22, 11, 16]
    im = Image.fromarray(np.clip(base, 0, 255).astype("uint8"))
    d = ImageDraw.Draw(im)
    for _ in range(1550):
        x, y = rng.integers(0, 810), rng.integers(0, 1400)
        c = int(rng.integers(50, 227))
        d.point((x, y), (c, c, c+20))
        if c > 221:
            d.line((x-3,y,x+3,y), (90, 105, 139))
            d.line((x,y-3,x,y+3), (104, 126, 155))
            d.ellipse((x-1,y-1,x+1,y+1), WHITE)
    return im


@lru_cache(maxsize=32)
def font(size):
    return ImageFont.truetype(font_path(), size)


def label(d, xy, text, size, fill=WHITE, anchor="mm", width=604):
    while size > 16 and d.textlength(text, font(size)) > width:
        size -= 1
    d.text(xy, text, fill, font(size), anchor=anchor, stroke_width=1, stroke_fill="#091122")


def halo(im, x, y, r, color):
    a = Image.new("L", (200, 200))
    ImageDraw.Draw(a).ellipse((43, 43, 157, 157), 170)
    a = a.filter(ImageFilter.GaussianBlur(16)).resize((4*r, 4*r))
    im.paste(color, (x-2*r, y-2*r, x+2*r, y+2*r), a)


def planet(im, kind, x, y, r, phase=.48, spin=0):
    glow = "#168dee" if kind == "earth" else "#c36428" if kind == "red" else "#5a7391"
    halo(im, x, y, r, glow)
    tile = sphere(kind, round(phase, 2)).resize((2*r, 2*r), Image.Resampling.BILINEAR)
    if spin:
        tile = tile.rotate(spin, Image.Resampling.BILINEAR)
    im.paste(tile, (x-r, y-r), tile)


def dot(d, x, y, t):
    r = 13+3*math.sin(7*t)
    d.ellipse((x-r, y-r, x+r, y+r), outline=GOLD, width=2)
    d.ellipse((x-7, y-7, x+7, y+7), fill=GOLD, outline="#71431d", width=2)


def diagram(scene, u, t):
    dx, dy = int(38+30*math.sin(t*.19)), int(50+40*math.cos(t*.16))
    im = field().crop((dx, dy, 720+dx, 1280+dy))
    d = ImageDraw.Draw(im)
    if scene in ("free", "half", "lock", "lap"):
        top = scene in ("free", "half")
        a = {"free": u*.54, "half": .54+.46*u, "lock": u*1.1, "lap": 1.1+2*u}[scene]*math.pi
        a += math.pi
        radius = 224
        x, y = int(350+radius*math.cos(a)), int(566+radius*math.sin(a))
        for deg in range(0, 360, 5):
            d.arc((126, 342, 574, 790), deg, deg+3, fill="#65879a", width=2)
        d.arc((126, 342, 574, 790), 180 if top else 18 if scene == "lap" else 180,
              math.degrees(a), fill=GOLD, width=3)
        d.line((350,566,x,y), "#789baa", 2)
        planet(im, "earth", 350, 566, 81, 0, -t*6)
        planet(im, "moon", x, y, 47, .45, 0 if top else -math.degrees(a-math.pi))
        m = 0 if top else a-math.pi
        dot(d, x+32*math.cos(m), y+32*math.sin(m), t)
        label(d, (350, 686), "地球", 23, ICE)
        label(d, (352, 876), "金点固定朝右" if top else "金点始终朝向地球", 28, GOLD)
    elif scene in ("hit", "shadow", "miss", "tilt"):
        yy = int(585 + 12*math.sin(t))
        for vy in range(yy-130, yy+140, 43):
            d.line((720,vy,494,vy), "#aa8351", 2)
            d.polygon([(494,vy),(506,vy-5),(506,vy+5)], GOLD)
        d.polygon([(0,yy-34),(446,yy-98),(446,yy+98),(0,yy+34)], "#020511")
        d.line((0,yy,685,yy), "#698ca2", 1)
        if scene in ("tilt", "miss"):
            d.line((46, yy-179, 636, yy+86), GOLD, 3)
            label(d, (320, 789), "倾角已放大", 23, ICE)
        planet(im, "earth", 448, yy, 98, 0, -5*t)
        if scene != "shadow":
            x = int(78+176*u)
            off = (x-446)*.45 if scene != "hit" else 134*(1-u)
            planet(im, "red" if scene == "hit" and u > .63 else "moon", x, int(yy+off), 32)
    else:
        phase = {"phase": 2.89-1.3*u, "phase2": 1.59-1.5*u, "light": 1.57,
                 "crescent": 2.32+.24*u}.get(scene, .46)
        r = int((194 if scene == "light" else 217) + 32*u)
        x, y = int(344+12*math.sin(.65*t)), int(581+11*math.cos(.52*t))
        if scene == "light":
            for a in range(-150, 151, 50):
                d.line((720,y+a,x+173,y+a), "#daac66", 2)
        for offset in (0, 90, 180, 270):
            d.arc((x-r-28,y-r-28,x+r+28,y+r+28), offset+t*4, offset+30+t*4, "#6a92a6", 2)
        planet(im, "red" if scene == "red" else "moon", x, y, r, phase)
        if scene == "portrait":
            dot(d, x+int(.31*r), y-int(.14*r), t)
        if scene == "crescent":
            d.arc((x-r,y-r,x+r,y+r), 90, 90+int(180*u), ICE, 2)
    return im
