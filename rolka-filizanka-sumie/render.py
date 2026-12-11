import math, os, subprocess, sys, zlib
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from words import WORDS, S

W, H, FPS = 1080, 1920, 30
TOTAL = 66.4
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

PAPER = (243, 238, 226); INK = (22, 22, 24); G1 = (70, 70, 74); G2 = (128, 126, 124); G3 = (188, 184, 176); G4 = (214, 209, 198)
RED = (182, 36, 30); TEA = (112, 116, 96)

def ease(t): t = max(0., min(1., t)); return 1 - (1 - t) ** 3
def inout(t): t = max(0., min(1., t)); return t * t * (3 - 2 * t)
def back(t, c=1.7):
    t = max(0., min(1., t)); return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2
def lerp(a, b, t): return a + (b - a) * t
def clamp(x, a=0., b=1.): return max(a, min(b, x))
def tw(f, s): b = f.getbbox(s); return b[2] - b[0]
def layer(): return Image.new("RGBA", (W, H), (0, 0, 0, 0))
def C(c, a=1.0): return c[:3] + (int(255 * clamp(a)),)
def text(dr, xy, s, f, fill, a=1.0, anchor="la", spacing=8):
    if a > 0: dr.multiline_text(xy, s, font=f, fill=C(fill, a), anchor=anchor, spacing=spacing)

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

# ---------- pędzel ----------
def resample(pts, step=3.0):
    out = [pts[0]]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        d = math.hypot(x1 - x0, y1 - y0); n = max(1, int(d / step))
        for k in range(1, n + 1): out.append((x0 + (x1 - x0) * k / n, y0 + (y1 - y0) * k / n))
    return out
def smooth(pts, n=12):
    """Catmull-Rom przez punkty kontrolne"""
    if len(pts) < 3: return pts
    P = [pts[0]] + list(pts) + [pts[-1]]; out = []
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(n):
            t = k / n; t2 = t * t; t3 = t2 * t
            out.append(tuple(0.5 * ((2 * p1[j]) + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3) for j in (0, 1)))
    out.append(pts[-1]); return out

def bstroke(dr, pts, w, col=INK, a=1.0, prog=1.0, taper=(0.15, 0.35), dry=0.45, seed=None, curve=True):
    """pociągnięcie pędzlem: grubość zmienna, sucha końcówka z prześwitami włosia"""
    if prog <= 0 or a <= 0: return
    P = resample(smooth(pts) if curve and len(pts) > 2 else pts)
    n = len(P); m = max(1, int(n * clamp(prog)))
    sd = seed if seed is not None else zlib.crc32(repr([(int(x), int(y)) for x, y in pts[:3]]).encode())
    r = np.random.default_rng(sd)
    jit = r.random(n); bri = r.random((n, 3))
    t0, t1 = taper
    for i in range(m):
        t = i / max(1, n - 1)
        prof = min(1.0, (t / t0) ** 0.5 if t < t0 else 1.0, ((1 - t) / t1) ** 0.7 if t > 1 - t1 else 1.0)
        rad = max(0.8, w * (0.35 + 0.65 * prof) * (0.92 + 0.16 * jit[i]))
        x, y = P[i]
        if t > 1 - dry and jit[i] < (t - (1 - dry)) / dry * 0.75:
            # suchy pędzel: tylko pojedyncze włosie
            for b in range(3):
                ox = (bri[i, b] - 0.5) * rad * 1.8
                dr.ellipse((x + ox - 1.6, y + ox * 0.3 - 1.6, x + ox + 1.6, y + ox * 0.3 + 1.6), fill=C(col, a * 0.8))
            continue
        dr.ellipse((x - rad, y - rad, x + rad, y + rad), fill=C(col, a))

def wash_img(key, w, h, shape, col=G2, a=0.5, blur=16):
    """rozmyta plama rozcieńczonego tuszu"""
    def mk():
        pad = blur * 3
        m = Image.new("L", (w + 2 * pad, h + 2 * pad), 0); d = ImageDraw.Draw(m)
        shape(d, pad)
        m = m.filter(ImageFilter.GaussianBlur(blur))
        r = np.random.default_rng(zlib.crc32(str(key).encode()))
        n = r.normal(0, 1, (m.height // 6 + 1, m.width // 6 + 1)).astype(np.float32)
        n = np.array(Image.fromarray(((n * 30) + 128).clip(0, 255).astype(np.uint8)).resize(m.size, Image.BICUBIC), np.float32) / 255
        al = np.array(m, np.float32) * (0.75 + 0.45 * n) * a
        im = np.zeros((m.height, m.width, 4), np.uint8); im[..., :3] = col; im[..., 3] = al.clip(0, 255).astype(np.uint8)
        # ciemniejszy brzeg plamy (tusz zbiera się na krawędzi)
        e = np.array(m.filter(ImageFilter.FIND_EDGES), np.float32)
        im[..., 3] = np.maximum(im[..., 3], (e * 1.4 * a).clip(0, 255).astype(np.uint8))
        return Image.fromarray(im, "RGBA")
    return cached(("wash", key), mk)

def blob(L, key, cx, cy, rx, ry, col=G2, a=0.5, blur=16, alpha=1.0):
    im = wash_img(key, int(2 * rx), int(2 * ry), lambda d, p: d.ellipse((p, p, p + 2 * rx, p + 2 * ry), fill=255), col, a, blur)
    place(L, im, cx, cy, 1, alpha)

def enso(dr, cx, cy, r, prog=1.0, w=26, a=1.0, start=-100, seed=7):
    pts = [(cx + r * math.cos(math.radians(start + k * 5.4)) * (1 + 0.015 * math.sin(k * 0.7)), cy + r * math.sin(math.radians(start + k * 5.4))) for k in range(63)]
    bstroke(dr, pts, w, INK, a, prog, taper=(0.04, 0.4), dry=0.4, seed=seed)

def hanko(chars, size=130, rot=4):
    def mk():
        im = Image.new("RGBA", (size + 40, size + 40), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        dr.rounded_rectangle((20, 20, 20 + size, 20 + size), 12, fill=C(RED))
        f = FJ(int(size * (0.7 if len(chars) == 1 else 0.36)))
        if len(chars) == 1: text(dr, (20 + size / 2, 20 + size / 2), chars, f, PAPER, anchor="mm")
        else:
            q = size / 2; pos = [(20 + q * 1.5, 20 + q * .5), (20 + q * 1.5, 20 + q * 1.5), (20 + q * .5, 20 + q * .5), (20 + q * .5, 20 + q * 1.5)]
            for c, (x, y) in zip(chars, pos): text(dr, (x, y), c, f, PAPER, anchor="mm")
        a = np.array(im); r = np.random.default_rng(5); m = r.random(a.shape[:2]) < 0.07
        a[..., 3] = np.where(m & (a[..., 3] > 0), (a[..., 3] * 0.3).astype(np.uint8), a[..., 3])
        return Image.fromarray(a).rotate(rot, resample=Image.BICUBIC, expand=True)
    return cached(("hanko", chars, size, rot), mk)

# ---------- tło: papier ryżowy + bambus ----------
rng = np.random.default_rng(11)
def make_bg():
    arr = np.zeros((H, W, 3), np.float32) + np.array(PAPER, np.float32)
    n = rng.normal(0, 1, (H // 3, W // 3)).astype(np.float32)
    n = np.array(Image.fromarray(((n * 18) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) - 128
    arr += n[..., None] * 0.3
    yy, xx = np.mgrid[0:H, 0:W]
    vig = ((xx - W / 2) / (W * 0.75)) ** 2 + ((yy - H / 2) / (H * 0.7)) ** 2
    arr -= (vig * 26)[..., None]
    img = Image.fromarray(arr.clip(0, 255).astype(np.uint8)).convert("RGBA")
    d = ImageDraw.Draw(img)
    for _ in range(420):
        x, y = rng.uniform(0, W), rng.uniform(0, H); L_ = rng.uniform(10, 60); a = rng.uniform(0, math.pi)
        d.line((x, y, x + L_ * math.cos(a), y + L_ * math.sin(a)), fill=(226, 219, 204, 255), width=1)
    # bambus przy prawej krawędzi, blady tusz
    L = layer(); dl = ImageDraw.Draw(L)
    for bx, top, wdt in [(1010, 230, 15), (960, 520, 10)]:
        y = top
        while y < 1380:
            seg = rng.uniform(150, 210)
            bstroke(dl, [(bx, y + 8), (bx + 3, y + seg / 2), (bx, y + seg - 8)], wdt, G2, 0.55, taper=(0.06, 0.06), dry=0.2, curve=False, seed=int(y))
            dl.line((bx - wdt - 4, y + seg - 2, bx + wdt + 4, y + seg + 2), fill=C(G1, 0.6), width=4)
            y += seg
    for lx, ly, ang, ln in [(1000, 420, 200, 130), (995, 450, 165, 110), (955, 760, 205, 120), (950, 790, 170, 95), (1005, 1080, 195, 125)]:
        r = math.radians(ang)
        pts = [(lx, ly), (lx + ln * 0.5 * math.cos(r), ly + ln * 0.5 * math.sin(r) - 10), (lx + ln * math.cos(r), ly + ln * math.sin(r))]
        bstroke(dl, pts, 13, G1, 0.45, taper=(0.3, 0.6), dry=0.3, seed=lx + ly)
    img.alpha_composite(L)
    return img
BG = make_bg()

# ---------- rekwizyty ----------
TABLE_Y = 1010
def table(dr, a=1.0):
    bstroke(dr, [(130, TABLE_Y), (540, TABLE_Y - 4), (960, TABLE_Y + 2)], 11, INK, a, taper=(0.04, 0.12), dry=0.25, seed=3)
    bstroke(dr, [(170, TABLE_Y + 8), (175, TABLE_Y + 110)], 9, INK, a, taper=(0.1, 0.4), seed=4, curve=False)
    bstroke(dr, [(910, TABLE_Y + 8), (905, TABLE_Y + 110)], 9, INK, a, taper=(0.1, 0.4), seed=5, curve=False)

CUP = (600, TABLE_Y - 4, 180, 200, 128)  # x, dno, wysokość, szer. góra, szer. dół
def cup(L, x=None, base=None, fill=0.0, a=1.0, s=1.0):
    cx, by, h, wt, wb = CUP
    if x is not None: cx = x
    if base is not None: by = base
    h *= s; wt *= s; wb *= s
    dr = ImageDraw.Draw(L)
    top = by - h
    poly = [(cx - wt / 2, top), (cx + wt / 2, top), (cx + wb / 2, by), (cx - wb / 2, by)]
    dr.polygon(poly, fill=C(PAPER, a))
    blob(L, ("cupwash", s), cx + 8 * s, top + h * 0.62, wt * 0.42, h * 0.38, G3, 0.55, 12, a)
    if fill > 0:
        lv = top + h * (1 - fill) + 6
        wl = lerp(wb, wt, (by - lv) / h)
        dr.polygon([(cx - wl / 2 + 5, lv), (cx + wl / 2 - 5, lv), (cx + wb / 2 - 6, by - 6), (cx - wb / 2 + 6, by - 6)], fill=C(TEA, a * 0.75))
        dr.ellipse((cx - wl / 2 + 5, lv - 9, cx + wl / 2 - 5, lv + 9), fill=C(TEA, a * 0.95))
    bstroke(dr, [(cx - wt / 2, top), (cx - wt / 2 + (wt - wb) / 4 - 3, by - h / 2), (cx - wb / 2, by)], 7 * s, INK, a, taper=(0.1, 0.3), seed=11)
    bstroke(dr, [(cx + wt / 2, top), (cx + wt / 2 - (wt - wb) / 4 + 3, by - h / 2), (cx + wb / 2, by)], 7 * s, INK, a, taper=(0.1, 0.3), seed=12)
    bstroke(dr, [(cx - wb / 2 - 4, by), (cx, by + 4), (cx + wb / 2 + 4, by)], 8 * s, INK, a, taper=(0.1, 0.1), seed=13)
    dr.arc((cx - wt / 2, top - 14 * s, cx + wt / 2, top + 14 * s), 0, 360, fill=C(INK, a), width=max(2, int(5 * s)))

def teapot_pts(cx, cy, ang, s=1.0):
    r = math.radians(ang); c, sn = math.cos(r), math.sin(r)
    def T(p): return (cx + s * (p[0] * c - p[1] * sn), cy + s * (p[0] * sn + p[1] * c))
    return T
def teapot(L, cx, cy, ang, a=1.0, s=1.0):
    T = teapot_pts(cx, cy, ang, s); dr = ImageDraw.Draw(L)
    body = [T((130 * math.cos(k / 40 * 2 * math.pi), 100 * math.sin(k / 40 * 2 * math.pi) + 10)) for k in range(41)]
    dr.polygon(body, fill=C(PAPER, a))
    blob(L, ("potwash", s), *T((20, 30)), 115 * s, 75 * s, G2, 0.5, 16, a)
    dr = ImageDraw.Draw(L)
    bstroke(dr, body[3:38], 9 * s, INK, a, taper=(0.05, 0.2), seed=21, curve=False)
    bstroke(dr, [T((115, 0)), T((165, -30)), T((205, -78))], 13 * s, INK, a, taper=(0.05, 0.3), seed=22)       # dzióbek
    bstroke(dr, [T((-80, -78)), T((0, -175)), T((80, -78))], 8 * s, G1, a, taper=(0.1, 0.1), seed=23)          # pałąk bambusowy
    bstroke(dr, [T((-45, -92)), T((45, -92))], 10 * s, INK, a, taper=(0.2, 0.2), seed=24, curve=False)       # pokrywka
    dr.ellipse((*T((-10, -112)), *T((10, -92))), fill=C(INK, a))
    return T((205, -78))

def person_master(L, x, gy, a=1.0, s=1.0):
    """siedzący mistrz: plama szaty i kilka pociągnięć"""
    blob(L, ("robeM", s), x, gy - 120 * s, 150 * s, 120 * s, G2, 0.55, 18, a)
    dr = ImageDraw.Draw(L)
    bstroke(dr, [(x - 150 * s, gy), (x - 110 * s, gy - 150 * s), (x - 40 * s, gy - 230 * s)], 12 * s, INK, a, seed=31)
    bstroke(dr, [(x + 40 * s, gy - 230 * s), (x + 120 * s, gy - 150 * s), (x + 160 * s, gy)], 12 * s, INK, a, seed=32)
    bstroke(dr, [(x - 160 * s, gy + 4), (x, gy + 10 * s), (x + 170 * s, gy)], 10 * s, INK, a, seed=33)
    bstroke(dr, [(x - 30 * s, gy - 225 * s), (x, gy - 150 * s), (x + 30 * s, gy - 225 * s)], 7 * s, G1, a, seed=34)
    dr.ellipse((x - 48 * s, gy - 330 * s, x + 48 * s, gy - 234 * s), fill=C(PAPER, a))
    enso(dr, x, gy - 282 * s, 48 * s, 1, 7 * s, a, -60, 35)
    bstroke(dr, [(x - 20 * s, gy - 285 * s), (x - 6 * s, gy - 282 * s)], 4 * s, INK, a, seed=36, curve=False)
    bstroke(dr, [(x + 6 * s, gy - 282 * s), (x + 20 * s, gy - 285 * s)], 4 * s, INK, a, seed=37, curve=False)

def person_prof(L, x, gy, a=1.0, s=1.0, shake=0.0, mouth=False):
    """stojący profesor z księgą"""
    x += shake
    blob(L, ("robeP", s), x, gy - 170 * s, 90 * s, 170 * s, G3, 0.7, 16, a)
    dr = ImageDraw.Draw(L)
    bstroke(dr, [(x - 70 * s, gy), (x - 60 * s, gy - 180 * s), (x - 40 * s, gy - 330 * s)], 11 * s, INK, a, seed=41)
    bstroke(dr, [(x + 40 * s, gy - 330 * s), (x + 62 * s, gy - 180 * s), (x + 75 * s, gy)], 11 * s, INK, a, seed=42)
    bstroke(dr, [(x - 36 * s, gy - 300 * s), (x - 90 * s, gy - 220 * s), (x - 70 * s, gy - 170 * s)], 9 * s, INK, a, seed=43)
    dr.rectangle((x - 130 * s, gy - 215 * s, x - 60 * s, gy - 150 * s), fill=C(INK, a))  # księga
    dr.ellipse((x - 42 * s, gy - 430 * s, x + 42 * s, gy - 346 * s), fill=C(PAPER, a))
    enso(dr, x, gy - 388 * s, 42 * s, 1, 6 * s, a, -40, 44)
    bstroke(dr, [(x - 46 * s, gy - 420 * s), (x, gy - 450 * s), (x + 46 * s, gy - 420 * s)], 10 * s, INK, a, seed=45)  # czapka
    if mouth: dr.ellipse((x - 26 * s, gy - 375 * s, x - 10 * s, gy - 360 * s), fill=C(INK, a))
    else: bstroke(dr, [(x - 26 * s, gy - 368 * s), (x - 10 * s, gy - 368 * s)], 3 * s, INK, a, seed=46, curve=False)
    dr.ellipse((x - 28 * s, gy - 398 * s, x - 20 * s, gy - 390 * s), fill=C(INK, a))

def head_profile(dr, cx, cy, s=1.0, a=1.0, prog=1.0):
    pts = [(cx + 80, cy + 230), (cx + 70, cy + 120), (cx + 120, cy + 70), (cx + 95, cy + 40), (cx + 125, cy - 10), (cx + 110, cy - 120),
           (cx + 10, cy - 210), (cx - 120, cy - 190), (cx - 190, cy - 60), (cx - 170, cy + 80), (cx - 110, cy + 150), (cx - 100, cy + 230)]
    pts = [(cx + (x - cx) * s, cy + (y - cy) * s) for x, y in pts]
    bstroke(dr, pts, 10 * s, INK, a, prog, taper=(0.05, 0.25), seed=51)

def lab(L, s, x, y, lt, t0, red=False, size=50, until=None, rot=0):
    """podpis pędzlem: tekst + szybkie podkreślenie tuszem"""
    if lt < t0: return
    if until is not None and lt > until + 0.3: return
    a = ease((lt - t0) / 0.25)
    if until is not None and lt > until: a *= 1 - (lt - until) / 0.3
    dr = ImageDraw.Draw(L); f = FS(size); w = tw(f, s)
    yo = 14 * (1 - ease((lt - t0) / 0.35))
    text(dr, (x, y + yo), s, f, RED if red else INK, a, anchor="mm")
    bstroke(dr, [(x - w / 2 - 10, y + size * 0.55), (x, y + size * 0.6), (x + w / 2 + 14, y + size * 0.5)], 5, RED if red else G1, a * 0.85,
            ease((lt - t0 - 0.1) / 0.4), taper=(0.05, 0.5), seed=zlib.crc32(s.encode()))

def big(dr, s, x, y, size, lt, t0, col=INK, anchor="mm", ital=False):
    f = FI(size) if ital else FS(size); a = ease((lt - t0) / 0.3)
    text(dr, (x, y + 18 * (1 - ease((lt - t0) / 0.35))), s, f, col, a, anchor=anchor)

def title_card(L, s, lt, t0, y=330):
    if lt < t0: return
    dr = ImageDraw.Draw(L); a = ease((lt - t0) / 0.3); f = FS(60)
    w = tw(f, s)
    bstroke(dr, [(540 - w / 2 - 40, y + 4), (540, y - 4), (540 + w / 2 + 40, y + 6)], 46, INK, a * 0.92, ease((lt - t0) / 0.45), taper=(0.05, 0.25), seed=zlib.crc32(s.encode()))
    text(dr, (540, y), s, f, PAPER, ease((lt - t0 - 0.25) / 0.3), anchor="mm")

# ---------- sceny ----------
COVER_END = S(0.35)
def R_(x, T): return S(x) - T

SEG = [(0, COVER_END, "cover"), (COVER_END, S(6.75), "arrive"), (S(6.75), S(17.9), "pour"), (S(17.9), S(23.1), "stop"),
       (S(23.1), S(33.4), "mirror"), (S(33.4), S(42.5), "core"), (S(42.5), S(54.9), "lesson"), (S(54.9), S(65.9), "exercise"),
       (S(65.9), TOTAL, "final")]
CHAP = [("PRZYPOWIEŚĆ", COVER_END, S(33.4)), ("SEDNO", S(33.4), S(42.5)), ("LEKCJA", S(42.5), TOTAL)]

def draw_cover(L):
    dr = ImageDraw.Draw(L)
    blob(L, "covwash", 540, 930, 300, 300, G4, 0.8, 30)
    dr = ImageDraw.Draw(L)
    enso(dr, 540, 930, 340, 1, 34)
    table(dr)
    # rozlana herbata
    blob(L, "covpud", 600, TABLE_Y + 8, 300, 26, TEA, 0.65, 8)
    cup(L, fill=1.0)
    tip = teapot(L, 345, 720, 34, s=0.88)
    dr = ImageDraw.Draw(L)
    bstroke(dr, [tip, (tip[0] + 22, tip[1] + 40), (tip[0] + 34, 820)], 7, TEA, 0.9, taper=(0.02, 0.1), dry=0.0, seed=61)
    for k, (dx, h) in enumerate([(-96, 70), (98, 90)]):
        bstroke(dr, [(600 + dx, 830), (600 + dx * 1.05, 830 + h * 0.5), (600 + dx * 0.9, TABLE_Y)], 5, TEA, 0.85, taper=(0.02, 0.2), dry=0.0, seed=62 + k)
    text(dr, (540, 300), "Pełna", FS(170), INK, anchor="mm")
    text(dr, (540, 440), "filiżanka", FS(150), INK, anchor="mm")
    bstroke(dr, [(300, 505), (540, 494), (790, 510)], 12, RED, 1, taper=(0.05, 0.4), seed=64)
    text(dr, (540, 1335), "dlaczego nic już się nie mieści?", FI(58), INK, anchor="mm")
    place(L, hanko("禅", 120, 4), 900, 640)
    text(dr, (540, 1405), "przypowieść zen", FS(44), RED, anchor="mm")

def s_cover(L, lt): draw_cover(L)

def s_arrive(L, lt):
    T = COVER_END; dr = ImageDraw.Draw(L)
    bstroke(dr, [(80, 1120), (540, 1115), (1000, 1122)], 8, G1, ease(lt / 0.5), taper=(0.04, 0.2), seed=70)
    blob(L, "moon", 300, 520, 110, 110, G4, 0.9, 20, ease(lt / 0.5))
    person_master(L, 300, 1110, ease(lt / 0.4))
    p = ease((lt - R_(1.8, T)) / 1.6)
    person_prof(L, lerp(1180, 760, p), 1110, 1.0, 1.0, mouth=R_(4.2, T) < lt < R_(6.4, T) and int(lt * 8) % 2 == 0)
    lab(L, "mistrz Nan-in", 300, 700, lt, R_(0.9, T), size=48)
    lab(L, "profesor", 780, 560, lt, R_(2.4, T), size=48)
    if lt > R_(4.6, T):
        a = ease((lt - R_(4.6, T)) / 0.3); dr = ImageDraw.Draw(L)
        enso(dr, 700, 400 - 0, 120, ease((lt - R_(4.6, T)) / 0.5), 8, a, -120, 71)
        text(dr, (700, 400), "czym jest\nzen?", FI(52), INK, a, anchor="mm", spacing=4)

def s_pour(L, lt):
    T = S(6.75); dr = ImageDraw.Draw(L)
    table(dr)
    t_fill0, t_fill1, t_over = R_(9.1, T), R_(11.3, T), R_(11.9, T)
    fill = clamp((lt - t_fill0) / (t_fill1 - t_fill0))
    over = lt - t_over
    if over > 0:
        rx = min(390, 110 + 120 * over); a_ = min(0.7, 0.3 + over * 0.2)
        blob(L, ("pud", int(rx / 20)), 600, TABLE_Y + 8, rx, 18 + min(14, over * 6), TEA, 0.65, 8, a_ / 0.7)
    cup(L, fill=fill)
    ang = 34 * ease((lt - R_(7.6, T)) / 0.9)
    tip = teapot(L, 330, 690, ang)
    dr = ImageDraw.Draw(L)
    if lt > R_(8.9, T):
        pr = ease((lt - R_(8.9, T)) / 0.3)
        wob = 4 * math.sin(lt * 14)
        bstroke(dr, [tip, (tip[0] + 20 + wob, tip[1] + 50), (tip[0] + 32, lerp(tip[1] + 60, 830 + (1 - fill) * 160, pr))], 7, TEA, 0.9, pr, taper=(0.02, 0.05), dry=0, seed=81)
    if over > 0:
        for k, dx in enumerate([-96, 98]):
            pr = ease(over / 0.8)
            bstroke(dr, [(600 + dx, 828), (600 + dx * 1.06 + 3 * math.sin(lt * 9 + k), 920), (600 + dx * 0.92, TABLE_Y)], 5, TEA, 0.85, pr, taper=(0.02, 0.2), dry=0, seed=82 + k)
    # kapanie ze stołu
    if lt > R_(14.8, T):
        for k in range(5):
            ph = (lt - R_(14.8, T) - k * 0.35)
            if ph < 0: continue
            u = ph % 1.1; x = 950 - k * 9
            y = TABLE_Y + 14 + 420 * u * u
            dr.ellipse((x - 6, y - 9, x + 6, y + 9), fill=C(TEA, 0.85 * (1 - u / 1.1)))
    lab(L, "pełna", 820, 760, lt, R_(10.0, T), size=56)
    lab(L, "…i dalej", 820, 850, lt, R_(12.0, T), red=True, size=56)

def s_stop(L, lt):
    T = S(17.9); dr = ImageDraw.Draw(L)
    table(dr)
    blob(L, ("pud", 19), 600, TABLE_Y + 8, 390, 32, TEA, 0.65, 8)
    cup(L, fill=1.0)
    ang = 34 * (1 - ease((lt - R_(21.7, T)) / 0.7))
    tx = lerp(330, 250, ease((lt - R_(21.7, T)) / 0.7))
    teapot(L, tx, 690, ang)
    dr = ImageDraw.Draw(L)
    if lt < R_(21.7, T):
        tip = teapot_pts(330, 690, 34)((205, -78))
        bstroke(dr, [tip, (tip[0] + 20, tip[1] + 50), (tip[0] + 32, 830)], 7, TEA, 0.9, taper=(0.02, 0.05), dry=0, seed=81)
    sh = 9 * math.sin(lt * 40) * (1 - ease((lt - R_(18.3, T) - 0.5) / 0.6)) if lt > R_(18.3, T) else 0
    f = FS(150)
    if lt > R_(18.3, T):
        s1 = back((lt - R_(18.3, T)) / 0.35)
        im = cached("przestan", lambda: (lambda im: (ImageDraw.Draw(im).text((im.width / 2, im.height / 2), "Przestań!", font=f, fill=C(RED), anchor="mm"), im)[1])(Image.new("RGBA", (900, 260), (0, 0, 0, 0))))
        place(L, im, 540 + sh, 400, s1, ease((lt - R_(18.3, T)) / 0.15))
    lab(L, "więcej się nie zmieści", 770, 560, lt, R_(19.2, T), size=52)

def s_mirror(L, lt):
    T = S(23.1); dr = ImageDraw.Draw(L)
    hx, hy = 470, 820
    blob(L, "headwash", hx - 20, hy, 150, 180, G4, 0.85, 22)
    dr = ImageDraw.Draw(L)
    head_profile(dr, hx, hy, 1.0, 1.0, ease(lt / 0.8))
    opinions = [("racja", 0), ("wiem", 1), ("zawsze tak", 2), ("nie", 3), ("to proste", 4), ("ja wiem lepiej", 5), ("znam to", 6)]
    drain = lt - R_(31.0, T)
    for txt, k in opinions:
        t0 = R_(25.5, T) + k * 0.18
        if lt < t0: continue
        row = k
        y = hy + 160 - row * 62
        x = hx - 40 + (k % 2) * 30 - 10
        a = ease((lt - t0) / 0.2)
        if drain > 0:
            y += 600 * drain * drain * (1 + k * 0.1); a *= 1 - ease(drain / 0.6)
        if y < hy - 190 and drain <= 0:  # wylewa się nad głową
            x += 20 * math.sin(lt * 3 + k)
        text(dr, (x, y), txt, FI(44 if k < 5 else 40), INK if k % 3 else RED, a, anchor="mm")
    lab(L, "„Jesteś jak ta filiżanka”", 540, 400, lt, R_(23.2, T), size=56, until=R_(27.3, T))
    if lt > R_(27.5, T):
        a = ease((lt - R_(27.5, T)) / 0.4)
        cup(L, x=820, base=1130, fill=0, a=a, s=0.8)
        dr = ImageDraw.Draw(L)
        for k in range(3):
            ph = lt * 1.2 + k
            pts = [(790 + k * 28 + 10 * math.sin(ph + j * 0.9), 970 - j * 30) for j in range(6)]
            bstroke(dr, pts, 4, G2, a * 0.7, taper=(0.3, 0.5), dry=0.2, seed=90 + k)
        lab(L, "pusta = gotowa", 770, 1240, lt, R_(29.6, T), red=True, size=48)
    lab(L, "jak pokazać zen?", 540, 400, lt, R_(27.6, T), size=56)

def s_core(L, lt):
    T = S(33.4); dr = ImageDraw.Draw(L)
    big(dr, "Pełna filiżanka", 540, 400, 92, lt, R_(35.7, T))
    big(dr, "nie przyjmie ani kropli.", 540, 500, 72, lt, R_(36.8, T), RED)
    table(dr)
    cup(L, fill=1.0, s=1.15)
    td = R_(37.6, T)
    if lt > td:
        u = lt - td; dr = ImageDraw.Draw(L)
        top = CUP[1] - CUP[2] * 1.15
        if u < 0.5:
            y = lerp(620, top, (u / 0.5) ** 2)
            dr.ellipse((594, y - 16, 606, y + 6), fill=C(TEA)); dr.polygon([(594, y - 4), (600, y - 26), (606, y - 4)], fill=C(TEA))
        else:
            v = u - 0.5
            for k in (-1, 1):
                x = 600 + k * 160 * ease(v / 0.6); y = top - 70 * math.sin(min(1, v / 0.6) * math.pi) + 40 * max(0, v - 0.6)
                al = 1 - ease((v - 0.6) / 0.5)
                dr.ellipse((x - 8, y - 8, x + 8, y + 8), fill=C(TEA, al))
            text(dr, (600, top - 120), "✕", FJ(60), RED, ease(v / 0.3) * (1 - ease((v - 1.0) / 0.5)), anchor="mm")
    if lt > R_(39.2, T):
        a = ease((lt - R_(39.2, T)) / 0.4)
        lab(L, "tak samo głowa, która wie z góry", 540, 1240, lt, R_(39.4, T), size=48)

def s_lesson(L, lt):
    T = S(42.5); dr = ImageDraw.Draw(L)
    title_card(L, "Lekcja na dziś", lt, R_(42.8, T))
    dr = ImageDraw.Draw(L)
    big(dr, "Zanim odpowiesz,", 540, 500, 88, lt, R_(44.5, T))
    big(dr, "zrób miejsce.", 540, 600, 96, lt, R_(45.8, T), RED)
    cx, cy = 540, 930
    pe = ease((lt - R_(45.9, T)) / 1.1)
    enso(dr, cx, cy, 210, pe, 26, 1, -100, 101)
    if lt > R_(48.0, T):
        lab(L, "wiedza jest cenna", 540, cy - 30, lt, R_(48.0, T), size=48, until=R_(50.0, T))
    if lt > R_(50.2, T):
        lab(L, "„wiem już wszystko”", 540, cy - 30, lt, R_(50.2, T), red=True, size=50)
    if lt > R_(52.6, T):
        # drzwi shoji zasuwają się na enso
        p = ease((lt - R_(52.6, T)) / 0.7)
        for k in (-1, 1):
            x0 = 540 + k * lerp(420, 0, p); x1 = x0 + k * 300
            xa, xb = min(x0, x1), max(x0, x1)
            dr.rectangle((xa, 690, xb, 1170), fill=C(PAPER, 0.96))
            bstroke(dr, [(xa, 690), (xa, 1170)], 6, INK, 1, taper=(0.02, 0.02), curve=False, seed=110 + k)
            bstroke(dr, [(xb, 690), (xb, 1170)], 6, INK, 1, taper=(0.02, 0.02), curve=False, seed=112 + k)
            for j in range(1, 5):
                y = 690 + j * 96; dr.line((xa, y, xb, y), fill=C(G1, 0.8), width=3)
            dr.line(((xa + xb) / 2, 690, (xa + xb) / 2, 1170), fill=C(G1, 0.8), width=3)
        lab(L, "zamyka drzwi", 540, 1250, lt, R_(52.8, T), red=True, size=54)

def s_exercise(L, lt):
    T = S(54.9); dr = ImageDraw.Draw(L)
    title_card(L, "Ćwiczenie na dziś", lt, R_(55.2, T))
    dr = ImageDraw.Draw(L)
    if lt > R_(57.9, T):
        s1, a1 = pop(lt, R_(57.9, T), 0.5)
        im = cached("qmark", lambda: (lambda im: (ImageDraw.Draw(im).text((150, 170), "?", font=FS(320), fill=C(RED), anchor="mm"), im)[1])(Image.new("RGBA", (300, 340), (0, 0, 0, 0))))
        blob(L, "qwash", 540, 640, 150, 150, G4, 0.85, 24, a1)
        place(L, im, 540, 640, s1, a1)
    items = [("jedno pytanie", 58.3), ("bez gotowej odpowiedzi", 60.1), ("wysłuchaj do końca", 62.5), ("bez przerywania", 64.3)]
    dr = ImageDraw.Draw(L)
    for k, (s, t0) in enumerate(items):
        tt = R_(t0, T)
        if lt < tt: continue
        y = 880 + k * 92; a = ease((lt - tt) / 0.3)
        enso(dr, 250, y, 26, ease((lt - tt) / 0.4), 6, a, -100, 120 + k)
        text(dr, (300, y), s, FS(58), INK, a, anchor="lm")
        if lt > tt + 0.4:
            bstroke(dr, [(238, y), (250, y + 14), (276, y - 22)], 6, RED, 1, ease((lt - tt - 0.4) / 0.3), taper=(0.05, 0.3), curve=False, seed=130 + k)

def s_final(L, lt):
    T = S(65.9); dr = ImageDraw.Draw(L)
    big(dr, "Opróżnij filiżankę.", 540, 400, 92, lt, R_(66.2, T))
    blob(L, "finwash", 540, 880, 240, 240, G4, 0.8, 30, ease(lt / 0.6))
    dr = ImageDraw.Draw(L)
    enso(dr, 540, 880, 260, ease((lt - 0.1) / 1.2), 28, 1, -100, 141)
    cup(L, x=540, base=1000, fill=0, s=1.0)
    dr = ImageDraw.Draw(L)
    for k in range(3):
        ph = lt * 1.2 + k
        pts = [(505 + k * 35 + 12 * math.sin(ph + j * 0.9), 790 - j * 34) for j in range(6)]
        bstroke(dr, pts, 5, G2, 0.75 * ease((lt - 0.5) / 0.6), taper=(0.3, 0.5), dry=0.2, seed=150 + k)
    big(dr, "na dzień, gdy masz rację", 540, 520, 58, lt, R_(70.5, T), RED, ital=True)
    big(dr, "za szybko", 540, 590, 58, lt, R_(72.2, T), RED, ital=True)
    place(L, hanko("空", 110, -4), 890, 690, *pop(lt, R_(67.0, T)))

DRAW = {"cover": s_cover, "arrive": s_arrive, "pour": s_pour, "stop": s_stop, "mirror": s_mirror, "core": s_core,
        "lesson": s_lesson, "exercise": s_exercise, "final": s_final}

# ---------- napisy ----------
CF = FS(78)
def chunks():
    out, cur = [], []
    for i, (w, a, b) in enumerate(WORDS):
        cur.append(i)
        txt = " ".join(WORDS[j][0] for j in cur)
        gap = WORDS[i + 1][1] - b if i + 1 < len(WORDS) else 9
        if (w[-1] in ".?!:,”" and len(cur) >= 2) or tw(CF, txt) > 1500 or gap > 0.45 or len(cur) >= 5:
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
    for ln in lines:
        s = " ".join(WORDS[k][0] for k in ln)
        x = 540 - tw(f, s) / 2
        for k in ln:
            w, a, b = WORDS[k]; ww = tw(f, w)
            if t < a - 0.05:
                dr.text((x, y), w, font=f, fill=C(G2, 0.45), anchor="lm")
            else:
                sc = back((t - a + 0.05) / 0.22)
                if a <= t <= b + 0.05:
                    dr.rounded_rectangle((x - 12, y - 42, x + ww + 12, y + 44), 6, fill=C(RED))
                    dr.text((x, y + int(10 * (1 - sc))), w, font=f, fill=C(PAPER), anchor="lm")
                else:
                    dr.text((x, y + int(10 * (1 - sc))), w, font=f, fill=C(INK), anchor="lm")
            x += ww + tw(f, " ")
        y += 92

def chapters(L, t):
    dr = ImageDraw.Draw(L)
    f = F(INTER + "Inter-ExtraBold.otf", 26)
    widths = [tw(f, n) + 48 for n, *_ in CHAP]; gap = 16
    x = 540 - (sum(widths) + gap * 2) / 2; y = 150
    for (n, t0, t1), w in zip(CHAP, widths):
        on = t0 <= t < t1; done = t >= t1
        if on: dr.rounded_rectangle((x, y, x + w, y + 54), 6, fill=C(RED))
        else: dr.rounded_rectangle((x, y, x + w, y + 54), 6, outline=C(INK, 0.6 if not done else 0.3), width=3)
        text(dr, (x + w / 2, y + 28), n, f, PAPER if on else INK, 1 if (on or not done) else 0.4, anchor="mm")
        x += w + gap

NOTES = [
 (S(13.4), S(17.7), 560, 1250, -3, "Znasz to? Słuchasz, a w głowie\njuż gotowa odpowiedź."),
 (S(39.0), S(42.3), 600, 665, 3, "Najtrudniej opróżnić filiżankę,\nkiedy ma się dużo doświadczenia."),
 (S(69.0), S(73.6), 560, 1250, 2, "Napisz w komentarzu, jakie\npytanie zadasz."),
]
def note_img(txt, rot):
    def mk():
        f = FI(48); fs = FS(42)
        lines = txt.split("\n"); w = max(tw(f, l) for l in lines) + 90; h = 58 * len(lines) + 110
        pad = 40
        im = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0)); dr = ImageDraw.Draw(im)
        dr.rectangle((pad + 8, pad + 12, pad + w + 8, pad + h + 12), fill=(0, 0, 0, 55))
        dr.rectangle((pad, pad, pad + w, pad + h), fill=(255, 238, 140, 255), outline=(200, 170, 60, 255), width=2)
        dr.polygon([(pad + w - 60, pad + h), (pad + w, pad + h - 60), (pad + w, pad + h)], fill=(232, 208, 106, 255))
        dr.rectangle((pad + w / 2 - 70, pad - 18, pad + w / 2 + 70, pad + 22), fill=(255, 255, 255, 170))
        for i, l in enumerate(lines): dr.text((pad + 45, pad + 40 + i * 58), l, font=f, fill=INK + (255,))
        dr.text((pad + w - 40, pad + h - 24), "— E.", font=fs, fill=RED + (255,), anchor="rs")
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
    x, y = 52, 1860
    dr.ellipse((x, y - 5, x + 10, y + 5), fill=C(RED, a))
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
    T = layer()
    if t >= COVER_END:
        notes(T, t); chapters(T, t); captions(T, t)
        ImageDraw.Draw(T).rectangle((0, 0, W * t / TOTAL, 8), fill=C(RED))
    signature(T, max(t, 2.0))
    img.alpha_composite(T)
    return img.convert("RGB")

if __name__ == "__main__":
    if sys.argv[1] == "cover":
        frame(0).save("Okladka - Pelna filizanka.jpg", quality=93)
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
