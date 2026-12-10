#!/usr/bin/env python3
"""「與 Lucky 合照打卡」拍立得片段：照片换成用户实拍里冰室中的 Lucky（小猫原样，不生成）。
版式照原片：拍立得 + 左边牛肉治贴纸 + 右上 Lucky 贴纸 + 「時光貓跡」+ 日期；背景是冰室虚化。
输出 promo/video/clips/photo-polaroid.mp4（1920x1080, 30fps）
用法：python3 promo/scripts/make_photo.py
"""
import os, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "promo/user/宣传30s_1080p.mp4")
OUT = os.path.join(ROOT, "promo/video/clips/photo-polaroid.mp4")
FT = os.path.join(ROOT, "assets/fonts/df-yankai-simp-trad-w9.ttf")
FB = os.path.join(ROOT, "assets/fonts/df-kaiti-w5-a.ttf")
PHOTO_T, BG_T = 19.7, 19.7
W, H, FPS, DUR = 1920, 1080, 30, 3.2

def frame(t):
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(t), "-i", SRC, "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                       capture_output=True, check=True).stdout
    return Image.frombytes("RGB", (W, H), p)

def outlined(im, r=9):
    """贴纸白边 + 轻投影。"""
    a = im.getchannel("A")
    big = Image.new("RGBA", (im.width + 4 * r, im.height + 4 * r), (0, 0, 0, 0))
    a2 = Image.new("L", big.size, 0); a2.paste(a, (2 * r, 2 * r))
    edge = a2.filter(ImageFilter.MaxFilter(2 * r + 1)).filter(ImageFilter.GaussianBlur(1))
    sh = edge.filter(ImageFilter.GaussianBlur(8)).point(lambda v: v * 0.35)
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    out.paste((40, 28, 20, 255), (4, 8), sh)
    out.paste((255, 253, 248, 255), (0, 0), edge)
    out.alpha_composite(im, (2 * r, 2 * r))
    return out

def polaroid():
    ph = frame(PHOTO_T).crop((470, 30, 1430, 1066)).resize((580, 626), Image.LANCZOS)
    pw, phh = 580 + 64, 626 + 32 + 118
    card = Image.new("RGBA", (pw + 60, phh + 60), (0, 0, 0, 0))
    sd = Image.new("L", card.size, 0); ImageDraw.Draw(sd).rounded_rectangle((34, 42, 34 + pw, 42 + phh), 14, fill=120)
    card.paste((30, 22, 16, 255), (0, 0), sd.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(card)
    d.rounded_rectangle((30, 30, 30 + pw, 30 + phh), 14, fill=(250, 246, 236, 255))
    card.paste(ph, (62, 62))
    d.text((70, 62 + 626 + 58), "時光貓跡", font=ImageFont.truetype(FT, 40), fill=(70, 52, 38, 255), anchor="lm")
    d.text((30 + pw - 40, 62 + 626 + 60), "2026年02月14日", font=ImageFont.truetype(FB, 32), fill=(70, 52, 38, 255), anchor="rm")
    return card.rotate(2.5, resample=Image.BICUBIC, expand=True)

def place(fr, im, cx, cy, s=1.0, alpha=1.0):
    if s <= 0.01 or alpha <= 0: return
    w, h = max(2, int(im.width * s)), max(2, int(im.height * s))
    c = im.resize((w, h), Image.LANCZOS)
    if alpha < 1: c.putalpha(c.getchannel("A").point(lambda v: int(v * alpha)))
    fr.alpha_composite(c, (int(cx - w / 2), int(cy - h / 2)))

def pop(t, t0, d=0.45):
    """回弹缩放：0 → 1.08 → 1。"""
    k = (t - t0) / d
    if k <= 0: return 0.0
    if k >= 1: return 1.0
    return 1 + 1.6 * math.pow(k - 1, 3) + 0.6 * math.pow(k - 1, 2) if k > 0.0 else 0

def main():
    bg = frame(BG_T).filter(ImageFilter.GaussianBlur(22)).convert("RGBA")
    bg = Image.alpha_composite(bg, Image.new("RGBA", (W, H), (250, 240, 222, 50)))
    pol = polaroid()
    sand = outlined(Image.open(os.path.join(ROOT, "assets/diary/stickers/sandwich.png")).convert("RGBA").resize((330, 266), Image.LANCZOS))
    cat = Image.open(os.path.join(ROOT, "assets/story/memo-school/memo-cat-sticker.webp")).convert("RGBA"); cat.thumbnail((310, 310), Image.LANCZOS)
    cat = cat.rotate(-8, resample=Image.BICUBIC, expand=True)
    proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                             "-c:v", "libx264", "-crf", "15", "-preset", "fast", "-pix_fmt", "yuv420p", OUT], stdin=subprocess.PIPE)
    for i in range(int(DUR * FPS)):
        t = i / FPS; fr = bg.copy()
        k = min(1, t / 0.45); e = 1 - (1 - k) ** 3
        place(fr, pol, 960, 540 + 40 * (1 - e), 0.88 + 0.12 * e, e)
        place(fr, sand, 560, 600, pop(t, 0.45), 1)
        place(fr, cat, 1390, 300, pop(t, 0.65), 1)
        if t < 0.25:   # 快门闪白
            fr = Image.alpha_composite(fr, Image.new("RGBA", (W, H), (255, 255, 255, int(230 * (1 - t / 0.25)))))
        proc.stdin.write(fr.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait(); print(OUT)

if __name__ == "__main__":
    main()
