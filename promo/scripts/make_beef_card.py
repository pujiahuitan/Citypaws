#!/usr/bin/env python3
"""用用户提供的牛肉治卡（正面→翻面→背面）重做录屏里的美食卡片段。
录屏中西港城美食卡先显示了错误的「華篤治/傳世」混合卡（index_wm 演示改动导致），
这里取录屏中正确卡片那一帧作底（模糊背景、气泡、Lucky、完成按钮），
把卡片区域补成背景，再逐帧合成：弹出 → 正面停留 → 水平翻转 → 背面停留。
输出 promo/video/screens/beef-card-flip.mp4（804x1748, 30fps）
用法：python3 promo/scripts/make_beef_card.py
"""
import os, subprocess, math
import numpy as np
from PIL import Image
from scipy import ndimage as nd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "promo/video/screens/app-flow-westernmarket.mp4")
CARDS = os.path.join(ROOT, "promo/user/cards")
OUT = os.path.join(ROOT, "promo/video/screens/beef-card-flip.mp4")
BASE_T = 68.5                      # 录屏中显示正确卡片的时刻
X0, Y0, X1, Y1 = 62, 386, 742, 1190  # 卡片在 804x1748 画面中的位置
FPS = 30
POP, FRONT, FLIP, BACK = 0.35, 1.7, 0.6, 2.3

def base_frame():
    p = subprocess.run(["ffmpeg", "-loglevel", "error", "-ss", str(BASE_T), "-i", RAW, "-frames:v", "1",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(p, np.uint8).reshape(1748, 804, 3).astype(np.float32)

def cat_mask(a):
    """Lucky 贴纸（白色描边）压在卡片右上角：白描边闭合后填洞，取最大连通块。"""
    y0, y1, x0, x1 = 220, 440, 540, 804
    white = a[y0:y1, x0:x1].min(axis=2) > 215
    filled = nd.binary_fill_holes(nd.binary_closing(white, iterations=2))
    lab, n = nd.label(filled)
    k = 1 + int(np.argmax(nd.sum(filled, lab, range(1, n + 1))))
    m = np.zeros(a.shape[:2], bool)
    m[y0:y1, x0:x1] = nd.binary_dilation(lab == k, iterations=1)
    return m

def fill_card_area(a, cat):
    """卡片区域用周围模糊背景做归一化卷积填充（背景本身就是高斯模糊，过渡自然）。"""
    hole = np.zeros(a.shape[:2], bool); hole[Y0 - 20:Y1 + 22, :] = True   # 整条横带：连同原卡的投影/暗角一起抹掉
    hole &= ~cat
    bright = nd.binary_dilation(a.min(axis=2) > 180, iterations=8)   # 气泡、猫贴纸等浅色 UI 不参与取色
    w = (~hole & ~bright).astype(np.float32)
    out = a.copy()
    for sg in (220, 90, 35):          # 由粗到细：大尺度保证填满，小尺度贴近边缘颜色
        num = np.stack([nd.gaussian_filter(a[..., c] * w, sg) for c in range(3)], -1)
        den = nd.gaussian_filter(w, sg)[..., None]
        ok = (den[..., 0] > (1e-4 if sg == 220 else 0.15)) & hole
        out[ok] = (num / np.maximum(den, 1e-9))[ok]
    return out

def main():
    a = base_frame(); cat = cat_mask(a)
    bg = fill_card_area(a, cat)
    cw, ch = X1 - X0, Y1 - Y0; cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
    front = Image.open(os.path.join(CARDS, "beef-front.webp")).convert("RGBA").resize((cw, ch), Image.LANCZOS)
    back = Image.open(os.path.join(CARDS, "beef-back.webp")).convert("RGBA").resize((cw, ch), Image.LANCZOS)
    bgI = Image.fromarray(np.clip(bg, 0, 255).astype(np.uint8))
    catI = Image.fromarray(a.astype(np.uint8)); catM = Image.fromarray((cat * 255).astype(np.uint8))
    total = POP + FRONT + FLIP + BACK
    proc = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "804x1748",
                             "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "14", "-preset", "fast",
                             "-pix_fmt", "yuv420p", OUT], stdin=subprocess.PIPE)
    for i in range(int(round(total * FPS))):
        t = i / FPS; fr = bgI.copy()
        if t < POP:                                   # 弹出：缩放 0.88→1，淡入
            k = t / POP; e = 1 - (1 - k) ** 3
            sx = sy = 0.88 + 0.12 * e; img, alpha = front, e
        elif t < POP + FRONT:
            sx = sy = 1; img, alpha = front, 1
        elif t < POP + FRONT + FLIP:                  # 翻面：x 方向按 cos 压缩，过半换背面，轻微抬起
            k = (t - POP - FRONT) / FLIP; ang = math.pi * (0.5 - 0.5 * math.cos(math.pi * k))
            sx = max(abs(math.cos(ang)), 0.02); sy = 1 + 0.04 * math.sin(ang)
            img, alpha = (front if ang < math.pi / 2 else back), 1
        else:
            sx = sy = 1; img, alpha = back, 1
        w, h = max(2, int(cw * sx)), int(ch * sy)
        c = img.resize((w, h), Image.LANCZOS)
        if alpha < 1:
            c.putalpha(c.getchannel("A").point(lambda v: int(v * alpha)))
        fr.paste(c, (int(cx - w / 2), int(cy - h / 2)), c)
        fr.paste(catI, (0, 0), catM)                  # Lucky 永远在卡片上面
        proc.stdin.write(fr.convert("RGB").tobytes())
    proc.stdin.close(); proc.wait()
    print(OUT, f"{total:.2f}s")

if __name__ == "__main__":
    main()
