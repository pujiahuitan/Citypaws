#!/usr/bin/env python3
"""CityPaws 广告 v8：照用户给的参考片（citypaws-ad.mp4，36s）的风格重做，内容用 v7。先读 promo/AD_VIDEO_RULES.md。
风格：左上角 logo、粗毛笔大字（绿一行 + 红一行带浅绿高亮条）、红色“喊话”小字、手机左右摆动入场、背后柔和彩色光晕。
内容：打招呼 → 发现（推近点「喵，出發」）→ 导航（跳过录屏路线错位段）→ 故事 → 美食卡（屏幕里干净翻面，无重影）
     → 解锁 + 留言板 → 合影（快门卡在音乐重拍）→ 照片贴进留言卡 → 日记（App 图层一个个出来）→ 收集 → 片尾。
去掉参考片里难看的动效：文字模糊溶解、空白残影手机、黑糊糊的过渡手机、字一个个乱闪。
用法：python3 promo/scripts/build_ad_v8.py [起 止 输出]
"""
import os, sys, math, subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import qrcode
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_ad_v7 as V7
from build_ad_v7 import (eo, eio, lerp, paste, fade, SHELL, SMASK, SOFF, SCW, SCH, Reader, Track, BOX, FRONT, BACK,
                         PHOTO, NOTE_BOX, NOTE_PHOTO, Pop, Cursor, on_screen, W, H, FPS, ROOT, V, RAW, WALLV, BGM)

OUT = os.path.join(V, "CityPaws_ad_v8_16x9.mp4")
URL = "https://citypaws-rho.vercel.app"
SITE = "/tmp/claude-0/s/540168088166/site/assets"
AS = os.path.join(V, "cutouts", "v8")                       # 本版用到的 App 素材（logo、贴纸、美食卡）
FB = os.path.join(ROOT, "assets/fonts/df-yankai-gb-w9.ttf")
FE = "/usr/share/fonts/opentype/inter/Inter-SemiBold.otf"
GREEN, RED, HL = (38, 66, 48), (186, 52, 42), (196, 212, 176)
TOTAL = 64.5
BGM_OFF = 3.12            # 音乐文件时间 = 视频时间 + 3.12：拍点在 0.5s 整数倍；40.12 的重拍 = 快门 37.0
TAIL_AT, TAIL_SRC = 60.0, 75.12   # 片尾接音乐的结尾段（同一拍相位）

def asset(n): return Image.open(os.path.join(AS, n)).convert("RGBA")

# ---------------- 背景：素描街景 + 柔和光晕 ----------------
_bg = Image.open(os.path.join(ROOT, "promo/user/bg-street.webp")).convert("RGB")
BGW = int(W * 1.04); BG = _bg.resize((BGW, int(BGW * _bg.height / _bg.width)), Image.LANCZOS)
def glow(c, r=520):
    g = Image.new("RGBA", (2 * r, 2 * r), c + (0,)); a = Image.new("L", (2 * r, 2 * r), 0)
    ImageDraw.Draw(a).ellipse((r * 0.4, r * 0.4, r * 1.6, r * 1.6), fill=105)
    g.putalpha(a.filter(ImageFilter.GaussianBlur(r * 0.3))); return g
GLOWS = [glow((250, 214, 120)), glow((238, 160, 150)), glow((176, 206, 166))]
def background(t, phone_xy):
    x = (BGW - W) * (0.15 + 0.7 * t / TOTAL); y = (BG.height - H) * 0.5
    fr = BG.crop((int(x), int(y), int(x) + W, int(y) + H)).convert("RGBA")
    px, py = phone_xy
    for i, g in enumerate(GLOWS):                         # 三团光晕绕着手机慢慢漂
        a = t * 0.35 + i * 2.1
        paste(fr, g, px - g.width / 2 + 140 * math.cos(a), py - g.height / 2 + 100 * math.sin(a * 1.3))
    return fr

# ---------------- 手机（可旋转，无刘海、无阴影） ----------------
def scr_geom(lay):
    cx, cy, h = lay[:3]; s = h / SHELL.height
    return cx - SHELL.width * s / 2 + SOFF * s, cy - h / 2 + SOFF * s, s
def draw_phone(fr, screen, lay, alpha=1.0):
    cx, cy, h, rot = lay
    if alpha <= 0.01: return scr_geom(lay)
    s = h / SHELL.height; x0, y0 = cx - SHELL.width * s / 2, cy - h / 2
    ph = SHELL.copy(); ph.paste(screen, (SOFF, SOFF), SMASK)
    if abs(rot) > 0.05:
        p = ph.resize((int(ph.width * s), int(ph.height * s)), Image.LANCZOS).rotate(rot, resample=Image.BICUBIC, expand=True)
        paste(fr, fade(p, alpha), cx - p.width / 2, cy - p.height / 2); return scr_geom(lay)
    vx0, vy0 = max(0, int((-x0) / s) - 2), max(0, int((-y0) / s) - 2)
    vx1, vy1 = min(ph.width, int((W - x0) / s) + 2), min(ph.height, int((H - y0) / s) + 2)
    if vx1 <= vx0 or vy1 <= vy0: return scr_geom(lay)
    part = ph.crop((vx0, vy0, vx1, vy1)).resize((max(2, int(round((vx1 - vx0) * s))), max(2, int(round((vy1 - vy0) * s)))), Image.LANCZOS)
    paste(fr, fade(part, alpha), x0 + vx0 * s, y0 + vy0 * s)
    return scr_geom(lay)
def F(px, py, h, fx, fy): return V7.focus_lay(px, py, h, fx, fy) + (0.0,)

PH = 920
PL, PR = (560, 560, PH, 0.0), (1360, 560, PH, 0.0)
def swing(a, b, t0, t1, deg):          # 左右换位：中途摆一下（sin 包络），落位时角度回 0
    n = 6; return [(t0 + (t1 - t0) * k / n, lerp(a[:3], b[:3], eio(k / n)) + (deg * math.sin(math.pi * k / n),)) for k in range(n + 1)]
def keys_at(keys, t):
    if t <= keys[0][0]: return keys[0][1]
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t < t1:
            if t1 - t0 < 0.4: return lerp(a, b, (t - t0) / (t1 - t0))      # swing 的细分段：线性，整体已是缓动
            return lerp(a, b, eio((t - t0) / (t1 - t0)))
    return keys[-1][1]
def lin_swing(a, b, t0, t1, deg):
    ks = swing(a, b, t0, t1, deg); return ks

MAIN_KEYS = ([(0.0, (2250, 560, PH, -14.0)), (0.75, PR)] +
    [(6.3, PR)] + lin_swing(PR, PL, 6.6, 7.5, 5) +                                   # → 发现
    [(10.0, PL), (10.7, F(281, 556, 1500, 700, 640)), (11.6, F(281, 556, 1500, 700, 640)), (12.4, PL)] +
    lin_swing(PL, PR, 12.4, 13.3, -5) +                                              # → 导航
    [(17.9, PR)] + lin_swing(PR, PL, 18.1, 19.0, 5) +                                # → 故事
    [(19.4, PL), (20.2, (600, 760, 1320, 0.0)), (22.2, (600, 760, 1320, 0.0)), (22.7, PL)] +
    lin_swing(PL, PR, 22.7, 23.6, -5) +                                              # → 美食
    [(25.1, PR), (25.8, F(201, 394, 1250, 1360, 560)), (28.4, F(201, 394, 1250, 1360, 560)), (29.0, PR)] +
    lin_swing(PR, PL, 29.0, 29.9, 5) +                                               # → 解锁
    [(29.9, PL), (30.4, F(206, 325, 1500, 600, 560)), (31.0, F(206, 325, 1500, 600, 560)), (31.5, F(201, 150, 1500, 600, 230)),
     (33.6, F(201, 760, 1500, 600, 880)), (34.2, PL)] +
    lin_swing(PL, PR, 34.2, 35.1, -5) +                                              # → 合影
    [(38.4, PR), (38.9, (1360, 760, PH, 0.0)), (38.91, (560, 1500, PH, 0.0)), (39.8, PL),      # 拍完手机退场；留言卡手机升起
     (45.0, PL)] + lin_swing(PL, PR, 45.0, 45.9, -5) +                              # → 日记
    [(50.7, PR), (50.71, (560, 1500, PH, 0.0)), (54.4, (560, 1500, PH, 0.0)), (55.2, PL), (60.0, PL), (60.6, (560, 1600, PH, 0.0))])
ALPHA_KEYS = [(0.0, (1.0,)), (38.4, (1.0,)), (38.9, (0.0,)), (39.2, (0.0,)), (39.5, (1.0,)),
              (49.9, (1.0,)), (50.5, (0.0,)), (54.4, (0.0,)), (54.8, (1.0,)), (60.0, (1.0,)), (60.5, (0.0,))]

MAIN = [
    (0.00, 3.00, 6.30, 8.00),       # 「人類，你終於來啦！」
    (3.00, 5.50, 8.40, 11.60),      # 「聽說你想逛逛地道的香港？」→ 冰室
    (5.50, 6.50, 16.60, 17.80),     # 「跟上 Lucky」（点）
    (6.50, 8.50, 23.00, 25.05),     # 地图（跳过白雾）；点地点
    (8.50, 11.00, 25.05, 27.90),    # 发现卡；推近；点「喵，出發」
    (11.00, 12.50, 27.90, 29.60),   # 计算路线
    (12.50, 15.50, 32.60, 36.50),   # 导航（跳过 29.6–32.6 路线错位）
    (15.50, 18.00, 45.10, 48.30),   # 快到了 → 到达；点锁
    (18.00, 20.00, 52.60, 55.20),   # 故事开场
    (20.00, 22.50, 59.60, 62.80),   # 故事卡
    (22.50, 24.50, 64.40, 66.60),   # 美食卡
    (24.50, 26.00, 66.60, 68.15),   # 点翻面
    (26.00, 29.00, 68.15, 71.00),
    (29.00, 30.50, 73.30, 75.25),   # 解锁；点开
    (30.50, 34.00, 75.25, 78.80),   # 留言板往下浏览；点「去拍照打卡」
    (34.00, 34.50, 78.90, 79.50),
    (34.50, 37.00, 79.50, 82.45),   # 取景（音乐停顿）
    (37.00, 38.50, 82.50, 84.30),   # 咔嚓（重拍）→ 照片
    (39.00, 40.70, 86.40, 87.60),   # 留言卡（照片贴上）
    (40.70, 43.70, 87.60, 91.40),   # 打字
    (43.70, 44.50, 96.25, 97.25),   # 点「完成卡片」
    (44.50, 45.50, 97.30, 98.60),
    (45.50, 46.30, 102.40, 103.20), # 点日记
    (46.30, 47.50, 103.25, 104.80),
    (47.50, 48.30, 106.60, 107.40), # 结束今天
    (48.30, 49.90, 107.40, 109.45), # 结束并生成
    (49.90, 51.00, 109.50, 110.90),
]
WALL = [(54.40, 56.50, 3.90, 5.80), (56.50, 58.50, 7.40, 9.40), (58.50, 60.50, 11.00, 13.00)]

# ---------------- 美食卡：屏幕里自己翻面，盖掉录屏的翻面重影 ----------------
FLIP0, FLIP1, BACK_END = 68.15, 68.62, 71.3
def food_fix(im, rt):
    if not (FLIP0 <= rt <= BACK_END): return im
    bx, by, bw, bh = [int(v * 2) for v in BOX["food"]]
    if rt < FLIP1:
        a = np.asarray(im)
        edge = np.concatenate([a[by - 8:by - 2, bx:bx + bw].reshape(-1, 3), a[by + bh + 2:by + bh + 8, bx:bx + bw].reshape(-1, 3)])
        im.paste(tuple(int(v) for v in np.median(edge, 0)), (bx - 2, by - 2, bx + bw + 2, by + bh + 2))
        p = (rt - FLIP0) / (FLIP1 - FLIP0); card = FRONT if p < 0.5 else BACK
        sx = max(0.02, abs(math.cos(math.pi * p))); c = card.resize((max(2, int(bw * sx)), bh), Image.LANCZOS)
        im.paste(c, (bx + (bw - c.width) // 2, by), c)
    else:
        b = BACK.resize((bw, bh), Image.LANCZOS); im.paste(b, (bx, by), b)
    return im

# ---------------- 文案：绿行 + 红行（浅绿高亮条），逐字弹入；红色“喊话” ----------------
_chars = {}
def glyph(c, size, col):
    k = (c, size, col)
    if k not in _chars:
        f = ImageFont.truetype(FB, size); w = max(8, int(f.getlength(c)) + 8)
        im = Image.new("RGBA", (w, int(size * 1.3)), (0, 0, 0, 0)); ImageDraw.Draw(im).text((4, int(size * 0.08)), c, font=f, fill=col + (255,))
        _chars[k] = im
    return _chars[k]

class Copy:
    """lines: [(文字, 'g'|'r')]；红行带高亮条。align: left/right（贴中线）。"""
    def __init__(self, t_in, t_out, lines, x, y=None, align="left", size=140):
        self.t_in, self.t_out, self.x, self.align, self.size = t_in, t_out, x, align, size
        self.rows = []; yy = 0
        for text, kind in lines:
            sz = size if kind == "g" else int(size * 0.9)
            col = GREEN if kind == "g" else RED
            f = ImageFont.truetype(FB, sz); xs = []; xx = 0
            for c in text: xs.append(xx); xx += f.getlength(c) + sz * 0.06
            self.rows.append((text, sz, col, xs, xx, yy, kind)); yy += int(sz * 1.22)
        self.h = yy; self.y = y if y is not None else 430 - yy // 2
    def draw(self, fr, t):
        if t < self.t_in or t > self.t_out + 0.35: return
        out = eo((t - self.t_out) / 0.3); dy = -24 * out; A = 1 - out
        n0 = 0
        for text, sz, col, xs, wd, yy, kind in self.rows:
            x0 = self.x - (wd if self.align == "right" else 0); y0 = self.y + yy + dy
            if kind == "r":                                         # 高亮条从左往右刷出来
                k = eo((t - (self.t_in + 0.06 * (n0 + len(text)) + 0.05)) / 0.35)
                if k > 0:
                    bar = Image.new("RGBA", (int((wd + 30) * k), int(sz * 0.42)), HL + (int(215 * A),))
                    paste(fr, bar, x0 - 15, y0 + sz * 0.72)
            for i, c in enumerate(text):
                p = (t - (self.t_in + 0.06 * (n0 + i))) / 0.28
                if p <= 0: continue
                g = glyph(c, sz, col); sc = 1 + 0.35 * (1 - eo(p))
                gi = g if sc < 1.01 else g.resize((int(g.width * sc), int(g.height * sc)), Image.LANCZOS)
                paste(fr, fade(gi, eo(p, 2) * A), x0 + xs[i] - (gi.width - g.width) / 2, y0 - (gi.height - g.height) / 2)
            n0 += len(text)

class Shout:
    """红色斜体小喊话（喵～出发！/咔嚓！）：一次弹出，轻微回弹，不乱跳。"""
    def __init__(self, t_in, t_out, text, x, y, rot=-6, size=104):
        f = ImageFont.truetype(FB, size); w = int(f.getlength(text) + size * 0.1 * len(text)) + 20
        im = Image.new("RGBA", (w, int(size * 1.35)), (0, 0, 0, 0)); d = ImageDraw.Draw(im); xx = 8
        for c in text: d.text((xx, int(size * 0.1)), c, font=f, fill=RED + (255,)); xx += f.getlength(c) + size * 0.1
        self.im = im.rotate(rot, resample=Image.BICUBIC, expand=True); self.t_in, self.t_out, self.x, self.y = t_in, t_out, x, y
    def draw(self, fr, t):
        if t < self.t_in or t > self.t_out + 0.3: return
        p = (t - self.t_in) / 0.35; q = min(1, p); c1 = 1.3; c3 = c1 + 1
        sc = 0.5 + 0.5 * (1 + c3 * (q - 1) ** 3 + c1 * (q - 1) ** 2)
        a = eo(min(1, p * 2)) * (1 - eo((t - self.t_out) / 0.3))
        im = self.im.resize((max(2, int(self.im.width * sc)), max(2, int(self.im.height * sc))), Image.LANCZOS)
        paste(fr, fade(im, a), self.x - im.width / 2, self.y - im.height / 2)

CL, CR = 150, 920                # 手机在右 → 文案在左（x=150）；手机在左 → 文案在右（x=920）；都左对齐，参考片的版式
TEXT = [
    Copy(0.6, 2.8, [("喂！人类！", "g"), ("你终于来啦～", "r")], CL),
    Copy(3.1, 6.2, [("跟本喵", "g"), ("逛老香港！", "r")], CL),
    Copy(8.0, 10.2, [("走着走着，", "g"), ("撞见老地方！", "r")], CR),
    Shout(11.0, 12.3, "喵～出发！", 1380, 430, size=130),
    Copy(13.4, 17.8, [("跟着指引", "g"), ("走走走～", "r")], CL),
    Copy(19.2, 22.4, [("到啦！", "g"), ("听本喵讲古～", "r")], CR + 120),
    Copy(23.8, 28.6, [("翻开美食卡", "g"), ("原来是菠萝油！", "r")], CL, y=150),
    Copy(30.6, 34.0, [("解锁！", "g"), ("看看谁来过", "r")], CR + 80),
    Copy(35.2, 38.3, [("和本喵", "g"), ("合个影", "r")], CL),
    Shout(37.0, 38.5, "咔嚓！", 640, 760, rot=-8, size=150),
    Copy(40.2, 44.8, [("留句话给", "g"), ("下一个人类", "r")], CR),
    Copy(51.0, 54.2, [("走过的路", "g"), ("自动变日记", "r")], CL),
    Copy(55.0, 59.8, [("越走越多，", "g"), ("冰室慢慢贴满！", "r")], CR - 40, y=130, size=120),
]

# ---------------- 点缀：导航速度线、美食卡贴纸、收集墙一排卡/造型 ----------------
def speed_lines(fr, t):
    if not (12.9 <= t <= 18.1): return
    a = min(eo((t - 12.9) / 0.4), 1 - eo((t - 17.7) / 0.4)); ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    rng = np.random.RandomState(7)
    for i in range(9):
        y = 120 + i * 105 + rng.randint(-20, 20); L = rng.randint(140, 320); sp = rng.uniform(260, 420)
        x = (W - ((t * sp + rng.randint(0, 1600)) % (W + 400))) - 200
        if 1100 < x < 1700 and 150 < y < 960: continue          # 不压手机
        d.line((x, y, x + L, y), fill=RED + (int(110 * a),), width=3)
    fr.alpha_composite(ov)

def sticker(img, w, rot):
    im = img.resize((w, int(w * img.height / img.width)), Image.LANCZOS)
    return im.rotate(rot, resample=Image.BICUBIC, expand=True)
CARD_F = {n: asset(f"card_{n}.png") for n in ["butter", "redbean", "milk", "rollnoodle"]}
LUCKY = {n: asset(f"lucky_{n}.png") for n in ["chef", "coffee", "discovery", "scholar", "taste"]}
EMO = {n: asset(f"emo_{n}.png") for n in ["yay", "wink", "love", "happy"]}
FOOD_STK = [(sticker(CARD_F["redbean"], 200, 10), 300, 820, 24.4), (sticker(CARD_F["butter"], 190, -8), 520, 860, 24.6),
            (sticker(CARD_F["milk"], 180, 6), 740, 830, 24.8)]
def pop_in(fr, im, x, y, t, t0, t1, bob=True):
    if t < t0 or t > t1 + 0.3: return
    p = (t - t0) / 0.4; q = min(1, p); c1 = 1.2; c3 = c1 + 1
    sc = 0.4 + 0.6 * (1 + c3 * (q - 1) ** 3 + c1 * (q - 1) ** 2); a = eo(min(1, p * 2)) * (1 - eo((t - t1) / 0.3))
    by = 6 * math.sin((t - t0) * 2.4) if bob else 0
    c = im.resize((max(2, int(im.width * sc)), max(2, int(im.height * sc))), Image.LANCZOS)
    paste(fr, fade(c, a), x - c.width / 2, y - c.height / 2 + by)
COLL_FOOD = [sticker(CARD_F[n], 150, r) for n, r in [("butter", -4), ("redbean", 3), ("milk", -2), ("rollnoodle", 4)]]
COLL_LUCKY = [sticker(LUCKY[n], 150, 0) for n in ["chef", "coffee", "discovery", "scholar"]]
def collection(fr, t):
    for i, im in enumerate(COLL_FOOD): pop_in(fr, im, 980 + i * 190, 720, t, 56.6 + 0.12 * i, 58.4, bob=False)
    for i, im in enumerate(COLL_LUCKY): pop_in(fr, im, 980 + i * 190, 720, t, 58.7 + 0.12 * i, 59.8, bob=False)

LOGO = asset("logo.png")
LOGO_S = LOGO.resize((180, int(180 * LOGO.height / LOGO.width)), Image.LANCZOS)

# ---------------- 片尾（参考片的样子：大 logo + 口号 + 贴纸 + 二维码） ----------------
def new_qr():
    q = qrcode.QRCode(border=1, box_size=10); q.add_data(URL); q.make(fit=True)
    return q.make_image(fill_color=(40, 32, 26), back_color=(255, 255, 255)).convert("RGBA").resize((190, 190), Image.NEAREST)
QR = new_qr()
LOGO_B = LOGO.resize((760, int(760 * LOGO.height / LOGO.width)), Image.LANCZOS)
_f = ImageFont.truetype(FB, 86); TAG = Image.new("RGBA", (900, 120), (0, 0, 0, 0)); ImageDraw.Draw(TAG).text((450, 60), "跟着猫，逛香港！", font=_f, fill=RED + (255,), anchor="mm")
_u = ImageFont.truetype(FE, 30); URLIM = Image.new("RGBA", (700, 50), (0, 0, 0, 0)); ImageDraw.Draw(URLIM).text((350, 25), URL.replace("https://", ""), font=_u, fill=(130, 100, 80, 255), anchor="mm")
_s = ImageFont.truetype(FB, 34); SCAN = Image.new("RGBA", (260, 60), (0, 0, 0, 0)); ImageDraw.Draw(SCAN).text((250, 30), "扫码开玩 →", font=_s, fill=GREEN + (255,), anchor="rm")
OUT_STK = [(LUCKY["chef"], 240, -6, 300, 300), (LUCKY["coffee"], 230, 5, 1620, 280), (LUCKY["discovery"], 240, 4, 260, 800),
           (LUCKY["scholar"], 220, -5, 1500, 700), (EMO["yay"], 150, 0, 560, 140), (EMO["love"], 140, 0, 1350, 120), (EMO["wink"], 130, 0, 700, 950)]
OUT_STK = [(sticker(im, w, r), x, y) for im, w, r, x, y in OUT_STK]
def outro(fr, t):
    t0 = 60.3
    if t < t0: return
    pop_in(fr, LOGO_B, 960, 330, t, t0, 99, bob=False)
    a = eo((t - t0 - 0.5) / 0.4); paste(fr, fade(TAG, a), 960 - 450, 520 + 14 * (1 - a))
    paste(fr, fade(URLIM, eo((t - t0 - 0.8) / 0.4)), 960 - 350, 640)
    for i, (im, x, y) in enumerate(OUT_STK): pop_in(fr, im, x, y, t, t0 + 0.5 + 0.25 * i, 99)
    qa = eo((t - t0 - 1.2) / 0.4); paste(fr, fade(SCAN, qa), 1470 - 260 - 20, 880 + 65); paste(fr, fade(QR, qa), 1500, 850)

# ---------------- 交互 ----------------
PHOTO_POP = Pop(lambda t: PHOTO, BOX["photo"], [(38.4, "screen", 0), (39.0, (960, 540, 600), 0), (39.6, (960, 540, 620), 0), (40.4, "screen", NOTE_PHOTO[3])], end_box=NOTE_BOX)
CURSOR = Cursor([(5.95, on_screen(201, 790)), (8.5, on_screen(380, 282)), (11.0, on_screen(281, 556)), (18.0, on_screen(201, 572)),
                 (26.0, on_screen(201, 394)), (30.5, on_screen(206, 325)), (34.0, on_screen(200, 352)), (37.0, on_screen(201, 767)),
                 (40.75, on_screen(201, 310)), (44.5, on_screen(205, 738)), (46.25, on_screen(190, 802)), (48.35, on_screen(205, 632)),
                 (49.95, on_screen(268, 483)), (56.55, on_screen(200, 313)), (58.55, on_screen(318, 313))])
V7.DPAGE = (1360, 560, 900); V7.DT_TAP, V7.DT_OUT, V7.DT_START, V7.DT_STEP = 50.1, 54.3, 51.0, 0.5
DIARY = V7.Diary()

class Mid:
    def __init__(self): self.main = Track(RAW, MAIN, food_fix); self.wall = None
    def frame(self, t):
        lay = keys_at(MAIN_KEYS, t); alpha = keys_at(ALPHA_KEYS, t)[0]
        fr = background(t, lay[:2] if alpha > 0.5 else (960, 540))
        scr_img = self.main.at(min(t, 51.0))
        if t >= 54.4:
            if self.wall is None: self.wall = Track(WALLV, WALL)
            scr_img = self.wall.at(t)
        flash = 1 - eo((t - 37.0) / 0.35) if 37.0 <= t < 37.35 else 0
        if flash > 0: scr_img = Image.blend(scr_img, Image.new("RGB", scr_img.size, (255, 255, 255)), flash)
        speed_lines(fr, t)
        for im, x, y, t0 in FOOD_STK: pop_in(fr, im, x, y, t, t0, 28.6)
        scr = draw_phone(fr, scr_img, lay, alpha)
        PHOTO_POP.draw(fr, t, scr); DIARY.draw(fr, t, scr); collection(fr, t)
        if t < 60.3: paste(fr, fade(LOGO_S, min(1, t / 0.4) * (1 - eo((t - 59.9) / 0.3))), 30, 22)
        for c in TEXT: c.draw(fr, t)
        outro(fr, t)
        if abs(lay[3]) < 0.05: CURSOR.draw(fr, t, scr)
        if flash > 0: fr = Image.blend(fr, Image.new("RGBA", (W, H), (255, 255, 255, 255)), 0.5 * flash)
        return fr

def main(t_from=0.0, t_to=TOTAL, out=OUT):
    w = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                          "-c:v", "libx264", "-crf", "15", "-preset", "medium", "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    mid = Mid()
    for n in range(int(round(TOTAL * FPS))):
        t = n / FPS
        if t >= t_to: break
        img = mid.frame(t)
        if t < t_from - 1e-6: continue
        w.stdin.write(img.convert("RGB").tobytes())
        if n % 150 == 0: print(f"{t:.1f}s", flush=True)
    w.stdin.close(); w.wait()
    if t_from == 0 and t_to >= TOTAL:            # 配乐：主体 + 结尾乐句（同拍相位拼接），结尾淡出
        tmp = out + ".tmp.mp4"; os.replace(out, tmp)
        fc = (f"[1:a]atrim={BGM_OFF}:{BGM_OFF + TAIL_AT + 0.08},asetpts=PTS-STARTPTS[a0];"
              f"[2:a]atrim={TAIL_SRC}:{TAIL_SRC + TOTAL - TAIL_AT + 0.5},asetpts=PTS-STARTPTS[a1];"
              f"[a0][a1]acrossfade=d=0.08:c1=tri:c2=tri,atrim=0:{TOTAL},afade=t=in:d=0.1,afade=t=out:st={TOTAL - 1.2}:d=1.2,volume=0.9[a]")
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", tmp, "-i", BGM, "-i", BGM, "-filter_complex", fc,
                        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", out], check=True)
        os.remove(tmp)
    print(out)

if __name__ == "__main__":
    if len(sys.argv) > 2: main(float(sys.argv[1]), float(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else OUT)
    else: main()
