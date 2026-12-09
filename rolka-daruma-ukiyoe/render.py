import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from words import WORDS, S

W, H, FPS = 1080, 1920, 30
TOTAL = 54.6
HERE = os.path.dirname(os.path.abspath(__file__))
SER = os.path.join(HERE, "fonts/corm700.ttf")
SERI = os.path.join(HERE, "fonts/corm700i.ttf")
CJK = "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc"
INTER = "/usr/share/fonts/opentype/inter/"
_fc = {}
def F(path, s):
    k = (path, s)
    if k not in _fc: _fc[k] = ImageFont.truetype(path, s)
    return _fc[k]
def FS(s): return F(SER, s)
def FI(s): return F(SERI, s)
def FJ(s): return F(CJK, s)

# paleta drzeworytu
WASHI = (240, 228, 204); WASHI2 = (229, 214, 186)
INK = (30, 30, 40); AI = (34, 62, 104); AI2 = (78, 116, 158); AI3 = (160, 186, 206)
SHU = (196, 58, 40); SHU2 = (222, 104, 72); GOLD = (214, 166, 72); SKIN = (244, 226, 200)
PINE = (64, 104, 78); SAKURA = (236, 186, 186); WHITE = (252, 247, 236)

def ease(t): t = max(0., min(1., t)); return 1 - (1 - t) ** 3
def inout(t): t = max(0., min(1., t)); return t * t * (3 - 2 * t)
def back(t, c=1.7):
    t = max(0., min(1., t)); return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
def lerp(a, b, t): return a + (b - a) * t
def tw(f, s): b = f.getbbox(s); return b[2] - b[0]
def layer(): return Image.new("RGBA", (W, H), (0, 0, 0, 0))
def C(c, a=1.0): return c[:3] + (int(255 * max(0, min(1, a))),)
def text(dr, xy, s, f, fill, a=1.0, anchor="la", spacing=8):
    if a > 0: dr.multiline_text(xy, s, font=f, fill=C(fill, a), anchor=anchor, spacing=spacing)

# ---------- tło: papier washi + bokashi ----------
rng = np.random.default_rng(3)
def make_bg():
    arr = np.zeros((H, W, 3), np.float32) + np.array(WASHI, np.float32)
    # włókna papieru
    n = rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32)
    n = np.array(Image.fromarray(((n * 20) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) - 128
    arr += n[..., None] * 0.35
    img = Image.fromarray(arr.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    for _ in range(260):
        x, y = rng.uniform(0, W), rng.uniform(0, H); L_ = rng.uniform(20, 90); a = rng.uniform(0, math.pi)
        d.line((x, y, x + L_ * math.cos(a), y + L_ * math.sin(a)), fill=(222, 206, 176), width=1)
    # bokashi u góry (pruski błękit przechodzący w papier)
    grad = np.zeros((H, W, 4), np.uint8)
    for y in range(0, 470):
        a = (1 - y / 470) ** 1.6
        grad[y, :, :3] = AI; grad[y, :, 3] = int(235 * a)
    # delikatny dół
    for y in range(1640, H):
        a = ((y - 1640) / (H - 1640)) ** 2
        grad[y, :, :3] = AI3; grad[y, :, 3] = int(110 * a)
    img = img.convert("RGBA"); img.alpha_composite(Image.fromarray(grad, "RGBA"))
    # rama drzeworytu
    d = ImageDraw.Draw(img)
    d.rectangle((22, 22, W - 22, H - 22), outline=C(INK, 0.85), width=4)
    d.rectangle((34, 34, W - 34, H - 34), outline=C(INK, 0.35), width=2)
    return img
BG = make_bg()

# ziarno druku: plamki papieru prześwitujące przez farbę
def make_grain():
    a = rng.random((H, W))
    al = np.where(a > 0.93, rng.integers(30, 90, (H, W)), 0).astype(np.uint8)
    im = np.zeros((H, W, 4), np.uint8); im[..., :3] = WASHI; im[..., 3] = al
    # słoje drewna: delikatne poziome smugi
    for y in range(0, H, 7):
        if rng.random() < 0.35: im[y, :, 3] = np.maximum(im[y, :, 3], 18)
    return Image.fromarray(im, "RGBA")
GRAIN = make_grain()

_c = {}
def cached(k, fn):
    if k not in _c: _c[k] = fn()
    return _c[k]

def place(L, im, cx, cy, s=1.0, a=1.0):
    if a <= 0 or s <= 0.02: return
    if s != 1: im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BICUBIC)
    if a < 1: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    L.alpha_composite(im, (int(cx - im.width / 2), int(cy - im.height / 2)))

def pop(lt, t0, dur=0.45): return back((lt - t0) / dur), ease((lt - t0) / 0.2)

# ---------- elementy drzeworytu ----------
OFF = (5, 4)  # przesunięcie pasowania kolor/kontur
def fillp(dr, kind, xy, col, a=1.0, **kw):
    """kolor przesunięty względem konturu (efekt druku z kilku klocków)"""
    if kind == "ellipse":
        x0, y0, x1, y1 = xy; dr.ellipse((x0 + OFF[0], y0 + OFF[1], x1 + OFF[0], y1 + OFF[1]), fill=C(col, a))
    elif kind == "poly":
        dr.polygon([(x + OFF[0], y + OFF[1]) for x, y in xy], fill=C(col, a))
    elif kind == "rect":
        x0, y0, x1, y1 = xy; dr.rectangle((x0 + OFF[0], y0 + OFF[1], x1 + OFF[0], y1 + OFF[1]), fill=C(col, a))
    elif kind == "chord":
        x0, y0, x1, y1 = xy; dr.chord((x0 + OFF[0], y0 + OFF[1], x1 + OFF[0], y1 + OFF[1]), kw["s"], kw["e"], fill=C(col, a))

def cartouche(lines, w=None, bgc=WASHI, fg=INK, size=52, vertical=False, rot=0, font=None):
    """prostokątna tabliczka tytułowa jak na drzeworytach"""
    f = font or FS(size)
    def mk():
        if vertical:
            chars = list(lines); ch = size + 10
            ww = size + 60; hh = ch * len(chars) + 50
        else:
            ls = lines.split("\n"); ww = w or max(tw(f, l) for l in ls) + 80; hh = len(ls) * (size + 14) + 46
        pad = 20
        im = Image.new("RGBA", (ww + 2 * pad, hh + 2 * pad), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        dr.rectangle((pad + 6, pad + 6, pad + ww + 6, pad + hh + 6), fill=C(INK, 0.25))
        dr.rectangle((pad, pad, pad + ww, pad + hh), fill=C(bgc), outline=C(INK), width=4)
        dr.rectangle((pad + 9, pad + 9, pad + ww - 9, pad + hh - 9), outline=C(INK, 0.7), width=2)
        if vertical:
            for i, c in enumerate(chars): text(dr, (pad + ww / 2, pad + 25 + ch * i + ch / 2), c, f, fg, anchor="mm")
        else:
            for i, l in enumerate(ls): text(dr, (pad + ww / 2, pad + 23 + (size + 14) * i + (size + 14) / 2), l, f, fg, anchor="mm")
        return im.rotate(rot, resample=Image.BICUBIC, expand=True) if rot else im
    return cached(("cart", lines, w, bgc, fg, size, vertical, rot), mk)

def hanko(chars, size=150, rot=4):
    """czerwona pieczęć z białymi znakami, nierówne brzegi"""
    def mk():
        im = Image.new("RGBA", (size + 40, size + 40), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        dr.rounded_rectangle((20, 20, 20 + size, 20 + size), 10, fill=C(SHU))
        f = FJ(int(size * 0.36))
        cs = list(chars); q = size / 2
        pos = [(20 + q * 1.5, 20 + q * 0.5), (20 + q * 1.5, 20 + q * 1.5), (20 + q * 0.5, 20 + q * 0.5), (20 + q * 0.5, 20 + q * 1.5)]
        for c, (x, y) in zip(cs, pos): text(dr, (x, y), c, f, WASHI, anchor="mm")
        dr.rectangle((26, 26, 14 + size, 14 + size), outline=C(WASHI), width=3)
        a = np.array(im); m = rng.random(a.shape[:2]) < 0.06
        a[..., 3] = np.where(m & (a[..., 3] > 0), (a[..., 3] * 0.35).astype(np.uint8), a[..., 3])
        return Image.fromarray(a).rotate(rot, resample=Image.BICUBIC, expand=True)
    return cached(("hanko", chars, size, rot), mk)

def sun(dr, cx, cy, r, a=1.0):
    dr.ellipse((cx - r, cy - r, cx + r, cy + r), fill=C(SHU2, a))

def mountain(dr, cx, gy, w, h, a=1.0):
    """wulkaniczna góra ze śniegiem (ogólny motyw krajobrazu)"""
    pts = [(cx - w, gy), (cx - w * 0.16, gy - h), (cx + w * 0.16, gy - h), (cx + w, gy)]
    fillp(dr, "poly", pts, AI2, a)
    snow = [(cx - w * 0.16, gy - h), (cx + w * 0.16, gy - h), (cx + w * 0.42, gy - h * 0.55), (cx + w * 0.28, gy - h * 0.62),
            (cx + w * 0.12, gy - h * 0.5), (cx - w * 0.02, gy - h * 0.64), (cx - w * 0.2, gy - h * 0.5), (cx - w * 0.42, gy - h * 0.56)]
    fillp(dr, "poly", snow, WHITE, a)
    dr.line(pts, fill=C(INK, a), width=4)

def waves(dr, y0, phase, a=1.0, amp=46, col=AI, foam=True, height=260):
    """stylizowane fale z pazurami piany (własny rysunek)"""
    pts = [(0, H if height is None else y0 + height)]
    xs = list(range(-40, W + 60, 12))
    def yy(x): return y0 + amp * math.sin(x / 95 + phase) + amp * 0.45 * math.sin(x / 41 - phase * 1.6)
    for x in xs: pts.append((x, yy(x)))
    pts.append((W + 60, y0 + height)); pts.append((-40, y0 + height))
    fillp(dr, "poly", pts, col, a)
    dr.line([(x, yy(x)) for x in xs], fill=C(INK, a), width=4)
    # linie nurtu
    for k in range(1, 4):
        dr.line([(x, yy(x) + 34 * k + 6 * math.sin(x / 60 + k)) for x in xs], fill=C(AI3, a * 0.8), width=3)
    if foam:
        for x in range(-40, W + 60, 95):
            px = x + (phase * 30) % 95
            cy = yy(px)
            if math.cos(px / 95 + phase) > -0.2:
                for j in range(4):
                    r = 13 - j * 2; ox = px + 18 * j; oy = yy(ox) - 8 - 4 * j
                    dr.ellipse((ox - r, oy - r, ox + r, oy + r), fill=C(WHITE, a), outline=C(INK, a * 0.8), width=2)

def clouds(dr, x, y, w, a=1.0):
    """pas chmur jak na drzeworytach (zaokrąglone wstęgi)"""
    for k in range(3):
        xx = x + k * w * 0.18; ww = w * (1 - k * 0.25); yy = y + k * 26
        dr.rounded_rectangle((xx, yy, xx + ww, yy + 30), 15, fill=C(GOLD, a * 0.85), outline=C(INK, a * 0.6), width=2)

# ---------- daruma ----------
def daruma_img(R, eyes=(0, 0), look=0.0, blink=False):
    """R = promień dolnej kuli. eyes: (prawe na ekranie=lewe oko figurki, lewe na ekranie) 0..1 postęp malowania"""
    key = ("dar", R, round(eyes[0], 2), round(eyes[1], 2), round(look, 2))
    def mk():
        pad = int(R * 0.4)
        w = int(2 * R + 2 * pad); h = int(2.25 * R + 2 * pad)
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        cx = w / 2; by = h - pad  # punkt styku z ziemią
        cyb = by - R             # środek dolnej kuli = oś obrotu
        hr = R * 0.86; cyh = cyb - R * 0.55
        lw = max(3, int(R * 0.035))
        # korpus
        fillp(dr, "ellipse", (cx - R, cyb - R, cx + R, cyb + R), SHU)
        fillp(dr, "ellipse", (cx - hr, cyh - hr, cx + hr, cyh + hr), SHU)
        dr.ellipse((cx - R, cyb - R, cx + R, cyb + R), outline=C(INK), width=lw)
        dr.arc((cx - hr, cyh - hr, cx + hr, cyh + hr), 150, 30, fill=C(INK), width=lw)
        # zakrycie konturu wewnątrz (miękkie połączenie głowy z korpusem)
        dr.chord((cx - R + lw * 2, cyb - R + lw * 2, cx + R - lw * 2, cyb + R - lw * 2), 200, 340, fill=C(SHU))
        # złote wzory na brzuchu
        gy = cyb + R * 0.35
        for k in (-1, 1):
            dr.arc((cx + k * R * 0.45 - R * 0.28, gy - R * 0.28, cx + k * R * 0.45 + R * 0.28, gy + R * 0.28), 200 if k < 0 else -20, 340 if k < 0 else 160, fill=C(GOLD), width=lw * 2)
        dr.line((cx - R * 0.15, gy - R * 0.1, cx + R * 0.15, gy - R * 0.1), fill=C(GOLD), width=lw * 2)
        text(dr, (cx, gy + R * 0.02), "福", FJ(int(R * 0.42)), GOLD, anchor="mm")
        # twarz
        fw, fh = R * 0.62, R * 0.5; fy = cyh + R * 0.02
        fillp(dr, "ellipse", (cx - fw, fy - fh, cx + fw, fy + fh), SKIN)
        dr.ellipse((cx - fw, fy - fh, cx + fw, fy + fh), outline=C(INK), width=lw)
        # brwi jak żuraw, broda jak żółw (pędzel)
        for k in (-1, 1):
            pts = [(cx + k * fw * 0.12, fy - fh * 0.5), (cx + k * fw * 0.5, fy - fh * 0.82), (cx + k * fw * 0.95, fy - fh * 0.45)]
            dr.line(pts, fill=C(INK), width=lw * 3, joint="curve")
        for k in range(-3, 4):
            x0 = cx + k * fw * 0.16
            dr.line((x0, fy + fh * 0.42, x0 + k * fw * 0.05, fy + fh * 0.92), fill=C(INK), width=lw * 2)
        dr.arc((cx - fw * 0.32, fy + fh * 0.1, cx + fw * 0.32, fy + fh * 0.5), 20, 160, fill=C(INK), width=lw * 2)
        # oczy: białe kręgi, źrenice malowane pędzlem
        er = fw * 0.28
        for k, p in ((1, eyes[0]), (-1, eyes[1])):
            ex = cx + k * fw * 0.45; ey = fy - fh * 0.08
            dr.ellipse((ex - er, ey - er, ex + er, ey + er), fill=C(WHITE), outline=C(INK), width=lw)
            if p > 0:
                pr = er * 0.62 * min(1, p * 1.3)
                px = ex + look * er * 0.3
                dr.ellipse((px - pr, ey - pr, px + pr, ey + pr), fill=C(INK))
                if p >= 1: dr.ellipse((px - pr * 0.3 - pr * 0.25, ey - pr * 0.55, px - pr * 0.3 + pr * 0.15, ey - pr * 0.15), fill=C(WHITE))
        return im, (cx, cyb)
    return cached(key, mk)

def daruma(L, x, gy, R, tilt=0.0, eyes=(0, 0), look=0.0, a=1.0, s=1.0):
    """rysuje darumę stojącą na ziemi gy; tilt w stopniach; obrót wokół środka dolnej kuli (toczy się po ziemi)"""
    if a <= 0 or s <= 0.02: return
    im, (px, py) = daruma_img(R, eyes, look)
    if tilt:
        im = im.rotate(tilt, resample=Image.BICUBIC, center=(px, py))
    roll = -math.radians(tilt) * R  # przetaczanie się po podłożu
    sc = s
    if sc != 1:
        im = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BICUBIC); px *= sc; py *= sc
    if a < 1: im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    # cień
    dr = ImageDraw.Draw(L)
    dr.ellipse((x + roll - R * 0.8 * sc, gy - 10 * sc, x + roll + R * 0.8 * sc, gy + 12 * sc), fill=C(INK, 0.18 * a))
    L.alpha_composite(im, (int(x + roll - px), int(gy - R * sc - py)))

def wobble(lt, t0, amp=38, freq=2.4, damp=1.6):
    """popchnięta daruma: wychyla się i wraca do pionu"""
    if lt < t0: return 0.0
    u = lt - t0
    return amp * math.sin(u * freq * math.pi) * math.exp(-u * damp)

def brush(dr, x, y, prog, a=1.0, ang=-40, size=1.0):
    """pędzel do kaligrafii"""
    r = math.radians(ang); L_ = 210 * size
    x1, y1 = x + L_ * math.cos(r), y + L_ * math.sin(r)
    dr.line((x, y, x1, y1), fill=C((150, 104, 60), a), width=int(16 * size))
    dr.line((x + 40 * size * math.cos(r), y + 40 * size * math.sin(r), x + 70 * size * math.cos(r), y + 70 * size * math.sin(r)), fill=C(SHU, a), width=int(18 * size))
    dr.polygon([(x - 10 * size, y + 4 * size), (x + 30 * size * math.cos(r) - 9 * size, y + 30 * size * math.sin(r)), (x + 30 * size * math.cos(r) + 9 * size, y + 30 * size * math.sin(r) + 6 * size)], fill=C(INK, a))

def big(dr, s, x, y, size, lt, t0, col=INK, anchor="mm", ital=False):
    f = FI(size) if ital else FS(size)
    a = ease((lt - t0) / 0.3)
    yo = 18 * (1 - ease((lt - t0) / 0.35))
    text(dr, (x, y + yo), s, f, col, a, anchor=anchor)

def stroke_under(dr, x0, x1, y, prog, col=SHU, a=1.0, wdt=16):
    if prog <= 0: return
    xe = x0 + (x1 - x0) * prog
    dr.polygon([(x0, y), (xe, y - 4), (xe + 6, y + wdt - 6), (x0 + 4, y + wdt)], fill=C(col, a * 0.92))

def lab(L, s, x, y, lt, t0, bgc=WASHI, fg=INK, rot=0, size=48, until=None):
    if until is not None and lt > until + 0.3: return
    s1, a1 = pop(lt, t0)
    if until is not None and lt > until: a1 *= 1 - (lt - until) / 0.3
    place(L, cartouche(s, bgc=bgc, fg=fg, size=size, rot=rot), x, y, s1, a1)

# ---------- sceny ----------
COVER_END = S(0.35)
GROUND = 1180

def R_(x, T): return S(x) - T

SEG = [(0, COVER_END, "cover"), (COVER_END, S(9.4), "intro"), (S(9.4), S(16.4), "proverb"), (S(16.4), S(28.3), "eyes"),
       (S(28.3), S(38.9), "core"), (S(38.9), S(46.3), "lesson"), (S(46.3), S(55.7), "exercise"), (S(55.7), TOTAL, "final")]
CHAP = [("HISTORIA", COVER_END, S(28.3)), ("SEDNO", S(28.3), S(38.9)), ("LEKCJA", S(38.9), TOTAL)]

def draw_cover(L):
    dr = ImageDraw.Draw(L)
    sun(dr, 540, 820, 270)
    mountain(dr, 540, 1150, 520, 330)
    clouds(dr, 70, 700, 360); clouds(dr, 660, 760, 340)
    waves(dr, 1150, 0.6, height=330)
    daruma(L, 540, 1250, 230, tilt=-6, eyes=(1, 0))
    dr = ImageDraw.Draw(L)
    text(dr, (540, 360), "Upadnij 7 razy.", FS(132), INK, anchor="mm")
    text(dr, (540, 500), "Wstań 8.", FS(150), SHU, anchor="mm")
    stroke_under(dr, 330, 750, 572, 1.0, AI, 1, 14)
    place(L, hanko("七転八起", 150, 5), 905, 1340)
    place(L, cartouche("japońska mądrość daruma", size=44), 360, 1440)

def s_cover(L, lt): draw_cover(L)

def s_intro(L, lt):
    T = COVER_END; dr = ImageDraw.Draw(L)
    sun(dr, 820, 520, 150, ease(lt / 0.4))
    mountain(dr, 800, GROUND, 300, 470, ease(lt / 0.4))
    dr.line((60, GROUND + 4, 1020, GROUND + 4), fill=C(INK), width=5)
    s1, a1 = pop(lt, 0.05, 0.6)
    tilt = wobble(lt, R_(6.3, T), 42, 1.9, 1.1)
    daruma(L, 470, GROUND, 230, tilt=tilt, a=a1, s=s1)
    lab(L, "bez rąk, bez nóg", 300, 420, lt, R_(2.0, T), WASHI, INK, -3, 46)
    if lt > R_(4.4, T):
        p = ease((lt - R_(4.4, T)) / 0.4); dr = ImageDraw.Draw(L)
        lab(L, "ciężki spód", 840, 1060, lt, R_(4.5, T), GOLD, INK, 3, 46)
        dr.line((720, 1080, lerp(720, 620, p), lerp(1080, 1110, p)), fill=C(INK, p), width=5)
    if R_(5.6, T) < lt < R_(7.0, T):
        # wachlarz popycha
        p = ease((lt - R_(5.6, T)) / 0.5)
        x = lerp(-60, 105, p); y = 860
        dr = ImageDraw.Draw(L)
        dr.pieslice((x - 120, y - 120, x + 120, y + 120), -40, 40, fill=C(AI2), outline=C(INK), width=4)
        for k in range(-3, 4):
            a_ = math.radians(k * 11); dr.line((x, y, x + 115 * math.cos(a_), y + 115 * math.sin(a_)), fill=C(INK, 0.6), width=2)
    lab(L, "…i wstaje", 540, 1300, lt, R_(8.3, T), SHU, WASHI, -2, 54)

def s_proverb(L, lt):
    T = S(9.4); dr = ImageDraw.Draw(L)
    waves(dr, 1170, lt * 1.3, height=180)
    place(L, cartouche("七転び八起き", size=66, vertical=True, font=FJ(66)), 150, 600, *pop(lt, R_(10.0, T)))
    big(dr, "nanakorobi", 620, 430, 104, lt, R_(11.3, T), INK, ital=True)
    big(dr, "yaoki", 620, 545, 104, lt, R_(12.15, T), SHU, ital=True)
    # 7 upadków i 8 powstań: rząd małych darum
    for k in range(8):
        t0 = R_(13.3, T) + k * 0.16
        if lt < t0: continue
        x = 340 + k * 92; y = 830
        if k < 7:
            fall = ease((lt - t0) / 0.3)
            up = ease((lt - R_(14.9, T) - k * 0.07) / 0.35)
            tl = 70 * fall * (1 - up) * (1 if k % 2 else -1)
        else:
            tl = wobble(lt, t0, 20, 2.5, 1.6)
        daruma(L, x, y, 36, tilt=tl, eyes=(1, 1) if k == 7 and lt > R_(15.5, T) else (0, 0), a=ease((lt - t0) / 0.2))
    dr = ImageDraw.Draw(L)
    if lt > R_(13.3, T): text(dr, (300, 930), "7 × upadnij", FS(56), AI, ease((lt - R_(13.3, T)) / 0.3), anchor="lm")
    if lt > R_(14.9, T): text(dr, (300, 1000), "8 × wstań", FS(56), SHU, ease((lt - R_(14.9, T)) / 0.3), anchor="lm")
    if lt > R_(15.5, T):
        p = ease((lt - R_(15.5, T)) / 0.35); x = 340 + 7 * 92
        dr.ellipse((x - 62, 830 - 140, x + 62, 830 + 16), outline=C(SHU, p), width=5)

def s_eyes(L, lt):
    T = S(16.4); dr = ImageDraw.Draw(L)
    sun(dr, 860, 470, 120)
    clouds(dr, 60, 420, 380)
    p_left = ease((lt - R_(20.3, T)) / 0.7)
    look = 0.0
    if lt > R_(24.3, T): look = math.sin((lt - R_(24.3, T)) * 2.2) * 0.9 * ease((lt - R_(24.3, T)) / 0.4)
    daruma(L, 540, 1270, 270, tilt=0, eyes=(p_left, 0), look=look)
    dr = ImageDraw.Draw(L)
    lab(L, "bez oczu", 280, 600, lt, R_(17.8, T), WASHI, INK, -3, 50, until=R_(19.6, T))
    if R_(19.4, T) < lt < R_(21.3, T):
        # pędzel maluje oko (lewe oko figurki = po prawej stronie ekranu)
        ex = 540 + 270 * 0.62 * 0.45; ey = 1270 - 270 - 270 * 0.55 + 270 * 0.02 - 270 * 0.5 * 0.08
        wig = 10 * math.sin(lt * 18) if lt > R_(20.3, T) else 0
        brush(dr, ex + wig, ey + wig * 0.5, 1, ease((lt - R_(19.4, T)) / 0.3), -55, 1.1)
    lab(L, "cel = lewe oko", 800, 520, lt, R_(19.3, T), SHU, WASHI, 3, 48)
    if lt > R_(21.2, T):
        a = ease((lt - R_(21.2, T)) / 0.3)
        ex = 540 - 270 * 0.62 * 0.45; ey = 1270 - 270 - 270 * 0.55 + 270 * 0.02 - 270 * 0.5 * 0.08
        for k in range(16):
            ang = k / 16 * 2 * math.pi
            if k % 2 == 0:
                dr.arc((ex - 62, ey - 62, ex + 62, ey + 62), math.degrees(ang), math.degrees(ang) + 11, fill=C(SHU, a), width=5)
        lab(L, "prawe: gdy osiągniesz", 290, 1340, lt, R_(21.6, T), WASHI, INK, -2, 44, until=R_(25.6, T))
    lab(L, "przypomina o obietnicy", 540, 1340, lt, R_(26.3, T), AI, WASHI, 2, 48)

def s_core(L, lt):
    T = S(28.3); dr = ImageDraw.Draw(L)
    big(dr, "Upada jak każdy.", 540, 380, 92, lt, R_(30.1, T))
    # przekrój: ciężarek nisko, wahadło wraca do pionu
    tilt = 0.0
    if lt > R_(30.6, T): tilt = wobble(lt, R_(30.6, T), 48, 1.4, 0.45)
    gx, gy, Rr = 540, 1180, 220
    daruma(L, gx, gy, Rr, tilt=tilt, eyes=(1, 0))
    dr = ImageDraw.Draw(L)
    roll = -math.radians(tilt) * Rr
    cx, cy = gx + roll, gy - Rr
    if lt > R_(34.9, T):
        a = ease((lt - R_(34.9, T)) / 0.4)
        # ciężar w środku dolnej kuli (pokazany jako złoty kamień „przez” figurkę)
        r = math.radians(-tilt)
        wx, wy = cx + 0 * math.cos(r), cy + Rr * 0.62
        wx = cx - Rr * 0.62 * math.sin(math.radians(tilt)); wy = cy + Rr * 0.62 * math.cos(math.radians(tilt))
        dr.ellipse((wx - 80, wy - 50, wx + 80, wy + 50), fill=C(GOLD, a), outline=C(INK, a), width=5)
        text(dr, (wx, wy + 2), "ciężar", FS(44), INK, a, anchor="mm")
        # pion
        dr.line((cx, cy - Rr * 1.9, cx, gy + 10), fill=C(AI, a * 0.8), width=4)
        for k in range(12): dr.line((cx, cy - Rr * 1.9 + k * 40, cx, cy - Rr * 1.9 + k * 40 + 20), fill=C(WASHI, a * 0.0))
    dr.line((60, gy + 4, 1020, gy + 4), fill=C(INK), width=5)
    lab(L, "nisko, w samym środku", 540, 1320, lt, R_(35.3, T), GOLD, INK, -2, 48, until=R_(36.9, T))
    lab(L, "wraca do pionu", 540, 1320, lt, R_(37.2, T), SHU, WASHI, 2, 54)
    if R_(32.0, T) < lt < R_(34.8, T):
        lab(L, "siła to nie brak upadków", 760, 560, lt, R_(32.2, T), WASHI, INK, 3, 46, until=R_(34.5, T))

def s_lesson(L, lt):
    T = S(38.9); dr = ImageDraw.Draw(L)
    place(L, cartouche("Lekcja na dziś", size=58, bgc=SHU, fg=WASHI), 540, 340, *pop(lt, R_(39.3, T)))
    dr = ImageDraw.Draw(L)
    big(dr, "Nie licz upadków.", 540, 560, 96, lt, R_(40.5, T), AI)
    if lt > R_(41.4, T):
        p = ease((lt - R_(41.4, T)) / 0.3); f = FS(96); w = tw(f, "upadków.")
        x1 = 540 + tw(f, "Nie licz upadków.") / 2; x0 = x1 - w
        dr.line((x0 - 6, 570, x0 + (w + 12) * p, 550), fill=C(SHU), width=10)
    big(dr, "Licz powstania.", 540, 700, 104, lt, R_(41.8, T), SHU)
    if lt > R_(42.2, T):
        f = FS(104); w = tw(f, "Licz powstania.")
        stroke_under(dr, 540 - w / 2, 540 + w / 2, 760, ease((lt - R_(42.2, T)) / 0.5), AI, 1, 14)
    # mała daruma wstająca obok
    if lt > R_(43.0, T):
        a = ease((lt - R_(43.0, T)) / 0.3)
        daruma(L, 540, 1230, 120, tilt=wobble(lt, R_(43.0, T), 30, 2, 1.3), eyes=(1, 0), a=a)
        dr = ImageDraw.Draw(L)
        lab(L, "twój ciężar = po co zaczynasz", 540, 920, lt, R_(43.6, T), GOLD, INK, -2, 46)

def s_exercise(L, lt):
    T = S(46.3); dr = ImageDraw.Draw(L)
    place(L, cartouche("Ćwiczenie na dziś", size=58, bgc=AI, fg=WASHI), 540, 340, *pop(lt, R_(46.6, T)))
    if lt > R_(47.9, T):
        s1, a1 = pop(lt, R_(47.9, T))
        def mk():
            w, h = 820, 520; pad = 30
            im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
            d.rectangle((pad + 8, pad + 10, pad + w + 8, pad + h + 10), fill=C(INK, 0.25))
            d.rectangle((pad, pad, pad + w, pad + h), fill=C(WHITE), outline=C(INK), width=4)
            text(d, (pad + 50, pad + 70), "Mój cel:", FS(64), INK, anchor="lm")
            for k in range(3): d.line((pad + 50, pad + 180 + k * 90, pad + 500, pad + 180 + k * 90), fill=C(AI3), width=3)
            return im.rotate(-2, resample=Image.BICUBIC, expand=True)
        place(L, cached("paper", mk), 540, 760, s1, a1)
    if lt > R_(49.3, T):
        a = ease((lt - R_(49.3, T)) / 0.3)
        p_eye = ease((lt - R_(50.2, T)) / 0.6)
        daruma(L, 790, 960, 95, eyes=(p_eye, 0), a=a)
        if R_(49.4, T) < lt < R_(51.3, T):
            dr = ImageDraw.Draw(L)
            ex = 790 + 95 * 0.62 * 0.45; ey = 960 - 95 - 95 * 0.55
            brush(dr, ex + 4 * math.sin(lt * 20), ey, 1, 1, -55, 0.7)
    if lt > R_(51.1, T):
        dr = ImageDraw.Draw(L)
        text(dr, (400, 880), "•  wystarczy kropka", FI(52), SHU, ease((lt - R_(51.6, T)) / 0.3), anchor="mm")

def s_final(L, lt):
    T = S(55.7); dr = ImageDraw.Draw(L)
    sun(dr, 540, 760, 230 * ease(lt / 0.5))
    waves(dr, 1060, lt * 1.3, height=220)
    daruma(L, 540, 1110, 170, tilt=wobble(lt, 0.1, 14, 1.6, 1.2), eyes=(1, 0))
    dr = ImageDraw.Draw(L)
    big(dr, "Zapisz na dzień,", 540, 360, 86, lt, R_(56.0, T))
    big(dr, "w którym upadniesz.", 540, 460, 86, lt, R_(56.4, T), SHU)
    place(L, hanko("七転八起", 120, -4), 880, 1300, *pop(lt, R_(57.0, T)))

DRAW = {"cover": s_cover, "intro": s_intro, "proverb": s_proverb, "eyes": s_eyes, "core": s_core,
        "lesson": s_lesson, "exercise": s_exercise, "final": s_final}

# ---------- napisy: słowo po słowie, aktywne słowo na cynobrowej pieczęci ----------
CF = FS(78)
def chunks():
    out, cur = [], []
    for i, (w, a, b) in enumerate(WORDS):
        cur.append(i)
        txt = " ".join(WORDS[j][0] for j in cur)
        gap = WORDS[i + 1][1] - b if i + 1 < len(WORDS) else 9
        if (w[-1] in ".?!:," and len(cur) >= 2) or tw(CF, txt) > 1500 or gap > 0.45 or len(cur) >= 5:
            out.append(cur); cur = []
    if cur: out.append(cur)
    return out
CH = chunks()

def captions(L, t):
    dr = ImageDraw.Draw(L)
    cur = None
    for c in CH:
        if WORDS[c[0]][1] - 0.05 <= t <= WORDS[c[-1]][2] + 0.35: cur = c
    if cur is None: return
    f = CF
    lines, line = [], []
    for j in cur:
        test = " ".join(WORDS[k][0] for k in line + [j])
        if line and tw(f, test) > 900: lines.append(line); line = [j]
        else: line.append(j)
    lines.append(line)
    y = 1505 - (len(lines) - 1) * 46
    # pasek papieru pod napisami
    hh = 60 + 92 * len(lines)
    dr.rectangle((70, y - 74, W - 70, y - 74 + hh), fill=C(WASHI, 0.88), outline=C(INK, 0.5), width=2)
    for ln in lines:
        s = " ".join(WORDS[k][0] for k in ln)
        x = 540 - tw(f, s) / 2
        for k in ln:
            w, a, b = WORDS[k]; ww = tw(f, w)
            if t < a - 0.05:
                dr.text((x, y), w, font=f, fill=C(AI, 0.3), anchor="lm")
            else:
                sc = back((t - a + 0.05) / 0.22)
                if a <= t <= b + 0.05:
                    dr.rectangle((x - 12, y - 42, x + ww + 12, y + 44), fill=C(SHU))
                    dr.text((x, y + int(10 * (1 - sc))), w, font=f, fill=C(WASHI), anchor="lm")
                else:
                    dr.text((x, y + int(10 * (1 - sc))), w, font=f, fill=C(INK), anchor="lm")
            x += ww + tw(f, " ")
        y += 92

def chapters(L, t):
    dr = ImageDraw.Draw(L)
    f = F(INTER + "Inter-ExtraBold.otf", 27)
    widths = [tw(f, n) + 48 for n, *_ in CHAP]; gap = 14
    x = 540 - (sum(widths) + gap * 2) / 2; y = 150
    for (n, t0, t1), w in zip(CHAP, widths):
        on = t0 <= t < t1; done = t >= t1
        fill = SHU if on else WASHI
        dr.rectangle((x, y, x + w, y + 58), fill=C(fill, 1 if not done else 0.6), outline=C(INK), width=3)
        text(dr, (x + w / 2, y + 30), n, f, WASHI if on else INK, 1 if not done else 0.5, anchor="mm")
        x += w + gap

NOTES = [
 (S(10.0), S(15.9), 640, 1260, -3, "Znasz to? Upadek boli,\nale nie musi być końcem."),
 (S(51.3), S(55.6), 560, 1240, 2, "Napisz w komentarzu swój cel.\nTrzymam kciuki."),
]
def note_img(txt, rot):
    def mk():
        f = FI(50); fs = FS(42)
        lines = txt.split("\n"); w = max(tw(f, l) for l in lines) + 90; h = 58 * len(lines) + 110
        pad = 40
        im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        dr.rectangle((pad + 8, pad + 12, pad + w + 8, pad + h + 12), fill=(0, 0, 0, 60))
        dr.rectangle((pad, pad, pad + w, pad + h), fill=(255, 238, 140, 255), outline=(200, 170, 60, 255), width=2)
        dr.polygon([(pad + w - 60, pad + h), (pad + w, pad + h - 60), (pad + w, pad + h)], fill=(232, 208, 106, 255))
        dr.rectangle((pad + w / 2 - 70, pad - 18, pad + w / 2 + 70, pad + 22), fill=(255, 255, 255, 170))
        for i, l in enumerate(lines): dr.text((pad + 45, pad + 40 + i * 58), l, font=f, fill=INK + (255,))
        dr.text((pad + w - 40, pad + h - 24), "— E.", font=fs, fill=SHU + (255,), anchor="rs")
        return im.rotate(rot, resample=Image.BICUBIC, expand=True)
    return cached(("note", txt, rot), mk)

def notes(L, t):
    for a, b, x, y, rot, txt in NOTES:
        if a <= t <= b:
            sc = back((t - a) / 0.45); al = min(ease((t - a) / 0.2), ease((b - t) / 0.25))
            place(L, note_img(txt, rot), x, y, sc * (1 + 0.01 * math.sin((t - a) * 4)), al)

def signature(L, t):
    a = 0.6 * ease((t - 0.3) / 0.8)
    if a <= 0: return
    dr = ImageDraw.Draw(L)
    f1 = F(INTER + "Inter-SemiBold.otf", 21); f2 = FI(29)
    x, y = 56, 1858
    dr.ellipse((x, y - 5, x + 10, y + 5), fill=C(SHU, a))
    text(dr, (x + 20, y), "HISTORIA DNIA", f1, INK, a, anchor="lm")
    text(dr, (x + 20 + tw(f1, "HISTORIA DNIA") + 12, y - 2), "by Edyta Osesik", f2, INK, a, anchor="lm")

def frame(t):
    img = BG.copy()
    TR = 0.4
    for s0, s1, name in SEG:
        if s0 <= t < s1 + (TR if name not in ("cover", "final") else 0):
            L = layer(); DRAW[name](L, t - s0)
            if t >= s1:
                p = inout((t - s1) / TR)
                L.putalpha(L.getchannel("A").point(lambda v: int(v * (1 - p))))
            elif t < s0 + TR and s0 > COVER_END + 0.01:
                p = inout((t - s0) / TR)
                L.putalpha(L.getchannel("A").point(lambda v: int(v * p)))
            img.alpha_composite(L)
    img.alpha_composite(GRAIN)
    T = layer()
    if t >= COVER_END:
        notes(T, t); chapters(T, t); captions(T, t)
        ImageDraw.Draw(T).rectangle((0, 0, W * t / TOTAL, 9), fill=C(SHU))
    signature(T, max(t, 2.0))
    img.alpha_composite(T)
    return img.convert("RGB")

if __name__ == "__main__":
    if sys.argv[1] == "cover":
        frame(0).save("Okladka - Upadnij 7 razy wstan 8.jpg", quality=93)
    elif sys.argv[1] == "stills":
        os.makedirs("stills", exist_ok=True)
        for t in [float(x) for x in sys.argv[2:]]: frame(t).save(f"stills/st_{t}.jpg", quality=85)
    else:
        a, b, name = float(sys.argv[2]), float(sys.argv[3]), sys.argv[4]
        os.makedirs("parts", exist_ok=True)
        tmp = f"parts/tmp_{name}.mp4"
        p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                              "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
        for k in range(round(a * FPS), round(b * FPS)): p.stdin.write(frame(k / FPS).tobytes())
        p.stdin.close()
        if p.wait() == 0: os.rename(tmp, f"parts/{name}.mp4")
