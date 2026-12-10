#!/usr/bin/env python3
"""CityPaws 广告 v5：按 promo/AD_VIDEO_RULES.md 重做（先读那份规则）。
要点：
  · 第一幕只有 Lucky 打招呼的一台手机
  · 每段：手机先 → 元素浮出 → 手机/元素让位 → 文字最后进场；构图紧凑
  · 交互：手指点击（轻按 + 涟漪）驱动界面切换；发现卡点「喵，出發」→ 渐变成导航条 → 落回手机
  · 美食卡：点击翻面；屏幕里的卡背面用干净图盖住（录屏里有文字重影）
  · 解锁：推近手机 → 点开 → 滚动浏览留言板 → 点「去拍照打卡」
  · 合影：拍摄地原图做背景（模糊暖调）、快门闪白；照片单独拉近，手机退场；照片再“贴进”留言卡
  · 日记：点「结束今天」「结束并生成」；收集墙：切换图鉴页签，两侧浮出已收集/待收集的味道
  · 无阴影；无背景音乐（输出无声）
用法：python3 promo/scripts/build_ad_v5.py [起 止]   # 可只渲染一段做检查
"""
import os, sys, subprocess, math, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import qrcode

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = os.path.join(ROOT, "promo", "video"); BD = os.path.join(V, "build_adv3"); CUT = os.path.join(V, "cutouts")
RAW = os.path.join(V, "screens", "app-flow-raw.mp4"); WALLV = os.path.join(V, "screens", "app-flow-wall-polyu.mp4")
SRC = os.path.join(ROOT, "promo", "user", "citypaws-ad-v21.mp4")
OUT = os.path.join(V, "CityPaws_ad_v5_16x9.mp4")
URL = "https://citypaws-rho.vercel.app"
FOODS = "/tmp/claude-0/s/540168088166/site/assets/food"
if not os.path.isdir(FOODS): FOODS = os.path.join(ROOT, "assets", "food")
W, H, FPS = 1920, 1080, 30
FH = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w9.ttf")
FS = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w5.ttf")
FE = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
INK, SUBC, ACC = (51, 38, 28), (122, 96, 72), (184, 67, 47)
INTRO_END = 3.95                     # 用户片头 0–3.95
MID_END = 63.0                       # 中段结束（设计时间），接用户片尾（原片 47.1–51.8）
SRC_OUTRO = (47.10, 51.80)
# 文字停留太短的地方放慢（设计时间 d0–d1 拉长到 g_len 秒）
WARPS = [(13.95, 14.55, 2.0), (23.4, 24.6, 2.2), (55.5, 56.3, 1.9)]
def d_of_g(g):
    shift = 0.0
    for d0, d1, gl in WARPS:
        g0 = d0 + shift
        if g < g0: return g - shift
        if g < g0 + gl: return d0 + (g - g0) * (d1 - d0) / gl
        shift += gl - (d1 - d0)
    return g - shift
MID_END_G = MID_END + sum(gl - (d1 - d0) for d0, d1, gl in WARPS)
TOTAL = MID_END_G + (SRC_OUTRO[1] - SRC_OUTRO[0])
XF = 0.4

def eo(x, p=3):  x = min(1, max(0, x)); return 1 - (1 - x) ** p
def eio(x):      x = min(1, max(0, x)); return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2
def expo(x):     x = min(1, max(0, x)); return 1 if x >= 1 else 1 - 2 ** (-10 * x)
def lerp(a, b, k): return tuple(x + (y - x) * k for x, y in zip(a, b))

def keys_at(keys, t, ease=eio):
    """keys: [(t, (值…))]，相邻关键帧之间缓动插值，两端保持。"""
    if t <= keys[0][0]: return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t < t1: return lerp(a, b, ease((t - t0) / (t1 - t0))) if t1 > t0 else b
    return keys[-1][1]

def paste(dst, src, x, y):
    x, y = int(round(x)), int(round(y)); w, h = src.size
    sx0, sy0 = max(0, -x), max(0, -y); sx1, sy1 = min(w, W - x), min(h, H - y)
    if sx1 <= sx0 or sy1 <= sy0: return
    dst.alpha_composite(src.crop((sx0, sy0, sx1, sy1)), (x + sx0, y + sy0))

def fade(im, a):
    if a >= 0.999: return im
    im = im.copy(); im.putalpha(im.getchannel("A").point(lambda v: int(v * max(0.0, a)))); return im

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

def scr_geom(lay):
    cx, cy, h = lay[:3]; s = h / SHELL.height
    return cx - SHELL.width * s / 2 + SOFF * s, cy - h / 2 + SOFF * s, s

def draw_phone(fr, screen, lay, alpha=1.0):
    cx, cy, h = lay[:3]
    if alpha <= 0.01: return scr_geom(lay)
    s = h / SHELL.height
    x0, y0 = cx - SHELL.width * s / 2, cy - h / 2
    # 只缩放画面内可见的部分（推近时手机很大）
    ph = SHELL.copy(); ph.paste(screen, (SOFF, SOFF), SMASK); ph.alpha_composite(ISLAND, ((ph.width - 232) // 2, SOFF + 26))
    vx0, vy0 = max(0, int((-x0) / s) - 2), max(0, int((-y0) / s) - 2)
    vx1, vy1 = min(ph.width, int((W - x0) / s) + 2), min(ph.height, int((H - y0) / s) + 2)
    if vx1 <= vx0 or vy1 <= vy0: return scr_geom(lay)
    part = ph.crop((vx0, vy0, vx1, vy1))
    part = part.resize((max(2, int(round((vx1 - vx0) * s))), max(2, int(round((vy1 - vy0) * s)))), Image.LANCZOS)
    paste(fr, fade(part, alpha), x0 + vx0 * s, y0 + vy0 * s)
    return scr_geom(lay)

def css_pt(scr, x, y): return scr[0] + x * 2 * scr[2], scr[1] + y * 2 * scr[2]

def focus_lay(px, py, h, fx, fy):
    """让屏幕上 CSS 点 (px,py) 落在画面 (fx,fy) 的手机布局。"""
    s = h / SHELL.height
    return (fx - (SOFF * s - SHELL.width * s / 2 + px * 2 * s), fy - (SOFF * s - h / 2 + py * 2 * s), h)

# ---------------- 录屏读取 ----------------
class Reader:
    def __init__(self, path, start):
        self.start = start
        self.p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", f"{max(0, start):.3f}", "-i", path, "-vf", "fps=60,setsar=1",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
        self.i, self.cur = -1, None
    def at(self, rt):
        n = max(0, int(round((rt - self.start) * 60)))
        while self.i < n:
            b = self.p.stdout.read(SCW * SCH * 3)
            if len(b) < SCW * SCH * 3: break
            self.cur = Image.frombytes("RGB", (SCW, SCH), b); self.i += 1
        return self.cur

class Track:
    """屏幕时间轴 [(g0,g1,r0,r1)]；不连续处 0.25s 交叉淡化（界面渐入渐出）。"""
    def __init__(self, path, segs):
        self.segs = segs; self.r = Reader(path, segs[0][2] - 0.05); self.frozen = None; self.k = 0; self.rt = segs[0][2]
    def at(self, g):
        while self.k + 1 < len(self.segs) and g >= self.segs[self.k + 1][0]:
            self.frozen = self.r.at(self.segs[self.k][3]).copy(); self.k += 1
        g0, g1, r0, r1 = self.segs[self.k]
        self.rt = rt = r0 + (r1 - r0) * min(1, max(0, (g - g0) / (g1 - g0)))
        cur = self.r.at(rt)
        if self.k > 0 and self.frozen is not None and abs(self.segs[self.k - 1][3] - r0) > 0.05 and g - g0 < 0.28:
            return Image.blend(self.frozen, cur, eio((g - g0) / 0.28))
        return cur

MAIN = [
    (3.60, 8.45, 12.80, 17.60),     # Lucky 打招呼
    (8.45, 9.40, 22.10, 23.00),     # 点「跟上 Lucky」→ 进入地图
    (9.40, 12.20, 23.00, 25.80),    # 点地点 → 发现卡
    (12.20, 15.00, 25.80, 28.00),
    (15.00, 16.20, 28.60, 30.40),   # 点「喵，出發」→ 导航
    (16.20, 19.20, 30.40, 45.50),   # 走过去（加速）
    (19.20, 20.20, 45.50, 53.00),   # 到达 → 故事开场
    (20.20, 21.80, 53.00, 57.80),
    (21.80, 25.00, 57.80, 64.00),   # 故事卡
    (25.00, 27.00, 64.30, 66.50),   # 美食卡
    (27.00, 28.60, 66.50, 68.15),
    (28.60, 31.00, 68.15, 70.80),   # 点击翻面
    (31.00, 32.60, 71.60, 75.25),   # 地图：解锁
    (32.60, 33.40, 75.25, 76.00),   # 点开 → 留言板
    (33.40, 36.60, 76.00, 78.70),
    (36.60, 37.30, 78.85, 79.40),   # 去拍照打卡
    (37.30, 39.60, 79.40, 82.40),   # 取景
    (39.60, 41.40, 82.50, 84.30),   # 快门 → 照片
    (41.40, 43.40, 86.40, 87.60),   # 留言卡（照片已贴上）
    (43.40, 46.00, 87.60, 91.40),   # 打字
    (46.00, 47.40, 91.40, 97.10),
    (47.40, 48.90, 97.30, 100.60),  # 完成卡片 → 留言板
    (48.90, 49.60, 100.90, 103.25),
    (49.60, 50.80, 103.30, 104.80), # 日记
    (50.80, 51.50, 104.80, 107.35),
    (51.50, 52.30, 107.40, 109.40),
    (52.30, 53.30, 109.50, 111.20),
    (53.30, 57.40, 111.20, 116.40),
]
WALL = [(56.9, 58.6, 3.40, 5.50), (58.6, 60.4, 7.30, 9.60), (60.4, 63.2, 11.00, 14.50)]

# ---------------- 主手机关键帧 (t, (cx, cy, h)) ----------------
def F(px, py, h, fx, fy): return focus_lay(px, py, h, fx, fy)
MAIN_KEYS = [
    (3.95, (960, 760, 940)), (4.75, (960, 560, 940)), (5.5, (960, 560, 940)), (6.3, (1230, 560, 960)),
    (8.6, (1230, 560, 960)), (9.4, (960, 560, 960)),
    (13.0, (960, 560, 960)), (13.8, (560, 560, 960)),
    (15.2, (560, 560, 960)), (16.0, (1250, 560, 960)),
    (19.0, (1250, 560, 960)), (19.8, (960, 560, 960)),
    (21.9, (960, 560, 960)), (23.3, (1180, 880, 1480)),
    (24.8, (1180, 880, 1480)), (25.7, (960, 560, 960)),
    (26.8, (960, 560, 960)), (27.6, (560, 560, 960)),
    (30.3, (560, 560, 960)), (31.1, (960, 560, 960)),
    (31.4, (960, 560, 960)), (32.4, F(206, 325, 2000, 1060, 560)),          # 推近到要点的地方
    (32.9, F(206, 325, 2000, 1060, 560)), (33.6, F(201, 150, 2000, 1060, 230)),
    (35.6, F(201, 760, 2000, 1060, 900)),                                     # 滚动浏览留言
    (36.3, (960, 560, 960)),
    (37.5, (960, 560, 960)), (38.2, (1180, 560, 960)),
    (40.6, (1180, 560, 960)), (41.4, (1180, 760, 960)), (41.41, (960, 1500, 960)), (42.8, (960, 560, 960)),
    (43.6, (960, 560, 960)), (44.3, (1180, 560, 960)),
    (48.0, (1180, 560, 960)), (48.8, (960, 560, 960)),
    (54.4, (960, 560, 960)), (55.2, (1280, 560, 960)),
    (56.4, (1280, 560, 960)), (57.2, (960, 690, 860)),
]
ALPHA_KEYS = [(3.95, (0.0,)), (4.3, (1.0,)), (40.8, (1.0,)), (41.4, (0.0,)), (41.9, (0.0,)), (42.2, (1.0,))]

# ---------------- 背景 ----------------
_bgp = os.path.join(ROOT, "promo/user/bg-ad.png")
_bg = Image.open(_bgp if os.path.exists(_bgp) else os.path.join(ROOT, "promo/user/bg-street.webp")).convert("RGB")
BGW = int(W * 1.04); BG = _bg.resize((BGW, int(BGW * _bg.height / _bg.width)), Image.LANCZOS).convert("RGBA")
_ph = Image.open(os.path.join(ROOT, "promo/output/camfeed.png")).convert("RGB")
_ph = _ph.resize((W, int(W * _ph.height / _ph.width)), Image.LANCZOS) if _ph.width / _ph.height < W / H else _ph.resize((int(H * _ph.width / _ph.height), H), Image.LANCZOS)
_ph = _ph.crop(((_ph.width - W) // 2, (_ph.height - H) // 2, (_ph.width - W) // 2 + W, (_ph.height - H) // 2 + H)).filter(ImageFilter.GaussianBlur(22))
_ph = ImageEnhance.Color(_ph).enhance(0.7)
PHOTO_BG = Image.blend(_ph, Image.new("RGB", (W, H), (246, 232, 210)), 0.42).convert("RGBA")
def background(t):
    k = (t - INTRO_END) / (MID_END - INTRO_END)
    x = (BGW - W) * (0.15 + 0.7 * k); y = (BG.height - H) * 0.5
    b = BG.crop((int(x), int(y), int(x) + W, int(y) + H))
    pk = keys_at([(36.8, (0.0,)), (37.6, (1.0,)), (42.2, (1.0,)), (43.0, (0.0,))], t)[0]
    return Image.blend(b, PHOTO_BG, pk) if pk > 0.005 else b

# ---------------- 文案 ----------------
def tracked(text, font, fill, track=5):
    w = int(sum(font.getlength(c) + track for c in text)); im = Image.new("RGBA", (w + 4, font.size + 12), (0, 0, 0, 0)); d = ImageDraw.Draw(im); x = 0
    for c in text: d.text((x, 2), c, font=font, fill=fill); x += font.getlength(c) + track
    return im

class Copy:
    def __init__(self, t_in, t_out, eyebrow, lines, sub, x, y, align="left", size=92, light=False):
        fh, fs, fe = ImageFont.truetype(FH, size), ImageFont.truetype(FS, 34), ImageFont.truetype(FE, 22)
        ink, subc = ((255, 250, 240), (250, 240, 225)) if light else (INK, SUBC)
        self.t_in, self.t_out = t_in, t_out; self.items = []
        eb = tracked(eyebrow, fe, ACC + (255,))
        bar = Image.new("RGBA", (eb.width + 64, eb.height), (0, 0, 0, 0)); ImageDraw.Draw(bar).line((0, eb.height // 2, 44, eb.height // 2), fill=ACC + (255,), width=3)
        bar.alpha_composite(eb, (64, 0)); self.items.append(("fade", bar, 0))
        yy = 56
        for s in lines:
            w = int(fh.getlength(s)) + 12; im = Image.new("RGBA", (w, int(size * 1.28)), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((4, int(size * 0.08)), s, font=fh, fill=ink + (255,)); self.items.append(("mask", im, yy)); yy += int(size * 1.18)
        if sub:
            sb = Image.new("RGBA", (int(fs.getlength(sub)) + 10, 54), (0, 0, 0, 0)); ImageDraw.Draw(sb).text((2, 6), sub, font=fs, fill=subc + (255,))
            self.items.append(("fade", sb, yy + 14))
        self.x, self.y, self.align = x, y, align
    def draw(self, fr, t):
        if t < self.t_in or t > self.t_out + 0.5: return
        out = eo((t - self.t_out) / 0.4)
        for k, (kind, im, yy) in enumerate(self.items):
            p = (t - (self.t_in + 0.08 * k)) / 0.7
            if p <= 0 or out >= 1: continue
            x = self.x - (im.width // 2 if self.align == "center" else 0); y = self.y + yy - int(20 * out); a = 1 - out
            if kind == "mask":
                off = int((1 - expo(p)) * im.height)
                if off < im.height: paste(fr, fade(im.crop((0, 0, im.width, im.height - off)), a), x, y + off)
            else:
                paste(fr, fade(im, eo(p) * a), x, y + int(14 * (1 - eo(p))))

COPIES = [
    Copy(6.0, 8.5, "CITYPAWS  ·  WALK WITH LUCKY", ["陪 Lucky", "找回老味道"], "它想开一家冰室，却忘了记忆里的味道", 330, 340, size=100),
    Copy(13.9, 14.8, "01   DISCOVER", ["走着走着，", "碰上了"], "路过一个老地方，Lucky 会叫住你", 1340, 360),
    Copy(16.2, 18.9, "02   NAVIGATE", ["那就，", "过去看看"], "点出发，跟着导航走过去", 380, 400),
    Copy(23.2, 24.8, "03   STORY", ["到了，", "想起一段往事"], "这里从前的样子，Lucky 记起来了", 200, 360),
    Copy(27.8, 30.3, "04   FOOD CARD", ["找回", "一种味道"], "点一下翻面：原来是菠萝油！", 1330, 360),
    Copy(32.5, 35.5, "05   UNLOCK", ["这个地方，", "解锁了"], "看看大家在这里留下了什么", 110, 380, size=84),
    Copy(38.3, 40.4, "06   PHOTO", ["和 Lucky", "合张影"], "它会站进你拍的照片里", 470, 360),
    Copy(44.4, 47.9, "07   NOTES", ["留一句话"], "把照片贴上，写给下一个来这里的人", 430, 420),
    Copy(55.3, 56.5, "08   DIARY", ["自动生成", "漫步日记"], "结束今天，去过哪里都记着", 150, 360),
    Copy(57.9, 62.6, "09   COLLECTION", ["冰室的墙，慢慢贴满"], "多走走、多收集：去过的地方、找回的味道、Lucky 的新装扮", 960, 26, "center", 70),
]

# ---------------- 抠图 ----------------
def cut(name): return Image.open(os.path.join(CUT, name + ".png")).convert("RGBA")
BOX = json.load(open(os.path.join(CUT, "boxes.json")))
DISC, NAV, PHOTO, DIARY, FRONT, BACK = (cut(k) for k in ["discover", "nav", "photo", "diary", "food_front", "food_back"])
NOTE_PHOTO = (303, 170, 120, -10)          # 留言卡上贴照片的位置（CSS 中心、宽、角度）

class Pop:
    """浮出元素。keys: [(t, spec, rot)]；spec = 'screen'（贴在屏幕原位置）或 (cx,cy,宽)。"""
    def __init__(self, img_fn, box, keys, end_box=None):
        self.img_fn, self.box, self.keys, self.end_box = img_fn, box, keys, end_box or box
    def place(self, spec, scr, box):
        if spec == "screen":
            x, y = css_pt(scr, box[0], box[1]); w = box[2] * 2 * scr[2]
            return (x + w / 2, y + box[3] * scr[2], w)
        return spec
    def draw(self, fr, t, scr):
        ks = self.keys
        if t < ks[0][0] or t > ks[-1][0]: return
        for i in range(len(ks) - 1):
            if ks[i][0] <= t <= ks[i + 1][0]: break
        (t0, s0, r0), (t1, s1, r1) = ks[i], ks[i + 1]
        bx = lambda j: self.end_box if j == len(ks) - 1 else self.box
        a, b = self.place(s0, scr, bx(i)), self.place(s1, scr, bx(i + 1))
        k = eio((t - t0) / (t1 - t0)) if t1 > t0 else 1
        cx, cy, w = lerp(a, b, k); rot = r0 + (r1 - r0) * k
        img = self.img_fn(t)
        if img is None: return
        c = img.resize((max(2, int(w)), max(2, int(w * img.height / img.width))), Image.LANCZOS)
        if abs(rot) > 0.05: c = c.rotate(rot, resample=Image.BICUBIC, expand=True)
        paste(fr, c, cx - c.width / 2, cy - c.height / 2)

def disc_img(t):                          # 发现卡 → 点「喵，出發」→ 渐变成导航条
    k = eio((t - 14.8) / 0.4)
    if k <= 0: return DISC
    if k >= 1: return NAV
    w = DISC.width; nav = NAV.resize((w, int(w * NAV.height / NAV.width)), Image.LANCZOS)
    can = Image.new("RGBA", DISC.size, (0, 0, 0, 0)); can.alpha_composite(nav, (0, (DISC.height - nav.height) // 2))
    return Image.blend(DISC, can, k)

def food_img(t):                          # 点击翻面
    p = (t - 28.65) / 0.6
    card = FRONT if p < 0.5 else BACK
    if 0 < p < 1:
        sx = max(0.02, abs(math.cos(math.pi * p)))
        return card.resize((max(2, int(card.width * sx)), card.height), Image.LANCZOS)
    return card

class FoodPop(Pop):
    def draw(self, fr, t, scr):                       # 翻面时保持中心，宽度按 cos 缩放
        img = food_img(t); full = FRONT.width
        ks = self.keys
        if t < ks[0][0] or t > ks[-1][0]: return
        for i in range(len(ks) - 1):
            if ks[i][0] <= t <= ks[i + 1][0]: break
        (t0, s0, r0), (t1, s1, r1) = ks[i], ks[i + 1]
        a, b = self.place(s0, scr, self.box), self.place(s1, scr, self.box)
        k = eio((t - t0) / (t1 - t0)); cx, cy, w = lerp(a, b, k); rot = r0 + (r1 - r0) * k
        w2 = w * img.width / full
        c = img.resize((max(2, int(w2)), max(2, int(w * img.height / full))), Image.LANCZOS)
        if abs(rot) > 0.05: c = c.rotate(rot, resample=Image.BICUBIC, expand=True)
        paste(fr, c, cx - c.width / 2, cy - c.height / 2)

def photo_img(t): return PHOTO
NOTE_BOX = [NOTE_PHOTO[0] - NOTE_PHOTO[2] / 2, NOTE_PHOTO[1] - NOTE_PHOTO[2] / 2 * PHOTO.height / PHOTO.width, NOTE_PHOTO[2], NOTE_PHOTO[2] * PHOTO.height / PHOTO.width]

POPS = [
    Pop(disc_img, BOX["discover"], [(12.2, "screen", 0), (12.9, (960, 540, 640), -2), (13.0, (960, 540, 640), -2), (13.8, (1000, 560, 600), -2),
                                    (15.25, (1000, 560, 620), -1), (16.1, "screen", 0)], end_box=BOX["nav"]),
    FoodPop(None, BOX["food"], [(25.9, "screen", 0), (26.6, (960, 540, 560), -2), (26.8, (960, 540, 560), -2), (27.6, (1000, 560, 520), -3),
                                (30.2, (1000, 560, 520), -3), (30.85, "screen", 0)]),
    Pop(photo_img, BOX["photo"], [(40.6, "screen", 0), (41.5, (960, 540, 600), 0), (42.15, (960, 540, 630), 0), (42.95, "screen", NOTE_PHOTO[3])], end_box=NOTE_BOX),
    Pop(lambda t: DIARY, BOX["diary"], [(53.6, "screen", 0), (54.3, (960, 540, 520), -2), (54.4, (960, 540, 520), -2), (55.2, (860, 560, 470), -3),
                                        (56.4, (860, 560, 470), -3), (57.0, "screen", 0)]),
]

# ---------------- 手指点击 ----------------
class Tap:
    def __init__(self, t, where): self.t, self.where = t, where       # where(scr) → 画面坐标
    def draw(self, fr, t, scr):
        d = t - self.t
        if d < -0.4 or d > 0.6: return
        x, y = self.where(scr)
        ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(ov)
        a = eo((d + 0.4) / 0.25) * (1 - eo((d - 0.25) / 0.3))
        r = 30 * (1.12 - 0.12 * eo((d + 0.4) / 0.4)) * (0.86 if 0 <= d < 0.12 else 1)
        if a > 0.01:
            g.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(150 * a)), outline=(60, 46, 34, int(120 * a)), width=3)
        if d >= 0:
            rr = 30 + 60 * eo(d / 0.55); ra = 1 - eo(d / 0.55)
            g.ellipse((x - rr, y - rr, x + rr, y + rr), outline=(255, 255, 255, int(220 * ra)), width=4)
        fr.alpha_composite(ov)

def on_screen(px, py): return lambda scr: css_pt(scr, px, py)
def on_pop_disc(scr):
    cx, cy, w = 1000, 560, 600; h = w * DISC.height / DISC.width
    return cx - w / 2 + 0.70 * w, cy - h / 2 + 0.80 * h
TAPS = [Tap(8.35, on_screen(201, 790)), Tap(11.52, on_screen(380, 282)), Tap(14.65, on_pop_disc),
        Tap(28.55, lambda scr: (1010, 600)), Tap(32.65, on_screen(206, 325)), Tap(36.6, on_screen(200, 352)),
        Tap(39.6, on_screen(201, 767)), Tap(43.4, on_screen(201, 310)), Tap(47.35, on_screen(205, 738)),
        Tap(49.55, on_screen(190, 802)), Tap(51.45, on_screen(205, 632)), Tap(52.25, on_screen(268, 483)),
        Tap(58.55, on_screen(200, 313)), Tap(60.35, on_screen(318, 313))]

# ---------------- 收集墙两侧：已收集 / 待收集 ----------------
def badge(name, got):
    ic = Image.open(os.path.join(FOODS, f"Food-{name}.png")).convert("RGBA").resize((104, 104), Image.LANCZOS)
    b = Image.new("RGBA", (150, 150), (0, 0, 0, 0)); d = ImageDraw.Draw(b)
    d.ellipse((3, 3, 146, 146), fill=(255, 250, 238, 255), outline=(92, 112, 84, 255) if got else (170, 160, 148, 255), width=4)
    if not got:
        a = ic.getchannel("A"); ic = Image.new("RGBA", ic.size, (196, 188, 176, 255)); ic.putalpha(a)
    b.alpha_composite(ic, (23, 23))
    if not got:
        f = ImageFont.truetype(FE, 40); d.text((75, 75), "?", font=f, fill=(120, 108, 96, 255), anchor="mm")
    return b
GOT = ["Pineapple-Bun", "Red-Bean-Ice", "Butter-Toast", "Corned-Beef-Sandwich"]
TODO = ["Hong-Kong-Milk-Tea", "Egg-Waffle", "Wonton", "Roast-Goose"]
BADGES = [(badge(n, True), p) for n, p in zip(GOT, [(430, 420), (560, 600), (420, 780), (580, 950)])] + \
         [(badge(n, False), p) for n, p in zip(TODO, [(1490, 420), (1360, 600), (1500, 780), (1340, 950)])]
def draw_badges(fr, t):
    for i, (b, (x, y)) in enumerate(BADGES):
        p = (t - (58.9 + 0.12 * (i % 4) + (0.25 if i >= 4 else 0))) / 0.6
        if p <= 0: continue
        a = eo(p) * (1 - eo((t - 62.6) / 0.4)); yy = y + 24 * (1 - eo(p)) + 5 * math.sin(t * 1.3 + i)
        paste(fr, fade(b, a), x - 75, yy - 75)

# ---------------- 渲染一帧 ----------------
class Mid:
    def __init__(self):
        self.main = Track(RAW, MAIN); self.wall = None
    def frame(self, t):
        fr = background(t)
        lay = keys_at(MAIN_KEYS, t); alpha = keys_at(ALPHA_KEYS, t)[0]
        scr_img = self.main.at(min(t, 57.4)).copy()
        rt = self.main.rt
        if 68.62 <= rt <= 71.3:                             # 美食卡背面：盖上干净的图（录屏里有重影）
            bx, by, bw, bh = BOX["food"]
            scr_img.paste(BACK.resize((int(bw * 2), int(bh * 2)), Image.LANCZOS), (int(bx * 2), int(by * 2)), BACK.resize((int(bw * 2), int(bh * 2)), Image.LANCZOS))
        if t >= 56.9:
            if self.wall is None: self.wall = Track(WALLV, WALL)
            k = eio((t - 56.9) / 0.5); wimg = self.wall.at(t)
            scr_img = Image.blend(scr_img, wimg, k) if k < 1 else wimg
        flash = 1 - eo((t - 39.62) / 0.35) if 39.62 <= t < 40.0 else 0
        if flash > 0: scr_img = Image.blend(scr_img, Image.new("RGB", scr_img.size, (255, 255, 255)), flash)
        scr = draw_phone(fr, scr_img, lay, alpha)
        for p in POPS: p.draw(fr, t, scr)
        if t >= 58.8: draw_badges(fr, t)
        for c in COPIES: c.draw(fr, t)
        for tp in TAPS: tp.draw(fr, t, scr)
        if flash > 0: fr = Image.blend(fr, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.55 * flash)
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
                          "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    intro = src_frames(0, INTRO_END + XF); outro = src_frames(SRC_OUTRO[0] - XF, SRC_OUTRO[1])
    final = list(src_frames(SRC_OUTRO[1] - 0.4, SRC_OUTRO[1]))[-1].crop(QB).convert("L"); fdark = 255 - np.array(final, np.float32)
    mid = Mid(); li = lo = None
    for n in range(int(round(TOTAL * FPS))):
        t = n / FPS
        if t >= t_to: break
        if t < INTRO_END + XF: li = next(intro, li)
        if t >= MID_END_G - XF: lo = next(outro, lo)
        base = mid.frame(d_of_g(t)) if INTRO_END - 0.01 <= t < MID_END_G + 0.05 else None
        if t < t_from - 1e-6: continue
        if t < INTRO_END + XF:
            a = eo((t - INTRO_END) / XF, 2) if t > INTRO_END else 0
            img = li.convert("RGBA") if base is None or a <= 0 else Image.blend(li.convert("RGBA"), base, a)
        elif t >= MID_END_G - XF:
            o = lo.copy(); cur = 255 - np.array(o.crop(QB).convert("L"), np.float32)
            k = float(np.clip(cur.std() / (fdark.std() + 1e-3), 0, 1))
            if k > 0.02: o.paste(Image.blend(o.crop(QB), QR, k), QB[:2])
            a = eo((t - (MID_END_G - XF)) / XF, 2)
            img = o.convert("RGBA") if base is None or a >= 1 else Image.blend(base, o.convert("RGBA"), a)
        else:
            img = base
        w.stdin.write(img.convert("RGB").tobytes())
        if n % 150 == 0: print(f"{t:.1f}s", flush=True)
    w.stdin.close(); w.wait(); print(out)

if __name__ == "__main__":
    if len(sys.argv) > 2: main(float(sys.argv[1]), float(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else OUT)
    else: main()
