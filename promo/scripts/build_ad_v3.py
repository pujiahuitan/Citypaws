#!/usr/bin/env python3
"""CityPaws 广告 v3：在用户的 citypaws-ad-v21.mp4 基础上做「App 展示片」质感。
保留用户的：片头（0–3.95s）、文案、片尾（47.1s 起）、配乐；中间全部重做：
  · 拟真手机（金属边框、灵动岛、柔和投影），可做 3D 倾斜、多机位排布、镜头推近
  · App 关键元素（发现卡、导航条、故事卡、美食卡、合照、日记）从屏幕里“浮出来”
  · 标题逐行遮罩上滑出现，英文章节小标，按章节换底色 + 纸张颗粒
  · 每一段卡在音乐小节点上切换（约 2.28s 一小节）
  · 片尾二维码换成公网地址（原片二维码是局域网 10.11.167.70）
用法：python3 promo/scripts/build_ad_v3.py
"""
import os, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import qrcode

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = os.path.join(ROOT, "promo", "video"); BD = os.path.join(V, "build_adv3")
RAW = os.path.join(V, "screens", "app-flow-raw.mp4")
SRC = os.path.join(ROOT, "promo", "user", "citypaws-ad-v21.mp4")
OUT = os.path.join(V, "CityPaws_ad_v3_16x9.mp4")
URL = "https://citypaws-rho.vercel.app"
W, H, FPS = 1920, 1080, 30
FH = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w9.ttf")
FS = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w5.ttf")
FE = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
INK, SUBC, ACC = (51, 38, 28), (122, 96, 72), (184, 67, 47)
CREAM = np.array([246, 239, 227], np.float32)
INTRO_END, OUTRO_START, TOTAL = 3.95, 47.10, 51.80
XF = 0.30                                              # 段落交叉淡化

# ---------------- 小工具 ----------------
def eo(x, p=3):  x = min(1, max(0, x)); return 1 - (1 - x) ** p
def eio(x):      x = min(1, max(0, x)); return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2
def expo(x):     x = min(1, max(0, x)); return 1 if x >= 1 else 1 - 2 ** (-10 * x)

def paste(dst, src, x, y):
    """带裁切的 alpha 贴图（允许负坐标、越界）。"""
    x, y = int(round(x)), int(round(y)); w, h = src.size
    sx0, sy0 = max(0, -x), max(0, -y); sx1, sy1 = min(w, W - x), min(h, H - y)
    if sx1 <= sx0 or sy1 <= sy0: return
    dst.alpha_composite(src.crop((sx0, sy0, sx1, sy1)), (x + sx0, y + sy0))

def fade(im, a):
    if a >= 1: return im
    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * a))); return im

def rounded(im, r):
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, fill=255)
    out = im.convert("RGBA"); out.putalpha(Image.composite(out.getchannel("A"), m, m) if im.mode == "RGBA" else m); return out

def shadow_of(img, blur=26, alpha=0.32, k=4):
    a = img.getchannel("A").resize((max(1, img.width // k), max(1, img.height // k)), Image.BILINEAR).filter(ImageFilter.GaussianBlur(blur / k))
    a = a.resize(img.size, Image.BILINEAR).point(lambda v: int(v * alpha))
    s = Image.new("RGBA", img.size, (58, 40, 26, 0)); s.putalpha(a); return s

def persp(img, ang):
    """绕竖轴旋转 ang 度的透视（近似）：一侧边变高，宽度按 cos 缩短。"""
    if abs(ang) < 0.5: return img
    w, h = img.size; th = math.radians(ang); k = 0.16 * math.sin(th) / math.sin(math.radians(20))
    nw = int(w * math.cos(th)); dl, dr = (-k * h / 2, k * h / 2) if ang > 0 else (-k * h / 2, k * h / 2)
    pad = int(abs(k) * h / 2) + 2; oh = h + 2 * pad
    dst = [(0, pad + dl), (nw, pad - dr), (nw, pad + h + dr), (0, pad + h - dl)]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    A = []; Bv = []
    for (X, Y), (x, y) in zip(dst, src):
        A.append([X, Y, 1, 0, 0, 0, -x * X, -x * Y]); Bv.append(x)
        A.append([0, 0, 0, X, Y, 1, -y * X, -y * Y]); Bv.append(y)
    c = np.linalg.solve(np.array(A, float), np.array(Bv, float))
    return img.transform((nw, oh), Image.PERSPECTIVE, tuple(c), Image.BICUBIC)

# ---------------- 手机 ----------------
SCW, SCH, BZ = 804, 1748, 30
def phone_shell():
    m = 14; w, h = SCW + 2 * BZ, SCH + 2 * BZ
    im = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1) in [(-5, 330, 3, 430), (-5, 470, 3, 620), (w - 3, 450, w + 5, 640)]:   # 侧键
        d.rounded_rectangle((m + x0, m + y0, m + x1, m + y1), 3, fill=(120, 110, 100, 255))
    d.rounded_rectangle((m, m, m + w, m + h), 124, fill=(170, 160, 150, 255))                 # 钛金属外缘
    d.rounded_rectangle((m + 3, m + 3, m + w - 3, m + h - 3), 121, fill=(44, 39, 36, 255))
    d.rounded_rectangle((m + 6, m + 6, m + w - 6, m + h - 6), 118, outline=(96, 88, 82, 255), width=2)
    hole = Image.new("L", im.size, 0)
    ImageDraw.Draw(hole).rounded_rectangle((m + BZ, m + BZ, m + BZ + SCW, m + BZ + SCH), 96, fill=255)
    im.putalpha(Image.composite(Image.new("L", im.size, 0), im.getchannel("A"), hole))
    smask = hole.crop((m + BZ, m + BZ, m + BZ + SCW, m + BZ + SCH))
    return im, smask, m + BZ

SHELL, SMASK, SOFF = phone_shell()
ISLAND = Image.new("RGBA", (232, 66), (0, 0, 0, 0)); ImageDraw.Draw(ISLAND).rounded_rectangle((0, 0, 231, 65), 33, fill=(14, 13, 12, 255))

def phone(screen, height, ang=0.0):
    """screen: 804x1748 RGB → 手机 RGBA（高 height），可透视。"""
    ph = SHELL.copy(); ph.paste(screen, (SOFF, SOFF), SMASK); ph.alpha_composite(ISLAND, ((ph.width - 232) // 2, SOFF + 26))
    s = height / ph.height; ph = ph.resize((int(ph.width * s), int(height)), Image.LANCZOS)
    return persp(ph, ang), s

def screen_rect(ph_img, s, x, y):
    """手机图层左上角 (x,y)，返回屏幕区在画面里的位置（无透视时）。"""
    return x + SOFF * s, y + SOFF * s, s

# ---------------- 录屏读取 ----------------
class Clip:
    def __init__(self, segs, dur):
        fl, ins = [], []
        for i, (a, b, sp) in enumerate(segs):
            fl.append(f"[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{sp},fps={FPS},setsar=1[p{i}]"); ins.append(f"[p{i}]")
        fl.append("".join(ins) + f"concat=n={len(segs)}:v=1:a=0,tpad=stop_mode=clone:stop_duration=10,trim=0:{dur + 1:.3f}[o]")
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", RAW, "-filter_complex", ";".join(fl), "-map", "[o]",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.i, self.cur = -1, None
    def at(self, t):
        n = max(0, int(t * FPS))
        while self.i < n:
            buf = self.p.stdout.read(SCW * SCH * 3)
            if len(buf) < SCW * SCH * 3: break
            self.cur = Image.frombytes("RGB", (SCW, SCH), buf); self.i += 1
        return self.cur
    def close(self): self.p.kill()

def still(name): return Image.open(os.path.join(BD, name)).convert("RGB")

# ---------------- 背景 / 文字 ----------------
rng = np.random.default_rng(7)
GRAIN = (rng.normal(0, 1, (H, W)) * 5).astype(np.float32)[..., None]
_st = Image.open(os.path.join(ROOT, "promo/user/bg-street.webp")).convert("L").resize((W, H), Image.LANCZOS)
STREET = np.array(_st, np.float32)[..., None] / 255

def background(accent, pos):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    g = np.exp(-(((xx - pos[0]) / 760) ** 2 + ((yy - pos[1]) / 560) ** 2))[..., None]
    out = CREAM * (1 - 0.85 * g) + np.array(accent, np.float32) * 0.85 * g
    fade_line = np.linspace(0.0, 0.22, H, dtype=np.float32)[:, None, None]         # 底部淡淡的手绘街景
    out = out * (1 - fade_line) + out * (0.62 + 0.38 * STREET) * fade_line
    out += GRAIN
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).convert("RGBA")

def tracked(text, font, fill, track=5):
    w = int(sum(font.getlength(c) + track for c in text)); im = Image.new("RGBA", (w + 4, font.size + 12), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 0
    for c in text: d.text((x, 2), c, font=font, fill=fill); x += font.getlength(c) + track
    return im

class Copy:
    """章节小标 + 标题（逐行遮罩上滑）+ 说明（淡入）。"""
    def __init__(self, eyebrow, lines, sub, x, y, align="left", size=96):
        fh, fs, fe = ImageFont.truetype(FH, size), ImageFont.truetype(FS, 36), ImageFont.truetype(FE, 22)
        self.items = []
        eb = tracked(eyebrow, fe, ACC + (255,))
        bar = Image.new("RGBA", (eb.width + 64, eb.height), (0, 0, 0, 0)); ImageDraw.Draw(bar).line((0, eb.height // 2, 44, eb.height // 2), fill=ACC + (255,), width=3)
        bar.alpha_composite(eb, (64, 0)); self.items.append(("fade", bar, 0))
        yy = 58
        for s in lines:
            w = int(fh.getlength(s)) + 12; im = Image.new("RGBA", (w, int(size * 1.28)), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((4, int(size * 0.08)), s, font=fh, fill=INK + (255,)); self.items.append(("mask", im, yy)); yy += int(size * 1.2)
        sb = Image.new("RGBA", (int(fs.getlength(sub)) + 10, 56), (0, 0, 0, 0)); ImageDraw.Draw(sb).text((2, 6), sub, font=fs, fill=SUBC + (255,))
        self.items.append(("fade", sb, yy + 18))
        self.h = yy + 18 + 56; self.x, self.y, self.align = x, y, align
    def draw(self, fr, t, dur):
        out = eo((t - (dur - 0.35)) / 0.3)
        for k, (kind, im, yy) in enumerate(self.items):
            t0 = 0.25 + 0.1 * k; p = (t - t0) / 0.7
            if p <= 0: continue
            x = self.x - (im.width // 2 if self.align == "center" else 0); y = self.y + yy - int(30 * out)
            a = 1 - out
            if kind == "mask":
                off = int((1 - expo(p)) * im.height)
                if off < im.height: paste(fr, fade(im.crop((0, 0, im.width, im.height - off)), a), x, y + off)
            else:
                paste(fr, fade(im, eo(p) * a), x, y + int(14 * (1 - eo(p))))

# ---------------- 场景 ----------------
class Scene:
    def __init__(self, t0, t1, accent, pos, copy):
        self.t0, self.t1, self.d = t0, t1, t1 - t0; self.bg = background(accent, pos); self.copy = copy; self.clips = {}
    def clip(self, k, segs):
        if k not in self.clips: self.clips[k] = Clip(segs, self.d + XF)
        return self.clips[k]
    def close(self):
        for c in self.clips.values(): c.close()
        self.clips = {}

def put_phone(fr, scr, cx, cy, height, ang=0.0, rise=0.0, alpha=1.0):
    ph, s = phone(scr, height, ang)
    x, y = cx - ph.width / 2, cy - ph.height / 2 + rise
    sh = shadow_of(ph, 40, 0.30); paste(fr, fade(sh, alpha), x + 18, y + 34)
    paste(fr, fade(ph, alpha), x, y)
    return x, y, s, ph

def pop(fr, img, src_box, target, t, t0, dur=0.75, rot=0.0, scale_to=1.0, radius=22):
    """元素从屏幕上的位置浮起，飞到 target=(cx,cy,宽)。src_box: 画面坐标 (x0,y0,x1,y1)。"""
    p = (t - t0) / dur
    if p <= 0: return
    e = eo(p, 4)
    sx0, sy0, sx1, sy1 = src_box; scx, scy, sw = (sx0 + sx1) / 2, (sy0 + sy1) / 2, sx1 - sx0
    tcx, tcy, tw = target
    cx, cy, w = scx + (tcx - scx) * e, scy + (tcy - scy) * e, sw + (tw - sw) * e
    im = rounded(img, radius) if img.mode != "RGBA" else img
    h = w * im.height / im.width
    c = im.resize((max(2, int(w)), max(2, int(h))), Image.LANCZOS)
    if rot: c = c.rotate(rot * e, resample=Image.BICUBIC, expand=True)
    sh = shadow_of(c, 30 + 30 * e, 0.18 + 0.2 * e)
    paste(fr, sh, cx - c.width / 2 + 10 + 20 * e, cy - c.height / 2 + 18 + 36 * e)
    paste(fr, c, cx - c.width / 2, cy - c.height / 2)

def build_scenes():
    T = [3.95, 8.34, 12.91, 17.46, 22.04, 26.61, 31.19, 35.76, 40.33, 43.76, 47.10]
    S = []
    # S1 主视觉：三台手机，中间 Lucky 开场，两侧倾斜
    S.append(Scene(T[0], T[1], (240, 222, 190), (960, 760),
                   Copy("CITYPAWS  ·  WALK WITH LUCKY", ["陪 Lucky 找回老味道"], "它想开一家冰室，却忘了记忆里的味道", 960, 92, "center", 92)))
    S.append(Scene(T[1], T[2], (214, 226, 205), (560, 560),
                   Copy("01   DISCOVER", ["走着走着，", "碰上了"], "路过一个老地方，Lucky 会叫住你", 1300, 360)))
    S.append(Scene(T[2], T[3], (205, 222, 214), (1350, 540),
                   Copy("02   NAVIGATE", ["那就，", "过去看看"], "跟着导航，几步就到", 190, 420)))
    S.append(Scene(T[3], T[4], (236, 214, 192), (1250, 520),
                   Copy("03   STORY", ["到了，", "想起一段往事"], "这里从前的样子，Lucky 记起来了", 190, 360)))
    S.append(Scene(T[4], T[5], (244, 220, 168), (880, 560),
                   Copy("04   FOOD CARD", ["找回", "一种味道"], "Lucky 想起来了：是菠萝油！", 1390, 360)))
    S.append(Scene(T[5], T[6], (214, 226, 205), (700, 560),
                   Copy("05   UNLOCK", ["这个地方，", "解锁了"], "点开它，就能去打卡合影", 1390, 380)))
    S.append(Scene(T[6], T[7], (238, 206, 190), (1300, 540),
                   Copy("06   PHOTO", ["和 Lucky", "合张影"], "它会站进你拍的照片里", 190, 360)))
    S.append(Scene(T[7], T[8], (232, 220, 200), (1220, 560),
                   Copy("07   NOTES", ["留一句话"], "写给下一个来这里的人", 190, 420)))
    S.append(Scene(T[8], T[9], (220, 228, 214), (1100, 560),
                   Copy("08   DIARY", ["自动生成", "漫步日记"], "去过哪里、拍了什么，都记着", 170, 360)))
    S.append(Scene(T[9], T[10], (240, 222, 190), (960, 760),
                   Copy("09   COLLECTION", ["冰室的墙，慢慢贴满"], "找回的味道、去过的地方、Lucky 的新装扮", 960, 92, "center", 88)))
    return S

FRONT = Image.open(os.path.join(ROOT, "assets/food/cards/pineapple-front.png")).convert("RGBA")
BACK = Image.open(os.path.join(ROOT, "assets/food/cards/pineapple-back.png")).convert("RGBA").resize(FRONT.size, Image.LANCZOS)
POPS = {k: Image.open(os.path.join(BD, f"pop_{k}.png")).convert("RGB") for k in ["discover", "story", "photo", "diary", "nav", "pin"]}
ST = {k: still(f"k_{k}.png") for k in ["36.0", "66.8", "73.5"]}
WALLS = [still(f"wall_{k}.png") for k in ["5.0", "9.0", "13.0"]]

def sbox(x, y, s, box):
    """屏幕坐标 box（804x1748 内）→ 画面坐标（手机无透视时）。"""
    return (x + (SOFF + box[0]) * s, y + (SOFF + box[1]) * s, x + (SOFF + box[2]) * s, y + (SOFF + box[3]) * s)

def render(i, sc, t):
    fr = sc.bg.copy(); d = sc.d
    rise = lambda t0: 160 * (1 - eo((t - t0) / 0.8, 4))
    if i == 0:
        c = sc.clip("c", [(13.0, 17.6, 1.0)])
        for k, (cx, ang, scr, h, dl) in enumerate([(500, 24, ST["36.0"], 800, 0.15), (1420, -24, ST["66.8"], 800, 0.15), (960, 0, c.at(t), 900, 0.0)]):
            put_phone(fr, scr, cx, 790 + (50 if k < 2 else 0), h, ang, rise(dl))
    elif i == 1:
        c = sc.clip("c", [(23.0, 24.3, 1.0), (25.3, 28.8, 1.0)])
        x, y, s, ph = put_phone(fr, c.at(t), 500, 560, 960, 0, rise(0))
        pop(fr, POPS["discover"], sbox(x, y, s, (71, 511, 734, 1213)), (930, 600, 540), t, 1.9, rot=-3)
    elif i == 2:
        c = sc.clip("c", [(30.5, 47.5, 3.8)])
        x, y, s, ph = put_phone(fr, c.at(t), 1360, 560, 960, 0, rise(0))
        pop(fr, POPS["nav"], sbox(x, y, s, (38, 18, 768, 194)), (840, 230 + 6 * math.sin(t * 2), 560), t, 0.9, rot=-2)
    elif i == 3:
        c = sc.clip("c", [(48.5, 50.3, 1.0), (59.0, 63.8, 1.75)])
        z = eio((t - 1.4) / 2.6)                       # 镜头推近到故事卡
        put_phone(fr, c.at(t), 1250, 560 + 330 * z, 960 + 520 * z, 0, rise(0))
    elif i == 4:
        c = sc.clip("c", [(64.9, 67.6, 1.0)])
        x, y, s, ph = put_phone(fr, c.at(t), 520, 560, 960, 0, rise(0))
        p = (t - 2.9) / 0.6                            # 翻面
        card = FRONT if p < 0.5 else BACK
        sx = abs(math.cos(math.pi * min(1, max(0, p)))) if 0 < p < 1 else 1
        img = card.resize((max(2, int(card.width * sx)), card.height), Image.LANCZOS) if sx < 1 else card
        tgt = (1000, 560, 520 * max(sx, 0.02))
        if t >= 1.1: pop(fr, img, sbox(x, y, s, (55 + (681 - 681 * sx) / 2, 375, 736 - (681 - 681 * sx) / 2, 1186)), tgt, t, 1.1, rot=-3, radius=0)
    elif i == 5:
        c = sc.clip("c", [(72.0, 75.2, 0.7)])
        x, y, s, ph = put_phone(fr, c.at(t), 640, 560, 960, 0, rise(0))
        p = eo((t - 1.0) / 0.7, 4)
        if p > 0:                                      # 放大镜：解锁的地点
            px, py = x + (SOFF + 410) * s, y + (SOFF + 740) * s
            R = int(230 * p); lx, ly = 1060, 520
            lens = POPS["pin"].resize((int(380 * 1.25), int(440 * 1.25)), Image.LANCZOS)
            lens = lens.crop(((lens.width - 2 * R) // 2, (lens.height - 2 * R) // 2, (lens.width + 2 * R) // 2, (lens.height + 2 * R) // 2)) if R > 4 else None
            dd = ImageDraw.Draw(fr)
            dd.line((px, py, px + (lx - R - px) * p, py + (ly - py) * p), fill=INK + (200,), width=3)
            dd.ellipse((px - 9, py - 9, px + 9, py + 9), outline=INK + (230,), width=3)
            if lens:
                m = Image.new("L", lens.size, 0); ImageDraw.Draw(m).ellipse((0, 0, lens.width - 1, lens.height - 1), fill=255)
                L = lens.convert("RGBA"); L.putalpha(m)
                paste(fr, shadow_of(L, 40, 0.35), lx - R + 14, ly - R + 30); paste(fr, L, lx - R, ly - R)
                ImageDraw.Draw(fr).ellipse((lx - R, ly - R, lx + R, ly + R), outline=(255, 252, 245, 255), width=10)
    elif i == 6:
        c = sc.clip("c", [(79.0, 85.0, 1.32)])
        x, y, s, ph = put_phone(fr, c.at(t), 1380, 560, 960, 0, rise(0))
        pop(fr, POPS["photo"], sbox(x, y, s, (52, 368, 758, 1168)), (900, 600, 560), t, 2.5, rot=4)
    elif i == 7:
        a = sc.clip("a", [(86.0, 97.0, 2.4)]); b = sc.clip("b", [(98.0, 101.0, 0.66)])
        put_phone(fr, b.at(t), 1480, 620 - 30 * t / d, 880, 0, rise(0.15))
        put_phone(fr, a.at(t), 1000, 540 + 20 * t / d, 960, 0, rise(0))
    elif i == 8:
        c = sc.clip("c", [(103.3, 104.8, 1.0), (110.5, 116.5, 3.0)])
        x, y, s, ph = put_phone(fr, c.at(t), 1440, 560, 960, 0, rise(0))
        if t >= 1.7: pop(fr, POPS["diary"], sbox(x, y, s, (26, 298, 782, 1402)), (930, 560, 470), t, 1.9, rot=-3)
    elif i == 9:
        for k, (cx, scr) in enumerate([(560, WALLS[0]), (960, WALLS[1]), (1360, WALLS[2])]):
            put_phone(fr, scr, cx, 800 + (0 if k == 1 else 40), 840 if k == 1 else 780, 0, rise(0.1 * k))
    sc.copy.draw(fr, t, d)
    # 轻微镜头推近（整段 1.0 → 1.025）
    z = 1 + 0.025 * eio(t / d)
    if z > 1.001:
        cw, ch = W / z, H / z; fr = fr.crop(((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2)).resize((W, H), Image.BILINEAR)
    return fr

# ---------------- 片头片尾：用户原片 ----------------
def src_frames(t0, t1):
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(t0), "-i", SRC, "-t", f"{t1 - t0 + 0.5}", "-vf", f"fps={FPS},scale={W}:{H}",
                         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        yield Image.frombytes("RGB", (W, H), b)

def new_qr():
    q = qrcode.QRCode(border=1, box_size=10); q.add_data(URL); q.make(fit=True)
    return q.make_image(fill_color=(40, 32, 26), back_color=(255, 255, 255)).convert("RGB").resize((136, 136), Image.NEAREST)

def main():
    QR = new_qr(); QB = (1709, 832, 1845, 968)
    ref = None
    w = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-ss", "0", "-i", SRC, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-t", f"{TOTAL}", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    N = int(round(TOTAL * FPS)); intro = src_frames(0, INTRO_END + XF); outro = src_frames(OUTRO_START - XF, TOTAL)
    scenes = build_scenes(); last_in = None; last_out = None
    # 片尾最后一帧作二维码透明度参照
    final = list(src_frames(TOTAL - 0.4, TOTAL))[-1].crop(QB).convert("L")
    fdark = 255 - np.array(final, np.float32)
    for n in range(N):
        t = n / FPS; layers = []
        if t < INTRO_END + XF:
            last_in = next(intro, last_in); layers.append((last_in.convert("RGBA"), 1 - eo((t - INTRO_END) / XF, 2) if t > INTRO_END else 1))
        for i, sc in enumerate(scenes):
            if sc.t0 - XF <= t < sc.t1 + XF and not (i == 0 and t < sc.t0) :
                lt = t - sc.t0
                if lt < -1e-6 and i > 0: continue
                a = eo((t - sc.t0) / XF, 2) if i == 0 else 1.0
                layers.append((render(i, sc, max(0, lt)), a))
            if t >= sc.t1 + XF and sc.clips: sc.close()
        if t >= OUTRO_START - XF:
            last_out = next(outro, last_out)
            o = last_out.copy()
            cur = 255 - np.array(o.crop(QB).convert("L"), np.float32)          # 原二维码出现程度 → 新二维码同样淡入
            k = float(np.clip((cur.std() / (fdark.std() + 1e-3)), 0, 1))
            if k > 0.02: o.paste(Image.blend(o.crop(QB), QR, k), QB[:2])
            layers.append((o.convert("RGBA"), eo((t - (OUTRO_START - XF)) / XF, 2)))
        base = layers[0][0]
        for im, a in layers[1:]:
            base = Image.blend(base, im, a) if a < 1 else im
        w.stdin.write(base.convert("RGB").tobytes())
        if n % 150 == 0: print(f"{t:.1f}s", flush=True)
    w.stdin.close(); w.wait(); print(OUT)

if __name__ == "__main__":
    main()
