#!/usr/bin/env python3
"""CityPaws 广告 v4（基于用户 citypaws-ad-v21.mp4）：一镜到底的 App 展示片。
相比 v3 的改动（按用户反馈）：
  · 背景统一用用户的街景底图 promo/user/bg-street.webp（极慢平移，不再逐段换色）
  · 浮出的元素全部是从 App 页面直接抠出的透明 PNG（DOM 抠图，没有残留底色）
  · 手机和浮出元素都不加投影
  · 页面之间不再交叉淡化：同一台主手机在各段之间平滑移动/缩放，屏幕内容沿真实操作流程连续播放；
    浮出的元素先“收回”手机，再移动到下一段；副手机从主手机背后滑出、再收回
保留用户的片头（0–3.95s）、片尾（47.1s 起）、文案与配乐；片尾二维码换成公网地址。
用法：python3 promo/scripts/build_ad_v4.py
"""
import os, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import qrcode

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = os.path.join(ROOT, "promo", "video"); BD = os.path.join(V, "build_adv3")
CUT = os.path.join(ROOT, "promo", "video", "cutouts")
RAW = os.path.join(V, "screens", "app-flow-raw.mp4")
SRC = os.path.join(ROOT, "promo", "user", "citypaws-ad-v21.mp4")
OUT = os.path.join(V, "CityPaws_ad_v4_16x9.mp4")
URL = "https://citypaws-rho.vercel.app"
W, H, FPS = 1920, 1080, 30
FH = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w9.ttf")
FS = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w5.ttf")
FE = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
INK, SUBC, ACC = (51, 38, 28), (122, 96, 72), (184, 67, 47)
INTRO_END, OUTRO_START, TOTAL = 3.95, 47.10, 51.80
XF = 0.35                                               # 仅片头/片尾与中段之间的淡化
T = [3.95, 8.34, 12.91, 17.46, 22.04, 26.61, 31.19, 35.76, 40.33, 43.76, 47.10]   # 音乐小节点
TA, TB = 0.38, 0.32                                     # 段间移动：边界前 TA 秒开始，边界后 TB 秒结束

def eo(x, p=3):  x = min(1, max(0, x)); return 1 - (1 - x) ** p
def eio(x):      x = min(1, max(0, x)); return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2
def expo(x):     x = min(1, max(0, x)); return 1 if x >= 1 else 1 - 2 ** (-10 * x)
def lerp(a, b, k): return tuple(x + (y - x) * k for x, y in zip(a, b))

def paste(dst, src, x, y):
    x, y = int(round(x)), int(round(y)); w, h = src.size
    sx0, sy0 = max(0, -x), max(0, -y); sx1, sy1 = min(w, W - x), min(h, H - y)
    if sx1 <= sx0 or sy1 <= sy0: return
    dst.alpha_composite(src.crop((sx0, sy0, sx1, sy1)), (x + sx0, y + sy0))

def fade(im, a):
    if a >= 0.999: return im
    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0, a)))); return im

def persp(img, ang):
    if abs(ang) < 0.5: return img
    w, h = img.size; th = math.radians(ang); k = 0.16 * math.sin(th) / math.sin(math.radians(20))
    nw = int(w * math.cos(th)); dl, dr = -k * h / 2, k * h / 2
    pad = int(abs(k) * h / 2) + 2; oh = h + 2 * pad
    dst = [(0, pad + dl), (nw, pad - dr), (nw, pad + h + dr), (0, pad + h - dl)]
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    A, Bv = [], []
    for (X, Y), (x, y) in zip(dst, src):
        A.append([X, Y, 1, 0, 0, 0, -x * X, -x * Y]); Bv.append(x)
        A.append([0, 0, 0, X, Y, 1, -y * X, -y * Y]); Bv.append(y)
    c = np.linalg.solve(np.array(A, float), np.array(Bv, float))
    return img.transform((nw, oh), Image.PERSPECTIVE, tuple(c), Image.BICUBIC)

# ---------------- 手机（无投影） ----------------
SCW, SCH, BZ = 804, 1748, 30
def phone_shell():
    m = 14; w, h = SCW + 2 * BZ, SCH + 2 * BZ
    im = Image.new("RGBA", (w + 2 * m, h + 2 * m), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    for (x0, y0, x1, y1) in [(-5, 330, 3, 430), (-5, 470, 3, 620), (w - 3, 450, w + 5, 640)]:
        d.rounded_rectangle((m + x0, m + y0, m + x1, m + y1), 3, fill=(120, 110, 100, 255))
    d.rounded_rectangle((m, m, m + w, m + h), 124, fill=(170, 160, 150, 255))
    d.rounded_rectangle((m + 3, m + 3, m + w - 3, m + h - 3), 121, fill=(44, 39, 36, 255))
    d.rounded_rectangle((m + 6, m + 6, m + w - 6, m + h - 6), 118, outline=(96, 88, 82, 255), width=2)
    hole = Image.new("L", im.size, 0)
    ImageDraw.Draw(hole).rounded_rectangle((m + BZ, m + BZ, m + BZ + SCW, m + BZ + SCH), 96, fill=255)
    im.putalpha(Image.composite(Image.new("L", im.size, 0), im.getchannel("A"), hole))
    return im, hole.crop((m + BZ, m + BZ, m + BZ + SCW, m + BZ + SCH)), m + BZ

SHELL, SMASK, SOFF = phone_shell()
ISLAND = Image.new("RGBA", (232, 66), (0, 0, 0, 0)); ImageDraw.Draw(ISLAND).rounded_rectangle((0, 0, 231, 65), 33, fill=(14, 13, 12, 255))

def draw_phone(fr, screen, lay, alpha=1.0):
    """lay = (cx, cy, 高, 倾角)。返回屏幕在画面里的 (左, 上, 每屏幕像素对应画面像素)。"""
    cx, cy, h, ang = lay
    ph = SHELL.copy(); ph.paste(screen, (SOFF, SOFF), SMASK); ph.alpha_composite(ISLAND, ((ph.width - 232) // 2, SOFF + 26))
    s = h / ph.height; ph = ph.resize((max(2, int(ph.width * s)), max(2, int(h))), Image.LANCZOS)
    ph = persp(ph, ang)
    paste(fr, fade(ph, alpha), cx - ph.width / 2, cy - ph.height / 2)
    return cx - SHELL.width * s / 2 + SOFF * s, cy - h / 2 + SOFF * s, s

# ---------------- 录屏：按时间映射顺序读取 ----------------
class Reader:
    """顺序读取 RAW 的帧（60fps 取样），只能向前。"""
    def __init__(self, start):
        self.start = start
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", f"{start:.3f}", "-i", RAW, "-vf", "fps=60,setsar=1",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.i, self.cur = -1, None
    def at(self, rt):
        n = max(0, int(round((rt - self.start) * 60)))
        while self.i < n:
            b = self.p.stdout.read(SCW * SCH * 3)
            if len(b) < SCW * SCH * 3: break
            self.cur = Image.frombytes("RGB", (SCW, SCH), b); self.i += 1
        return self.cur
    def close(self): self.p.kill()

class Track:
    """屏幕时间轴：[(g0, g1, r0, r1)]。段与段不连续时，用 0.25s 从上一段最后一帧淡入新段。"""
    def __init__(self, segs):
        self.segs = segs; self.r = Reader(segs[0][2] - 0.05); self.frozen = None; self.k = 0
    def at(self, g):
        while self.k + 1 < len(self.segs) and g >= self.segs[self.k + 1][0]:
            self.frozen = self.r.at(self.segs[self.k][3]).copy(); self.k += 1
        g0, g1, r0, r1 = self.segs[self.k]
        rt = r0 + (r1 - r0) * min(1, max(0, (g - g0) / (g1 - g0)))
        cur = self.r.at(rt)
        if self.k > 0 and self.frozen is not None:
            pr1 = self.segs[self.k - 1][3]
            if abs(pr1 - r0) > 0.05 and g - g0 < 0.25:
                return Image.blend(self.frozen, cur, eio((g - g0) / 0.25))
        return cur

# 主手机屏幕：沿真实流程连续播放
MAIN = [
    (3.60, 8.20, 12.70, 17.25),     # 开场：Lucky 说想开冰室
    (8.20, 12.70, 23.20, 28.05),    # 地图 → 点地点 → 发现卡
    (12.70, 13.90, 28.05, 30.00),   # 开始导航
    (13.90, 17.30, 30.00, 45.50),   # 走路（加速）
    (17.30, 18.40, 45.50, 53.00),   # 到达 → 故事开场（加速）
    (18.40, 19.40, 53.00, 57.70),
    (19.40, 21.95, 57.70, 64.30),   # 故事卡
    (21.95, 26.50, 64.30, 70.60),   # 美食卡：正面 → 翻面
    (26.50, 31.10, 71.00, 75.00),   # 地图：地点解锁
    (31.10, 35.70, 79.25, 85.90),   # 拍照
    (35.70, 40.25, 86.10, 97.10),   # 写留言
    (40.25, 41.40, 103.30, 104.70), # 日记
    (41.40, 43.95, 110.40, 116.40),
]

# ---------------- 背景：用户街景底图，极慢平移 ----------------
_bgp = os.path.join(ROOT, "promo/user/bg-ad.png")             # 用户指定的底图；没有时用 bg-street.webp
_bg = Image.open(_bgp if os.path.exists(_bgp) else os.path.join(ROOT, "promo/user/bg-street.webp")).convert("RGB")
BGW = int(W * 1.04); BG = _bg.resize((BGW, int(BGW * _bg.height / _bg.width)), Image.LANCZOS).convert("RGBA")
def background(t):
    k = (t - INTRO_END) / (OUTRO_START - INTRO_END)
    x = (BGW - W) * (0.15 + 0.7 * k); y = (BG.height - H) * 0.5
    return BG.crop((int(x), int(y), int(x) + W, int(y) + H))

# ---------------- 文案 ----------------
def tracked(text, font, fill, track=5):
    w = int(sum(font.getlength(c) + track for c in text)); im = Image.new("RGBA", (w + 4, font.size + 12), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 0
    for c in text: d.text((x, 2), c, font=font, fill=fill); x += font.getlength(c) + track
    return im

class Copy:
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
        self.x, self.y, self.align = x, y, align
    def draw(self, fr, t, dur):
        out = eo((t - (dur - TA)) / (TA - 0.05))
        for k, (kind, im, yy) in enumerate(self.items):
            t0 = TB + 0.08 * k; p = (t - t0) / 0.7
            if p <= 0 or out >= 1: continue
            x = self.x - (im.width // 2 if self.align == "center" else 0); y = self.y + yy - int(24 * out)
            a = 1 - out
            if kind == "mask":
                off = int((1 - expo(p)) * im.height)
                if off < im.height: paste(fr, fade(im.crop((0, 0, im.width, im.height - off)), a), x, y + off)
            else:
                paste(fr, fade(im, eo(p) * a), x, y + int(14 * (1 - eo(p))))

COPY = [
    Copy("CITYPAWS  ·  WALK WITH LUCKY", ["陪 Lucky 找回老味道"], "它想开一家冰室，却忘了记忆里的味道", 960, 80, "center", 92),
    Copy("01   DISCOVER", ["走着走着，", "碰上了"], "路过一个老地方，Lucky 会叫住你", 1330, 360),
    Copy("02   NAVIGATE", ["那就，", "过去看看"], "跟着导航，几步就到", 190, 420),
    Copy("03   STORY", ["到了，", "想起一段往事"], "这里从前的样子，Lucky 记起来了", 190, 360),
    Copy("04   FOOD CARD", ["找回", "一种味道"], "Lucky 想起来了：是菠萝油！", 1390, 360),
    Copy("05   UNLOCK", ["这个地方，", "解锁了"], "点开它，就能去打卡合影", 1390, 380),
    Copy("06   PHOTO", ["和 Lucky", "合张影"], "它会站进你拍的照片里", 190, 360),
    Copy("07   NOTES", ["留一句话"], "写给下一个来这里的人", 190, 420),
    Copy("08   DIARY", ["自动生成", "漫步日记"], "去过哪里、拍了什么，都记着", 170, 360),
    Copy("09   COLLECTION", ["冰室的墙，慢慢贴满"], "找回的味道、去过的地方、Lucky 的新装扮", 960, 80, "center", 88),
]

# ---------------- 主手机布局（cx, cy, 高, 倾角） ----------------
BASE = 960
def lay_main(i, lt, d):
    if i == 0: return (960, 760, 900, 0)
    if i == 1: return (520, 560, BASE, 0)
    if i == 2: return (1360, 560, BASE, 0)
    if i == 3:                                           # 推近到故事卡，下一段直接从推近状态移走
        z = eio((lt - 1.5) / 1.8); return (1250, 560 + 330 * z, BASE + 520 * z, 0)
    if i == 4: return (540, 560, BASE, 0)
    if i == 5: return (640, 560, BASE, 0)
    if i == 6: return (1380, 560, BASE, 0)
    if i == 7: return (1000, 545, BASE, 0)
    if i == 8: return (1440, 560, BASE, 0)
    if i == 9: return (960, 800, 840, 0)

def scene_at(t):
    for i in range(10):
        if t < T[i + 1]: return i
    return 9

def main_layout(t):
    i = scene_at(t)
    if i < 9 and t >= T[i + 1] - TA:
        k = eio((t - (T[i + 1] - TA)) / (TA + TB))
        return lerp(lay_main(i, T[i + 1] - TA - T[i], T[i + 1] - T[i]), lay_main(i + 1, TB, T[i + 2] - T[i + 1]), k)
    if i > 0 and t < T[i] + TB:
        k = eio((t - (T[i] - TA)) / (TA + TB))
        return lerp(lay_main(i - 1, T[i] - TA - T[i - 1], T[i] - T[i - 1]), lay_main(i, TB, T[i + 1] - T[i]), k)
    return lay_main(i, t - T[i], T[i + 1] - T[i])

# ---------------- 抠图素材 ----------------
def cut(name): return Image.open(os.path.join(CUT, name + ".png")).convert("RGBA")
CUTS = {k: cut(k) for k in ["discover", "nav", "story", "photo", "diary"]}
BOX = {}                                                  # 元素在屏幕里的位置（CSS px，402x874）
import json
BOX.update(json.load(open(os.path.join(CUT, "boxes.json"))))
FRONT, BACK = cut("food_front"), cut("food_back")
PIN = Image.open(os.path.join(BD, "pop_pin.png")).convert("RGB")
WALLS = [Image.open(os.path.join(BD, f"wall_{k}.png")).convert("RGB") for k in ["5.0", "9.0", "13.0"]]

def css_to_frame(scr, box):
    x0, y0, s = scr; bx, by, bw, bh = box
    return x0 + bx * 2 * s, y0 + by * 2 * s, bw * 2 * s, bh * 2 * s

def pop(fr, img, scr, box, target, t, t_in, t_out, rot=0.0):
    """元素从屏幕里原位置浮起 → target=(cx,cy,宽)；t_out 起收回原位置。无投影。"""
    e = eo((t - t_in) / 0.75, 4) * (1 - eio((t - t_out) / 0.5))
    if e <= 0.002: return
    sx, sy, sw, sh = css_to_frame(scr, box)
    cx0, cy0 = sx + sw / 2, sy + sh / 2
    tcx, tcy, tw = target
    cx, cy, w = cx0 + (tcx - cx0) * e, cy0 + (tcy - cy0) * e, sw + (tw - sw) * e
    c = img.resize((max(2, int(w)), max(2, int(w * img.height / img.width))), Image.LANCZOS)
    if rot: c = c.rotate(rot * e, resample=Image.BICUBIC, expand=True)
    paste(fr, c, cx - c.width / 2, cy - c.height / 2)

# ---------------- 渲染一帧（中段） ----------------
class Mid:
    def __init__(self):
        self.main = Track(MAIN); self.b = None
    def b_at(self, t):                                    # 第二台手机：留言墙
        if self.b is None: self.b = Track([(35.7, 40.3, 98.0, 101.0)])
        return self.b.at(t)

    def frame(self, t):
        fr = background(t)
        i = scene_at(t); ml = main_layout(t); scr_img = self.main.at(t)
        # 开场：两侧手机，转场时收回主手机背后
        if t < T[1] + TB:
            k = eio((t - (T[1] - TA)) / (TA + TB)); rise = 160 * (1 - eo((t - T[0] - 0.1) / 0.8, 4))
            for (cx, ang, key) in [(500, 24, "36.0"), (1420, -24, "66.8")]:
                im = Image.open(os.path.join(BD, f"k_{key}.png")).convert("RGB") if not hasattr(self, "k" + key) else getattr(self, "k" + key)
                setattr(self, "k" + key, im)
                lay = lerp((cx, 800 + rise, 800, ang), (ml[0], ml[1], ml[2] * 0.92, 0), k)
                draw_phone(fr, im, lay, 1 - eio((k - 0.55) / 0.45))
        # 留言段：第二台手机从主手机背后滑出，再收回
        if T[7] - 0.1 <= t < T[8] + TB:
            k_in = eio((t - (T[7] + 0.15)) / 0.7); k_out = eio((t - (T[8] - TA)) / (TA + TB)); k = k_in * (1 - k_out)
            lay = lerp((ml[0], ml[1], ml[2] * 0.9, 0), (1500, 610, 880, 0), k)
            if k > 0.01: draw_phone(fr, self.b_at(t), lay, min(1, k * 3))
        # 收集墙：两侧手机从中间滑出
        if t >= T[9] - TA:
            k = eio((t - (T[9] + 0.05)) / 0.8)
            for (cx, wall) in [(560, WALLS[0]), (1360, WALLS[2])]:
                if k > 0.01: draw_phone(fr, wall, lerp((ml[0], ml[1], ml[2] * 0.9, 0), (cx, 840, 780, 0), k), min(1, k * 3))
        # 主手机（收集墙段：屏幕淡入冰室墙）
        if t >= T[9] - TA:
            scr_img = Image.blend(scr_img, WALLS[1], eio((t - (T[9] - TA)) / (TA + TB)))
        if t < T[0] + 0.9:                                  # 开场主手机上升
            ml = (ml[0], ml[1] + 160 * (1 - eo((t - T[0]) / 0.8, 4)), ml[2], ml[3])
        scr = draw_phone(fr, scr_img, ml)
        lt = t - T[i]; d = T[i + 1] - T[i]
        out = T[i + 1] - TA - 0.55                          # 元素在移动前收回
        if i == 1: pop(fr, CUTS["discover"], scr, BOX["discover"], (1000, 600, 560), t, T[i] + 2.0, out, rot=-3)
        if i == 2: pop(fr, CUTS["nav"], scr, BOX["nav"], (800, 250, 620), t, T[i] + 1.0, out, rot=-2)
        if i == 6: pop(fr, CUTS["photo"], scr, BOX["photo"], (880, 600, 560), t, T[i] + 1.9, out, rot=4)
        if i == 8: pop(fr, CUTS["diary"], scr, BOX["diary"], (900, 560, 480), t, T[i] + 1.4, out, rot=-3)
        if i == 4:                                          # 美食卡：浮出 → 翻面（与屏幕里翻面同步）→ 收回
            p = (t - (T[i] + 2.25)) / 0.6
            card = FRONT if p < 0.5 else BACK
            sx = abs(math.cos(math.pi * min(1, max(0, p)))) if 0 < p < 1 else 1
            img = card.resize((max(2, int(card.width * sx)), card.height), Image.LANCZOS) if sx < 1 else card
            bx, by, bw, bh = BOX["food"]
            pop(fr, img, scr, (bx + bw * (1 - sx) / 2, by, bw * max(sx, 0.02), bh), (1010, 560, 520 * max(sx, 0.02)), t, T[i] + 0.9, out, rot=-3)
        if i == 5:                                          # 放大镜：解锁的地点
            p = eo((lt - 1.0) / 0.7, 4) * (1 - eio((t - out) / 0.5))
            if p > 0.01:
                px, py = scr[0] + 410 * scr[2], scr[1] + 740 * scr[2]
                R = int(230 * p); lx, ly = 1080, 520
                lens = PIN.resize((int(380 * 1.25), int(440 * 1.25)), Image.LANCZOS)
                if R > 4:
                    lens = lens.crop(((lens.width - 2 * R) // 2, (lens.height - 2 * R) // 2, (lens.width + 2 * R) // 2, (lens.height + 2 * R) // 2))
                    dd = ImageDraw.Draw(fr)
                    dd.line((px, py, px + (lx - R - px) * p, py + (ly - py) * p), fill=INK + (200,), width=3)
                    dd.ellipse((px - 9, py - 9, px + 9, py + 9), outline=INK + (230,), width=3)
                    m = Image.new("L", lens.size, 0); ImageDraw.Draw(m).ellipse((0, 0, lens.width - 1, lens.height - 1), fill=255)
                    L = lens.convert("RGBA"); L.putalpha(m); paste(fr, L, lx - R, ly - R)
                    ImageDraw.Draw(fr).ellipse((lx - R, ly - R, lx + R, ly + R), outline=(255, 252, 245, 255), width=10)
        # 文案：当前段 + 上一段的淡出
        COPY[i].draw(fr, lt, d)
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

def main(t_from=0.0, t_to=TOTAL, out=OUT):
    QR = new_qr(); QB = (1709, 832, 1845, 968)
    w = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-ss", f"{t_from}", "-i", SRC, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p",
                          "-c:a", "aac", "-b:a", "192k", "-t", f"{t_to - t_from}", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    intro = src_frames(0, INTRO_END + XF); outro = src_frames(OUTRO_START - XF, TOTAL)
    final = list(src_frames(TOTAL - 0.4, TOTAL))[-1].crop(QB).convert("L"); fdark = 255 - np.array(final, np.float32)
    mid = Mid(); li = lo = None
    for n in range(int(round(TOTAL * FPS))):
        t = n / FPS
        if t < INTRO_END + XF: li = next(intro, li)
        if t >= OUTRO_START - XF: lo = next(outro, lo)
        if t < t_from - 1e-6 and not (T[0] - 0.4 < t < OUTRO_START + 0.1): continue
        if t >= t_to: break
        base = None
        if T[0] - 0.4 <= t < OUTRO_START + 0.1: base = mid.frame(max(t, T[0] - 0.35))
        if t < t_from - 1e-6: continue
        if t < INTRO_END + XF:
            a = eo((t - INTRO_END) / XF, 2) if t > INTRO_END else 0
            img = li.convert("RGBA") if base is None or a <= 0 else Image.blend(li.convert("RGBA"), base, a)
        elif t >= OUTRO_START - XF:
            o = lo.copy(); cur = 255 - np.array(o.crop(QB).convert("L"), np.float32)
            k = float(np.clip(cur.std() / (fdark.std() + 1e-3), 0, 1))
            if k > 0.02: o.paste(Image.blend(o.crop(QB), QR, k), QB[:2])
            a = eo((t - (OUTRO_START - XF)) / XF, 2)
            img = o.convert("RGBA") if base is None or a >= 1 else Image.blend(base, o.convert("RGBA"), a)
        else:
            img = base
        w.stdin.write(img.convert("RGB").tobytes())
        if n % 150 == 0: print(f"{t:.1f}s", flush=True)
    w.stdin.close(); w.wait(); print(out)

if __name__ == "__main__":
    import sys
    if len(sys.argv) > 2: main(float(sys.argv[1]), float(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else OUT)
    else: main()
