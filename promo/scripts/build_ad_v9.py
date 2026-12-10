#!/usr/bin/env python3
"""CityPaws 广告 v9（在 v7 上改）：文案按用户 v7 反馈重写、全部左对齐（按字形墨迹对齐）；发现卡出现处的录屏跳帧改为渐变。
以下为 v7 说明：按 promo/AD_VIDEO_RULES.md（含 v6 反馈）重做。先读那份规则。
要点：
  · 手机无刘海/灵动岛；版式规整：手机固定在左/右两个位置（PL/PR），文案对称贴在中线另一侧
  · 发现：不浮出卡片，推近到「喵，出發」再点击；导航跳过录屏里路线错位的一段，走路一镜到底
  · 日记：用 App 自己的日记图层（2026.5.12），地点、箭头一个一个出来
  · 背景音乐：120 BPM 轻快可爱（promo/user/bgm-v7.mp3），停顿处卡在“解锁”点击上，主要切换/点击落在拍点
用法：python3 promo/scripts/build_ad_v7.py [起 止 输出]   # 可只渲染一段做检查（无声）
"""
import os, sys, subprocess, math, json
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance
import qrcode

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = os.path.join(ROOT, "promo", "video"); BD = os.path.join(V, "build_adv3"); CUT = os.path.join(V, "cutouts")
RAW = os.path.join(V, "screens", "app-flow-raw.mp4"); WALLV = os.path.join(V, "screens", "app-flow-wall-polyu.mp4")
SRC = os.path.join(ROOT, "promo", "user", "citypaws-ad-v21.mp4")
OUT = os.path.join(V, "CityPaws_ad_v9_16x9.mp4")
BGM = os.path.join(ROOT, "promo", "user", "bgm-v7.mp3"); BGM_OFF = 2.12   # 音乐从 2.12s 开始用：拍点落在 0.5 的整数倍，40.12 处的重拍＝解锁点击 38.0
DIARY_D = os.path.join(CUT, "diary")
URL = "https://citypaws-rho.vercel.app"
FOODS = "/tmp/claude-0/s/540168088166/site/assets/food"
if not os.path.isdir(FOODS): FOODS = os.path.join(ROOT, "assets", "food")
W, H, FPS = 1920, 1080, 30
FH = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w9.ttf")
FS = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w5.ttf")
FE = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
INK, SUBC, ACC = (51, 38, 28), (122, 96, 72), (184, 67, 47)
INTRO_END = 3.95                     # 用户片头 0–3.95
MID_END = 72.3                       # 中段结束，接用户片尾（原片 47.1–51.8）
SRC_OUTRO = (47.10, 51.80)
def d_of_g(g): return g                # v6：不再变速
MID_END_G = MID_END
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
    ph = SHELL.copy(); ph.paste(screen, (SOFF, SOFF), SMASK)          # v7：不画刘海/灵动岛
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
    """屏幕时间轴 [(g0,g1,r0,r1)]（播放速度 ≤1.3x）；不连续处 0.3s 界面渐入渐出。fix(img, rt) 用来盖掉录屏瑕疵。"""
    def __init__(self, path, segs, fix=None):
        self.segs = segs; self.r = Reader(path, segs[0][2] - 0.05); self.frozen = None; self.k = 0; self.rt = segs[0][2]
        self.fix = fix or (lambda im, rt: im)
        for g0, g1, r0, r1 in segs:
            assert (r1 - r0) / (g1 - g0) <= 1.32, ("播放过快", g0, g1, r0, r1)
    def at(self, g):
        while self.k + 1 < len(self.segs) and g >= self.segs[self.k + 1][0]:
            pr = self.segs[self.k][3]; self.frozen = self.fix(self.r.at(pr).copy(), pr); self.k += 1
        g0, g1, r0, r1 = self.segs[self.k]
        self.rt = rt = r0 + (r1 - r0) * min(1, max(0, (g - g0) / (g1 - g0)))
        cur = self.fix(self.r.at(rt).copy(), rt)
        if self.k > 0 and self.frozen is not None and abs(self.segs[self.k - 1][3] - r0) > 0.05 and g - g0 < 0.3:
            return Image.blend(self.frozen, cur, eio((g - g0) / 0.3))
        return cur

MAIN = [
    (3.60, 8.50, 12.90, 17.80),     # Lucky 打招呼 → 点「跟上 Lucky」
    (8.50, 10.30, 23.60, 25.10),    # 地图（跳过白雾和发呆）；点地点
    (10.30, 15.00, 25.35, 27.90),   # 发现卡：录屏里两帧硬跳，改成 0.3s 渐变接上
    (15.00, 16.50, 27.90, 29.60),   # 点「喵，出發」→ 计算路线
    (16.50, 20.50, 35.00, 40.20),   # 导航（跳过路线错位段）；Lucky 陪伴气泡 37.0 出现、39.0 文字加载完
    (20.50, 23.50, 44.60, 48.30),   # 快到了 → 到达
    (23.50, 25.50, 52.60, 55.20),   # 故事开场
    (25.50, 29.50, 57.60, 62.80),   # 故事卡
    (29.50, 31.50, 64.40, 66.60),   # 美食卡
    (31.50, 33.00, 66.60, 68.15),
    (33.00, 36.00, 68.15, 71.00),   # 点击翻面
    (36.00, 38.00, 72.80, 75.25),   # 解锁（音乐停顿）
    (38.00, 42.50, 75.25, 78.80),   # 点开（重拍）→ 留言板
    (42.50, 43.00, 78.90, 79.50),   # 去拍照打卡
    (43.00, 46.00, 79.50, 82.45),   # 取景
    (46.00, 48.90, 82.50, 84.30),   # 快门 → 照片
    (48.90, 50.60, 86.40, 87.60),   # 留言卡（照片已贴上）
    (50.60, 53.60, 87.60, 91.40),   # 打字
    (53.60, 55.00, 95.90, 97.25),
    (55.00, 56.60, 97.30, 99.30),   # 完成卡片 → 留言板
    (56.60, 57.40, 102.40, 103.20),
    (57.40, 58.60, 103.25, 104.80), # 日记
    (58.60, 59.40, 106.60, 107.40),
    (59.40, 61.00, 107.40, 109.45),
    (61.00, 64.80, 109.50, 114.40), # 结束并生成
]
WALL = [(66.80, 69.00, 3.90, 5.80), (69.00, 71.00, 7.40, 9.40), (71.00, 72.60, 11.00, 12.60)]

# ---------------- 版式：手机固定两个位置，文案贴中线另一侧 ----------------
def F(px, py, h, fx, fy): return focus_lay(px, py, h, fx, fy)
PH = 940
PL, PR = (600, 540, PH), (1320, 540, PH)
PF = (470, 540, PH)                                   # 美食：手机 + 卡片 + 文案 三栏
ZD = F(200, 440, 1900, 960, 540)                      # 推近发现卡
ZS = (1420, 880, 1480)                                # 推近故事卡
ZU = F(206, 325, 1900, 1250, 560)                     # 推近解锁按钮
L, R = PL, PR
MAIN_KEYS = [
    (3.95, (1320, 740, 920)), (4.75, PR),
    (8.55, PR), (9.5, PL),
    (13.9, PL), (14.6, ZD), (15.6, ZD), (16.5, PL),
    (23.6, PL), (24.4, PR), (25.0, PR), (26.0, ZS), (28.8, ZS), (29.6, PF),
    (36.0, PF), (36.8, PR), (37.6, ZU),                                             # 音乐停顿：推近解锁按钮，重拍上点下去
    (38.4, ZU), (38.9, F(201, 150, 1900, 1250, 230)), (40.7, F(201, 760, 1900, 1250, 900)), (41.5, PR),
    (47.9, PR), (48.5, (1320, 740, PH)), (48.51, (600, 1500, PH)), (49.9, PL),       # 拍完：手机退场；留言卡手机升起
    (56.2, PL), (57.0, PR),
    (62.2, PR), (62.21, (600, 1500, PH)), (66.8, (600, 1500, PH)), (67.6, PL),       # 日记页从屏幕里出来；收集墙手机升起
]
ALPHA_KEYS = [(3.95, (0.0,)), (4.3, (1.0,)), (47.9, (1.0,)), (48.5, (0.0,)), (49.0, (0.0,)), (49.4, (1.0,)),
              (61.4, (1.0,)), (62.0, (0.0,)), (66.8, (0.0,)), (67.2, (1.0,))]

# ---------------- 背景 ----------------
_bgp = os.path.join(ROOT, "promo/user/bg-ad.png")
_bg = Image.open(_bgp if os.path.exists(_bgp) else os.path.join(ROOT, "promo/user/bg-street.webp")).convert("RGB")
BGW = int(W * 1.04); BG = _bg.resize((BGW, int(BGW * _bg.height / _bg.width)), Image.LANCZOS).convert("RGBA")
_ph = Image.open(os.path.join(ROOT, "promo/output/camfeed.png")).convert("RGB")
_ph = _ph.resize((W, int(W * _ph.height / _ph.width)), Image.LANCZOS) if _ph.width / _ph.height < W / H else _ph.resize((int(H * _ph.width / _ph.height), H), Image.LANCZOS)
_ph = _ph.crop(((_ph.width - W) // 2, (_ph.height - H) // 2, (_ph.width - W) // 2 + W, (_ph.height - H) // 2 + H)).filter(ImageFilter.GaussianBlur(9))
_ph = ImageEnhance.Contrast(ImageEnhance.Brightness(ImageEnhance.Color(_ph).enhance(0.85)).enhance(1.08)).enhance(0.88)
PHOTO_BG = Image.blend(_ph, Image.new("RGB", (W, H), (248, 238, 220)), 0.32).convert("RGBA")   # v7：轻模糊、提亮、暖调，不发闷
def background(t):
    k = (t - INTRO_END) / (MID_END - INTRO_END)
    x = (BGW - W) * (0.15 + 0.7 * k); y = (BG.height - H) * 0.5
    b = BG.crop((int(x), int(y), int(x) + W, int(y) + H))
    pk = keys_at([(42.2, (0.0,)), (43.0, (1.0,)), (49.4, (1.0,)), (50.2, (0.0,))], t)[0]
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
        self.lb = [im.getchannel("A").getbbox()[0] for _, im, _ in self.items]     # 每行字形墨迹的左边，用来视觉对齐
        if x < 0:                       # x<0 表示“贴着右边的手机放”：文案块（左对齐）最宽那行的右边落在 -x
            wd = max(im.getchannel("A").getbbox()[2] - lb for (_, im, _), lb in zip(self.items, self.lb)); x = -x - wd
        if y is None: y = 540 - (yy + (68 if sub else 0)) // 2          # 文案块与手机垂直居中对齐
        self.x, self.y, self.align = x, y, align
    def draw(self, fr, t):
        if t < self.t_in or t > self.t_out + 0.5: return
        out = eo((t - self.t_out) / 0.4)
        for k, (kind, im, yy) in enumerate(self.items):
            p = (t - (self.t_in + 0.08 * k)) / 0.7
            if p <= 0 or out >= 1: continue
            x = self.x - (im.width // 2 if self.align == "center" else im.width if self.align == "right" else self.lb[k]); y = self.y + yy - int(20 * out); a = 1 - out
            if kind == "mask":
                off = int((1 - expo(p)) * im.height)
                if off < im.height: paste(fr, fade(im.crop((0, 0, im.width, im.height - off)), a), x, y + off)
            else:
                paste(fr, fade(im, eo(p) * a), x, y + int(14 * (1 - eo(p))))

C_IN, C_OUT = 960, -980     # 全部左对齐（墨迹对齐）；手机在左 → 从 x=960 起；手机在右 → 文案块贴着手机（右边到 980）
COPIES = [
    Copy(4.5, 8.0, "CITYPAWS  ·  WALK WITH LUCKY", ["和Lucky一起", "找到香港地道的地方"], "它想开一家冰室，却忘了记忆里的味道", C_OUT, None, size=88),
    Copy(11.5, 13.6, "01   DISCOVER", ["漫步途中，", "触发记忆锚点"], "路过老地方，Lucky 会叫住你", C_IN, None),
    Copy(17.0, 22.6, "02   NAVIGATE", ["跟随指引前往"], "点出发，Lucky 一路陪你走过去", C_IN, None),
    Copy(26.0, 28.6, "03   STORY", ["解锁Lucky", "在这里生活过的故事"], "这里从前的样子，Lucky 记起来了", -950, None, size=88),
    Copy(32.0, 35.2, "04   FOOD CARD", ["找回", "一种味道"], "点一下翻面：原来是菠萝油！", 1250, None),
    Copy(38.4, 41.0, "05   UNLOCK", ["解锁查看", "留言板"], "看看大家在这里留下了什么", -680, None),
    Copy(43.5, 47.4, "06   PHOTO", ["留下你的记忆吧"], "和Lucky一起合拍互动", C_OUT, None),
    Copy(51.0, 56.0, "07   NOTES", ["留下你想说的", "和Lucky小表情"], "把照片贴上，写给下一个来这里的人", C_IN, None),
    Copy(62.5, 66.6, "08   DIARY", ["自动生成", "漫步日记"], "今天走过的地方，一站一站记下来", -900, None),
    Copy(67.8, 72.0, "09   COLLECTION", ["收集回顾"], "看看帮Lucky都收集了哪些", C_IN, 190),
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

class FadePop(Pop):
    def __init__(self, *a, fade_out=None, **k):
        super().__init__(*a, **k); self.fade_out = fade_out
    def draw(self, fr, t, scr):
        if self.fade_out and t > self.fade_out[0]:
            a = 1 - eo((t - self.fade_out[0]) / (self.fade_out[1] - self.fade_out[0]))
            if a <= 0.01: return
            fn = self.img_fn; self.img_fn = lambda tt: fade(fn(tt), a)
            try: super().draw(fr, t, scr)
            finally: self.img_fn = fn
        else: super().draw(fr, t, scr)

def food_img_v6(t):
    p = (t - 33.1) / 0.6
    card = FRONT if p < 0.5 else BACK
    if 0 < p < 1:
        sx = max(0.02, abs(math.cos(math.pi * p)))
        return card.resize((max(2, int(card.width * sx)), card.height), Image.LANCZOS)
    return card
food_img = food_img_v6

FOOD_POS = (945, 540, 430)
POPS = [
    FoodPop(None, BOX["food"], [(31.0, "screen", 0), (31.8, FOOD_POS, -3), (35.2, FOOD_POS, -3), (35.8, "screen", 0)]),
    None,
]

class PhotoFly:
    """拍完的照片：从屏幕里拉出来 → 画面中央慢慢放大（不停顿）→ 一路飞进留言卡。
    起点锁定在 48.0 那一刻的屏幕位置（v9 之前起点跟着手机走，手机换位时照片会跳一下）。"""
    T0, T1, T2, T3 = 48.0, 48.75, 49.3, 50.1
    def __init__(self): self.a0 = None
    def draw(self, fr, t, scr):
        if t < self.T0 or t > self.T3: return
        bx = BOX["photo"]
        if self.a0 is None:
            x, y = css_pt(scr, bx[0], bx[1]); w = bx[2] * 2 * scr[2]; self.a0 = (x + w / 2, y + bx[3] * scr[2], w)
        c1, c2 = (960, 540, 620), (960, 532, 650)
        if t < self.T1: k = eo((t - self.T0) / (self.T1 - self.T0)); cx, cy, w = lerp(self.a0, c1, k); rot = 0
        elif t < self.T2: k = (t - self.T1) / (self.T2 - self.T1); cx, cy, w = lerp(c1, c2, k); rot = 0      # 匀速慢推，不停住
        else:
            x, y = css_pt(scr, NOTE_BOX[0], NOTE_BOX[1]); w3 = NOTE_BOX[2] * 2 * scr[2]
            a3 = (x + w3 / 2, y + NOTE_BOX[3] * scr[2], w3)
            k = eio((t - self.T2) / (self.T3 - self.T2)); cx, cy, w = lerp(c2, a3, k); rot = NOTE_PHOTO[3] * k
        c = PHOTO.resize((max(2, int(w)), max(2, int(w * PHOTO.height / PHOTO.width))), Image.LANCZOS)
        if abs(rot) > 0.05: c = c.rotate(rot, resample=Image.BICUBIC, expand=True)
        paste(fr, c, cx - c.width / 2, cy - c.height / 2)
POPS[POPS.index(None)] = PhotoFly()

import cv2
_npm = None
def note_fix(im, rt):
    """留言卡录屏一开始照片已经贴好了；照片飞到之前先把屏幕里那张抹掉（inpaint），落下时正好接上，不会出现两张。"""
    global _npm
    if not (86.3 <= rt < 87.25): return im
    if _npm is None:
        cx, cy, w = NOTE_PHOTO[0] * 2, NOTE_PHOTO[1] * 2, NOTE_PHOTO[2] * 2; h = w * PHOTO.height / PHOTO.width
        m = Image.new("L", im.size, 0); pts = []
        for dx, dy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
            ax, ay = dx * (w / 2 + 10), dy * (h / 2 + 10); a = math.radians(NOTE_PHOTO[3])
            pts.append((cx + ax * math.cos(a) + ay * math.sin(a), cy - ax * math.sin(a) + ay * math.cos(a)))
        ImageDraw.Draw(m).polygon(pts, fill=255); _npm = np.array(m)
    out = cv2.inpaint(np.array(im), _npm, 12, cv2.INPAINT_TELEA)
    return Image.fromarray(out)

# ---------------- 手指点击 ----------------
class Cursor:
    """触点：在目标之间滑动，按下时缩小 + 涟漪。taps: [(t, where(scr)->(x,y))]"""
    def __init__(self, taps): self.taps = sorted(taps, key=lambda a: a[0])
    def draw(self, fr, t, scr):
        tp = self.taps
        ov = None
        for i, (tt, wh) in enumerate(tp):
            prev = tp[i - 1] if i > 0 else None
            glide = prev is not None and tt - prev[0] < 2.6
            start = (prev[0] + 0.2) if glide else tt - 0.75
            nxt = tp[i + 1] if i + 1 < len(tp) else None
            end = tt + 0.45 if not (nxt and nxt[0] - tt < 2.6) else nxt[0] + 0.2
            if not (start <= t < tt + 0.7): continue
            x, y = wh(scr)
            if glide and t < tt - 0.15:
                px, py = prev[1](scr); k = eio((t - start) / max(0.1, tt - 0.15 - start)); x, y = px + (x - px) * k, py + (y - py) * k
            elif not glide and t < tt - 0.15:
                k = eo((t - start) / 0.6); x, y = x + 70 * (1 - k), y + 110 * (1 - k)
            ov = ov or Image.new("RGBA", (W, H), (0, 0, 0, 0)); g = ImageDraw.Draw(ov)
            d = t - tt
            a_in = 1.0 if glide else eo((t - start) / 0.3)
            a_out = 1.0 if (nxt and nxt[0] - tt < 2.6) else 1 - eo((d - 0.25) / 0.3)
            if d > 0.2 and nxt and nxt[0] - tt < 2.6: a_out = 0          # 交给下一段滑动来画
            a = a_in * a_out
            r = 28 * (0.8 if 0 <= d < 0.14 else 1.0)
            if a > 0.01:
                g.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, int(140 * a)), outline=(70, 54, 40, int(150 * a)), width=3)
            if 0 <= d < 0.6:
                rr = 28 + 58 * eo(d / 0.6); ra = 1 - eo(d / 0.6)
                g.ellipse((x - rr, y - rr, x + rr, y + rr), outline=(255, 255, 255, int(230 * ra)), width=4)
        if ov is not None: fr.alpha_composite(ov)

def on_screen(px, py): return lambda scr: css_pt(scr, px, py)
def on_pop(cx, cy, w, img, fx, fy):
    h = w * img.height / img.width
    return lambda scr: (cx - w / 2 + fx * w, cy - h / 2 + fy * h)
CURSOR = Cursor([(8.5, on_screen(201, 790)), (10.0, on_screen(380, 282)), (15.0, on_screen(281, 556)),
                 (23.5, on_screen(201, 572)), (33.0, on_pop(*FOOD_POS, FRONT, 0.5, 0.62)), (38.0, on_screen(206, 325)),
                 (42.5, on_screen(200, 352)), (46.0, on_screen(201, 767)), (50.65, on_screen(201, 310)), (55.05, on_screen(205, 738)),
                 (57.35, on_screen(190, 802)), (59.45, on_screen(205, 632)), (61.05, on_screen(268, 483)),
                 (69.05, on_screen(200, 313)), (71.05, on_screen(318, 313))])

def badge(name, got):
    ic = Image.open(os.path.join(FOODS, f"Food-{name}.png")).convert("RGBA").resize((92, 92), Image.LANCZOS)
    b = Image.new("RGBA", (128, 128), (0, 0, 0, 0)); d = ImageDraw.Draw(b)
    d.rounded_rectangle((2, 2, 125, 125), 22, fill=(255, 250, 238, 255), outline=(92, 112, 84, 255) if got else (186, 176, 162, 255), width=3)
    if not got:
        a = ic.getchannel("A"); ic = Image.new("RGBA", ic.size, (206, 198, 186, 255)); ic.putalpha(a)
    b.alpha_composite(ic, (18, 18))
    if not got:
        d.text((64, 66), "?", font=ImageFont.truetype(FE, 34), fill=(130, 118, 104, 255), anchor="mm")
    return b
GOT = ["Pineapple-Bun", "Red-Bean-Ice", "Butter-Toast", "Corned-Beef-Sandwich"]
TODO = ["Hong-Kong-Milk-Tea", "Egg-Waffle", "Wonton", "Roast-Goose"]
GRID_X, GRID_Y, STEP = C_IN, 640, 150
BADGES = [(badge(n, True), (GRID_X + i * STEP, GRID_Y)) for i, n in enumerate(GOT)] + \
         [(badge(n, False), (GRID_X + i * STEP, GRID_Y + STEP)) for i, n in enumerate(TODO)]
_lab = ImageFont.truetype(FS, 32)
LABEL = Image.new("RGBA", (600, 50), (0, 0, 0, 0)); ImageDraw.Draw(LABEL).text((0, 4), "美食图鉴   已收集 4 / 16", font=_lab, fill=SUBC + (255,))
def draw_badges(fr, t):
    t0 = 69.3
    if t < t0: return
    out = eo((t - 72.0) / 0.4)
    a = eo((t - t0) / 0.5) * (1 - out); paste(fr, fade(LABEL, a), GRID_X, GRID_Y - 70 + 10 * (1 - eo((t - t0) / 0.5)))
    bar = Image.new("RGBA", (4 * STEP - 22, 10), (0, 0, 0, 0)); bd = ImageDraw.Draw(bar)
    bd.rounded_rectangle((0, 0, bar.width - 1, 9), 5, fill=(226, 216, 200, 255))
    bd.rounded_rectangle((0, 0, int((bar.width - 1) * 0.25 * eo((t - t0 - 0.3) / 0.8)), 9), 5, fill=(92, 112, 84, 255))
    paste(fr, fade(bar, a), GRID_X, GRID_Y - 22)
    for i, (b, (x, y)) in enumerate(BADGES):
        p = (t - (t0 + 0.2 + 0.08 * i)) / 0.5
        if p <= 0: continue
        paste(fr, fade(b, eo(p) * (1 - out)), x, y + 16 * (1 - eo(p)))

# ---------------- 日记：App 的 2026.5.12 日记图层，地点/箭头一个一个出来 ----------------
DD512 = [("polyu", 648, 885, 320, 501, "p", None), ("a3", 502, 1308, 200, 67, "a", "L"), ("haian", 215, 999, 299, 472, "p", None),
         ("a2", 178, 722, 121, 416, "a", "U"), ("western", 312, 624, 224, 343, "p", None), ("a1", 388, 478, 143, 130, "a", "R"),
         ("central", 574, 241, 249, 442, "p", None)]                     # 与 App index.html 的 DD512 一致（1113×1671）
DPAGE = (1320, 540, 900)                                                    # 日记页：中心、高
DT_TAP, DT_OUT, DT_START, DT_STEP = 61.2, 66.8, 62.5, 0.5                  # 每个元素落在拍点上
class Diary:
    def __init__(self):
        h = DPAGE[2]; self.s = h / 1671; self.w = int(round(1113 * self.s)); self.h = h
        self.base = Image.open(os.path.join(DIARY_D, "base-clean.webp")).convert("RGBA").resize((self.w, h), Image.LANCZOS)
        self.items = []
        for n, x, y, w, hh, k, d in DD512:
            im = Image.open(os.path.join(DIARY_D, n + ".webp")).convert("RGBA").resize((max(2, int(w * self.s)), max(2, int(hh * self.s))), Image.LANCZOS)
            self.items.append((im, x * self.s, y * self.s, k, d))
        self.scr0 = None
    def page(self, t):
        pg = self.base.copy()
        for i, (im, x, y, k, d) in enumerate(self.items):
            p = (t - (DT_START + DT_STEP * i)) / (0.5 if k == "p" else 0.45)
            if p <= 0: continue
            if k == "p":                                        # 像图钉一样从底部弹出（轻微回弹，不乱跳）
                q = min(1, p); c1 = 1.1; c3 = c1 + 1
                sc = 0.45 + 0.55 * (1 + c3 * (q - 1) ** 3 + c1 * (q - 1) ** 2)
                a = eo(min(1, p * 2.5))
                c = im.resize((max(2, int(im.width * sc)), max(2, int(im.height * sc))), Image.LANCZOS)
                pg.alpha_composite(fade(c, a), (int(x + (im.width - c.width) / 2), int(y + im.height - c.height)))
            else:                                               # 箭头像画出来一样，按方向展开
                q = eo(min(1, p), 2); ww, hh = im.size
                box = {"L": (int(ww * (1 - q)), 0, ww, hh), "R": (0, 0, max(1, int(ww * q)), hh), "U": (0, int(hh * (1 - q)), ww, hh)}[d]
                if box[2] > box[0] and box[3] > box[1]: pg.alpha_composite(im.crop(box), (int(x + box[0]), int(y + box[1])))
        return pg
    def draw(self, fr, t, scr):
        if t < DT_TAP or t > DT_OUT + 0.6: return
        if self.scr0 is None or t < DT_TAP + 0.02: self.scr0 = scr
        x0, y0, s = self.scr0; sw, sh = SCW * s, SCH * s
        a0 = (x0 + sw / 2, y0 + sh / 2, sw * 0.96)                        # 从手机屏幕里出来
        a1 = (DPAGE[0], DPAGE[1], self.w)
        k = eio((t - DT_TAP) / 0.8); cx, cy, w = lerp(a0, a1, k)
        al = eo((t - DT_TAP) / 0.2) * (1 - eo((t - DT_OUT) / 0.5))
        pg = self.page(t)
        if abs(w - self.w) > 1: pg = pg.resize((int(w), int(w * pg.height / pg.width)), Image.LANCZOS)
        paste(fr, fade(pg, al), cx - pg.width / 2, cy - pg.height / 2 + 30 * eo((t - DT_OUT) / 0.5))
DIARY = Diary()

# ---------------- 渲染一帧 ----------------
def food_fix(im, rt):
    if 68.62 <= rt <= 71.3:                                    # 美食卡背面：录屏里有重影，盖上干净图
        bx, by, bw, bh = BOX["food"]; b = BACK.resize((int(bw * 2), int(bh * 2)), Image.LANCZOS)
        im.paste(b, (int(bx * 2), int(by * 2)), b)
    return im

class Mid:
    def __init__(self):
        self.main = Track(RAW, MAIN, lambda im, rt: note_fix(food_fix(im, rt), rt)); self.wall = None
    def frame(self, t):
        fr = background(t)
        lay = keys_at(MAIN_KEYS, t); alpha = keys_at(ALPHA_KEYS, t)[0]
        scr_img = self.main.at(min(t, 64.8))
        if t >= 66.8:
            if self.wall is None: self.wall = Track(WALLV, WALL)
            k = 1.0; wimg = self.wall.at(t)
            scr_img = Image.blend(scr_img, wimg, k) if k < 1 else wimg
        flash = 1 - eo((t - 46.0) / 0.35) if 46.0 <= t < 46.35 else 0
        if flash > 0: scr_img = Image.blend(scr_img, Image.new("RGB", scr_img.size, (255, 255, 255)), flash)
        scr = draw_phone(fr, scr_img, lay, alpha)
        for p in POPS: p.draw(fr, t, scr)
        DIARY.draw(fr, t, scr)
        draw_badges(fr, t)
        for c in COPIES: c.draw(fr, t)
        CURSOR.draw(fr, t, scr)
        if flash > 0: fr = Image.blend(fr, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.5 * flash)
        return fr

# ---------------- 片头片尾：用户原片 ----------------
def src_frames(t0, t1):
    p = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-ss", str(t0), "-i", SRC, "-t", f"{t1 - t0 + 0.5}", "-vf", f"fps={FPS},scale={W}:{H}",
                         "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    while True:
        b = p.stdout.read(W * H * 3)
        if len(b) < W * H * 3: break
        yield Image.frombytes("RGB", (W, H), b)

def remove_qr(img):
    """片尾去掉二维码卡片（含「扫码试玩 Demo」和卡片的柔光）：y≥806、x 1640–1905 的区域，
    每一行用卡片左右两侧干净底色（x 1600–1630 / 1905–1919）线性插值填平，边缘羽化 8px；上方的星星装饰（y<806）保留。"""
    a = np.array(img).astype(np.float32)
    for y0, x0, x1 in [(798, 1678, 1905), (824, 1640, 1905)]:          # 卡片区域从 798 起；星星所在的左侧从 824 起，保住星星下尖
        a = _fill_rows(a, y0, x0, x1)
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))
def _fill_rows(a, y0, x0, x1):
    Lc = a[y0:, 1560:1600].mean(1); Rc = a[y0:, 1905:1919].mean(1)
    fx = np.linspace(0, 1, x1 - x0)[None, :, None]
    fill = Lc[:, None, :] * (1 - fx) + Rc[:, None, :] * fx
    wy = np.clip(np.arange(a.shape[0] - y0) / 4.0, 0, 1)[:, None, None]          # 上边羽化
    wx = np.clip(np.minimum(np.arange(x1 - x0), np.arange(x1 - x0)[::-1]) / 8.0, 0, 1)[None, :, None]
    w = np.minimum(wy, wx)
    a[y0:, x0:x1] = a[y0:, x0:x1] * (1 - w) + fill * w
    return a
QB = (1716, 835, 1848, 967)            # 原片二维码模块范围 1720–1843 × 839–962，外留 4px
def new_qr():
    """融进原片：同样的米色底 (242,234,217)、深棕模块 (66,53,36)、同样大小，高分辨率画再缩小 → 边缘柔和，不像贴上去的白块。"""
    q = qrcode.QRCode(border=0, box_size=40); q.add_data(URL); q.make(fit=True)
    m = q.make_image(fill_color=(66, 53, 36), back_color=(242, 234, 217)).convert("RGB").resize((124, 124), Image.LANCZOS)
    im = Image.new("RGB", (QB[2] - QB[0], QB[3] - QB[1]), (242, 234, 217)); im.paste(m, (4, 4)); return im

def main(t_from=0.0, t_to=TOTAL, out=OUT):
    w = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    intro = src_frames(0, INTRO_END + XF); outro = src_frames(SRC_OUTRO[0] - XF, SRC_OUTRO[1])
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
            o = remove_qr(lo)
            a = eo((t - (MID_END_G - XF)) / XF, 2)
            img = o.convert("RGBA") if base is None or a >= 1 else Image.blend(base, o.convert("RGBA"), a)
        else:
            img = base
        w.stdin.write(img.convert("RGB").tobytes())
        if n % 150 == 0: print(f"{t:.1f}s", flush=True)
    w.stdin.close(); w.wait()
    if t_from == 0 and t_to >= TOTAL:                                     # 配乐：拍点对齐（见 BGM_OFF），结尾淡出
        tmp = out + ".tmp.mp4"; os.replace(out, tmp)
        # v9 配乐 bgm-v9.mp3（120 BPM，更欢快、偏产品感）：文件 41.08 的重拍 = 解锁点击 38.0（偏移 3.08，拍点在 0.5 整数倍）；
        # 视频 50.0 处往回接 6s（3 小节，同拍相位）把曲子延长到片尾，结尾乐句落在 ~76s
        BGM9, OFF, JUMP, BACK = os.path.join(ROOT, "promo", "user", "bgm-v9.mp3"), 3.08, 50.0, 6.0
        fc = (f"[1:a]atrim={OFF}:{OFF + JUMP + 0.05},asetpts=PTS-STARTPTS[a0];"
              f"[2:a]atrim={OFF + JUMP - BACK}:{OFF + TOTAL - BACK + 0.5},asetpts=PTS-STARTPTS[a1];"
              f"[a0][a1]acrossfade=d=0.05:c1=tri:c2=tri,atrim=0:{TOTAL},afade=t=in:d=0.05,afade=t=out:st={TOTAL - 1.0}:d=1.0,volume=1.0[a]")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-i", BGM9, "-i", BGM9,
                        "-filter_complex", fc,
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
        os.remove(tmp)
    print(out)

if __name__ == "__main__":
    if len(sys.argv) > 2: main(float(sys.argv[1]), float(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else OUT)
    else: main()
