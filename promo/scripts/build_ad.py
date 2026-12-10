#!/usr/bin/env python3
"""CityPaws 产品广告（基于用户的 citypaws-ad.mp4 重做）。
保留：节拍顺序、Lucky 口吻的大标题、手机左右交替的交互切换、原配乐（36 秒）。
改进：App 画面全部换成 804x1748 高清录屏；去掉逐字拖影、斜飞红线、»×3 徽章、3D 翻转手机、弹跳贴纸；
     每一拍加「功能标签 + 一句清楚的功能说明」；结尾二维码换成公网地址（原片二维码是局域网地址）。
用法：python3 promo/scripts/build_ad.py
"""
import os, subprocess, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import qrcode

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = os.path.join(ROOT, "promo", "video")
BUILD = os.path.join(V, "build_ad"); os.makedirs(BUILD, exist_ok=True)
RAW = os.path.join(V, "screens", "app-flow-raw.mp4")            # 理工大学路线高清录屏
WALL = os.path.join(V, "screens", "app-flow-wall-polyu.mp4")     # 收集墙：地点/美食/Lucky 图鉴
AD = os.path.join(ROOT, "promo", "user", "citypaws-ad.mp4")      # 用户原片（取配乐）
OUT = os.path.join(V, "CityPaws_ad_v2_16x9.mp4")
URL = "citypaws-rho.vercel.app"
FT = os.path.join(ROOT, "assets/fonts/df-yankai-simp-trad-w9.ttf")
FB = os.path.join(ROOT, "assets/fonts/df-kaiti-w5-a.ttf")
LOGO = os.path.join(ROOT, "assets/onboarding/citypawslogo.png")
W, H, FPS, TOTAL = 1920, 1080, 30, 36.0
GREEN, RED, BROWN, CREAM = (47, 72, 52), (184, 67, 47), (107, 78, 55), (248, 241, 227)
SW, SH = 412, 896                     # 屏幕显示尺寸（录屏 804x1748 等比缩小）
BEZ = 14

# 每一拍：开始, 结束, 手机在哪边, 录屏片段[(源, a, b, 倍速)], 功能标签, 标题行[(字, 颜色)], 说明
B = [
    (0.0, 2.6, "R", [(RAW, 8.0, 11.0, 1.15)], "认识 Lucky", [("喂！人类！", GREEN), ("你终于来啦～", RED)],
     "打开 CityPaws，猫店长 Lucky\n陪你开始一场香港城市漫步"),
    (2.6, 4.6, "L", [(RAW, 13.0, 17.5, 2.25)], "认识 Lucky", [("本喵带你", GREEN), ("逛香港！", RED)],
     "Lucky 想在香港开一家冰室，\n跟着它找回老香港的味道"),
    (4.6, 7.6, "R", [(RAW, 23.0, 24.4, 1.0), (RAW, 25.3, 29.5, 2.6)], "发现地点", [("附近藏着", GREEN), ("老地方？", RED), ("喵～出发", RED)],
     "地图自动发现身边的历史地点，\n点「出发」就能前往"),
    (7.6, 9.6, "L", [(RAW, 30.5, 47.5, 8.5)], "步行导航", [("走走走～", GREEN)],
     "实时步行导航，距离和方向一目了然"),
    (9.6, 12.0, "R", [(RAW, 48.5, 50.0, 1.0), (RAW, 54.0, 57.5, 3.5)], "到达解锁", [("到啦！", GREEN), ("先啃个菠萝油", RED)],
     "抵达地点自动解锁，\nLucky 的小剧场随之上演"),
    (12.0, 14.2, "L", [(RAW, 59.0, 64.0, 2.27)], "地点故事", [("听本喵", GREEN), ("讲古～", RED)],
     "解锁地点故事卡：\n老照片、年代和这里的往事"),
    (14.2, 17.0, "R", [(RAW, 65.6, 71.2, 2.0)], "美食卡", [("集卡！", GREEN), ("翻面还有彩蛋", RED)],
     "每个地点收集一张港式美食卡，\n翻面看食物的来历"),
    (17.0, 20.0, "L", [(RAW, 79.0, 85.0, 2.0)], "打卡拍照", [("和本喵", GREEN), ("合个影 咔嚓！", RED)],
     "打卡拍照，\nLucky 会出现在你的照片里"),
    (20.0, 22.8, "R", [(RAW, 86.0, 97.0, 3.93)], "写留言", [("留句话给", GREEN), ("下一个人类", RED)],
     "写下当下的心情，\n再贴上 Lucky 表情贴纸"),
    (22.8, 24.6, "L", [(RAW, 98.0, 101.0, 1.67)], "留言板", [("大家都", GREEN), ("来过这里！", RED)],
     "留言板：看看其他人\n在同一个地方留下的故事"),
    (24.6, 28.2, "R", [(RAW, 103.3, 104.8, 1.0), (RAW, 110.5, 116.5, 2.85)], "漫步日记", [("走过的路", GREEN), ("自动变日记", RED)],
     "一天结束，路线、照片和美食\n自动整理成漫步日记"),
    (28.2, 31.4, "L", [(WALL, 3.4, 14.4, 3.44)], "收集墙", [("集齐本喵", GREEN), ("全部造型！", RED)],
     "收集墙：地点、美食、Lucky 造型\n三本图鉴等你集满"),
]
END0 = 31.4

def ff(*a):
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", *a], check=True)

def ease(x):  # ease-in-out cubic
    x = min(1, max(0, x)); return 4 * x ** 3 if x < 0.5 else 1 - (-2 * x + 2) ** 3 / 2

def eout(x):
    x = min(1, max(0, x)); return 1 - (1 - x) ** 3

# ---------- 素材 ----------
def screen_track():
    """把每一拍的录屏片段拼成一条 412x896 的屏幕轨（拍与拍之间直接切，切点藏在手机移动中）。"""
    out = os.path.join(BUILD, "screen.mp4"); fl, ins, k, idx = [], [], 0, {}
    srcs = []
    for b in B:
        for (src, a, e, s) in b[3]:
            if src not in idx: idx[src] = len(srcs); srcs.append(src)
    for bi, b in enumerate(B):
        segs = []
        for (src, a, e, s) in b[3]:
            fl.append(f"[{idx[src]}:v]trim={a}:{e},setpts=(PTS-STARTPTS)/{s},fps={FPS},scale={SW}:{SH}:flags=lanczos,setsar=1[p{k}]"); segs.append(f"[p{k}]"); k += 1
        d = b[1] - b[0]
        fl.append("".join(segs) + f"concat=n={len(segs)}:v=1:a=0,tpad=stop_mode=clone:stop_duration=5,trim=0:{d:.4f},setpts=PTS-STARTPTS[b{bi}]")
        ins.append(f"[b{bi}]")
    fl.append("".join(ins) + f"concat=n={len(B)}:v=1:a=0[o]")
    args = []
    for s in srcs: args += ["-i", s]
    ff(*args, "-filter_complex", ";".join(fl), "-map", "[o]", "-c:v", "libx264", "-crf", "12", "-preset", "fast", "-pix_fmt", "yuv420p", out)
    return out

def background():
    """奶油底 + 手绘街景（褪色、偏暖，越往下越明显），跟原片底纹一致。"""
    st = Image.open(os.path.join(ROOT, "promo/user/bg-street.webp")).convert("RGB").resize((W, H), Image.LANCZOS)
    g = np.array(st.convert("L"), np.float32)[..., None]
    warm = np.array(CREAM, np.float32) * (0.30 + 0.70 * g / 255) * np.array([1.0, 0.93, 0.86], np.float32)          # 线稿转成暖棕色调
    a = np.linspace(0.32, 0.62, H, dtype=np.float32)[:, None, None]       # 上淡下浓
    out = np.array(CREAM, np.float32) * (1 - a) + warm * a
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8)).convert("RGBA")

def glow(cx):
    g = Image.new("L", (W, H), 0)
    ImageDraw.Draw(g).ellipse((cx - 420, 140, cx + 420, 940), fill=70)
    g = g.filter(ImageFilter.GaussianBlur(120))
    im = Image.new("RGBA", (W, H), (255, 252, 244, 0)); im.putalpha(g); return im

def phone_frame():
    pw, ph = SW + 2 * BEZ, SH + 2 * BEZ; pad = 60
    im = Image.new("RGBA", (pw + 2 * pad, ph + 2 * pad), (0, 0, 0, 0))
    sd = Image.new("L", im.size, 0)
    ImageDraw.Draw(sd).rounded_rectangle((pad + 8, pad + 24, pad + pw + 8, pad + ph + 24), 64, fill=95)
    im.paste((60, 42, 30, 255), (0, 0), sd.filter(ImageFilter.GaussianBlur(26)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((pad, pad, pad + pw, pad + ph), 62, fill=(38, 33, 30, 255))
    d.rounded_rectangle((pad + 2, pad + 2, pad + pw - 2, pad + ph - 2), 60, outline=(105, 92, 84, 255), width=2)
    hole = Image.new("L", im.size, 0)
    ImageDraw.Draw(hole).rounded_rectangle((pad + BEZ, pad + BEZ, pad + BEZ + SW, pad + BEZ + SH), 48, fill=255)
    im.putalpha(Image.composite(Image.new("L", im.size, 0), im.getchannel("A"), hole))
    ImageDraw.Draw(im).rounded_rectangle((im.width // 2 - 52, pad + BEZ + 11, im.width // 2 + 52, pad + BEZ + 39), 14, fill=(18, 16, 15, 255))
    smask = hole.crop((pad + BEZ, pad + BEZ, pad + BEZ + SW, pad + BEZ + SH))
    return im, smask, pad + BEZ

def text_block(tag, lines, sub, align):
    """功能标签 + 大标题（多行）+ 说明。返回每个元素的 (图层, 相对位置) 以便分别做淡入。"""
    ft, fb, fg = ImageFont.truetype(FT, 112), ImageFont.truetype(FB, 40), ImageFont.truetype(FB, 30)
    items = []
    # 标签
    tw = int(fg.getlength(tag)); tg = Image.new("RGBA", (tw + 64, 56), (0, 0, 0, 0)); d = ImageDraw.Draw(tg)
    d.rounded_rectangle((0, 0, tw + 63, 55), 28, fill=GREEN + (255,))
    d.text((32, 28), tag, font=fg, fill=(250, 244, 230, 255), anchor="lm"); items.append((tg, 0))
    y = 86
    for i, (s, c) in enumerate(lines):
        lw = int(ft.getlength(s)); im = Image.new("RGBA", (lw + 40, 150), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        if c == RED:   # 浅色马克笔底，静态（不做擦除动画）
            d.rounded_rectangle((0, 84, lw + 24, 128), 8, fill=(226, 205, 170, 170))
        d.text((8, 70), s, font=ft, fill=c + (255,), anchor="lm"); items.append((im, y)); y += 132
    # 说明：自动换行，最宽 640
    rows = sub.split("\n")   # 手动断行，避免把词拆开
    sb = Image.new("RGBA", (740, 30 + 58 * len(rows)), (0, 0, 0, 0)); d = ImageDraw.Draw(sb)
    d.line((4, 6, 90, 6), fill=RED + (255,), width=5)
    for i, r in enumerate(rows): d.text((4, 30 + 58 * i), r, font=fb, fill=BROWN + (255,))
    items.append((sb, y + 22))
    height = y + 22 + sb.height
    return items, height

def end_card():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    lg = Image.open(LOGO).convert("RGBA"); lw = 640; lg = lg.resize((lw, int(lg.height * lw / lg.width)), Image.LANCZOS)
    layers = []
    L = Image.new("RGBA", (W, H), (0, 0, 0, 0)); L.alpha_composite(lg, ((W - lw) // 2, 190)); layers.append(L)
    T = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(T)
    d.text((W // 2, 190 + lg.height + 70), "跟着猫，逛香港！", font=ImageFont.truetype(FT, 84), fill=RED + (255,), anchor="mm")
    d.text((W // 2, 190 + lg.height + 160), "香港城市故事探索 App · 地点故事 · 美食卡 · 漫步日记", font=ImageFont.truetype(FB, 36), fill=BROWN + (255,), anchor="mm")
    layers.append(T)
    Q = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(Q)
    q = qrcode.QRCode(border=2, box_size=10); q.add_data("https://" + URL); q.make(fit=True)
    qi = q.make_image(fill_color=(47, 38, 30), back_color=(255, 252, 245)).convert("RGBA").resize((190, 190), Image.NEAREST)
    d.rounded_rectangle((W - 330, H - 300, W - 100, H - 70), 22, fill=(255, 252, 245, 255), outline=(220, 200, 170, 255), width=2)
    Q.alpha_composite(qi, (W - 310, H - 280))
    d.text((W - 360, H - 200), "扫码开玩 →", font=ImageFont.truetype(FT, 44), fill=GREEN + (255,), anchor="rm")
    d.text((W - 360, H - 140), URL, font=ImageFont.truetype(FB, 30), fill=BROWN + (255,), anchor="rm")
    layers.append(Q)
    st = []
    for f, xy, rot in [("coffee", (330, 640), 6), ("chef", (300, 260), -6), ("discovery", (1590, 250), 5), ("taste", (1570, 600), -5)]:
        s = Image.open(os.path.join(ROOT, f"assets/diary/dex/lucky/{f}.png")).convert("RGBA"); s.thumbnail((260, 260), Image.LANCZOS)
        s = s.rotate(rot, resample=Image.BICUBIC, expand=True); st.append((s, xy))
    return layers, st

# ---------- 合成 ----------
def main():
    scr = screen_track()
    bg = background(); frame, smask, off = phone_frame()
    logo = Image.open(LOGO).convert("RGBA"); logo.thumbnail((210, 120), Image.LANCZOS)
    XR, XL = 1390, 530                              # 手机中心
    TX = {"R": 200, "L": 1000}                      # 文字左边界
    blocks = [text_block(b[4], b[5], b[6], b[2]) for b in B]
    glows = {"R": glow(XR), "L": glow(XL)}
    end_layers, stickers = end_card()
    MOVE = 0.55

    def phone_x(t):
        for i, b in enumerate(B):
            c = XR if b[2] == "R" else XL
            if t < b[1] - MOVE / 2 or i == len(B) - 1:
                if i > 0 and t < b[0] + MOVE / 2:
                    p = XR if B[i - 1][2] == "R" else XL
                    return p + (c - p) * ease((t - (b[0] - MOVE / 2)) / MOVE)
                return c
        return XL

    reader = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-i", scr, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    writer = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                               "-i", AD, "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p",
                               "-c:a", "aac", "-b:a", "192k", "-af", f"afade=out:st={TOTAL - 1.2}:d=1.2", "-t", f"{TOTAL}", "-movflags", "+faststart", OUT],
                              stdin=subprocess.PIPE)
    fsz = SW * SH * 3; last = None
    for i in range(int(TOTAL * FPS)):
        t = i / FPS
        if t < END0:
            buf = reader.stdout.read(fsz)
            if len(buf) == fsz: last = Image.frombytes("RGB", (SW, SH), buf)
        fr = bg.copy()
        bi = next((k for k, b in enumerate(B) if t < b[1]), None)
        # 手机：拍之间横向移动；结尾向下淡出
        if t < END0 + 0.6:
            x = phone_x(t)
            side = "R" if x > (XR + XL) / 2 else "L"
            ga = 1 - eout((t - END0) / 0.6) if t > END0 else 1
            gl = glows[side].copy(); gl.putalpha(gl.getchannel("A").point(lambda v: int(v * ga))); fr.alpha_composite(gl)
            ph = frame.copy(); ph.paste(last, (off, off), smask)
            dy = int(160 * eout((t - END0) / 0.6)) if t > END0 else 0
            if ga < 1: ph.putalpha(ph.getchannel("A").point(lambda v: int(v * ga)))
            fr.alpha_composite(ph, (int(x - ph.width / 2), int((H - ph.height) / 2) + dy))
        # 文字：每一拍各元素依次淡入上移；拍尾淡出
        if bi is not None:
            b = B[bi]; items, hgt = blocks[bi]; tx = TX[b[2]]; ty = (H - hgt) // 2 + 10
            for k, (im, yy) in enumerate(items):
                t0 = b[0] + 0.12 + 0.12 * k
                a = eout((t - t0) / 0.4) * (1 - eout((t - (b[1] - 0.22)) / 0.22))
                if a <= 0: continue
                c = im if a >= 1 else im.copy()
                if a < 1: c.putalpha(c.getchannel("A").point(lambda v, a=a: int(v * a)))
                fr.alpha_composite(c, (tx, ty + yy + int(26 * (1 - eout((t - t0) / 0.4)))))
            la = 1 - eout((t - (END0 - 0.4)) / 0.4)
            lg = logo.copy(); lg.putalpha(lg.getchannel("A").point(lambda v: int(v * la))); fr.alpha_composite(lg, (40, 30))
        # 结尾卡
        if t >= END0:
            for k, L in enumerate(end_layers):
                a = eout((t - (END0 + 0.35 + 0.3 * k)) / 0.5)
                if a <= 0: continue
                c = L.copy(); c.putalpha(c.getchannel("A").point(lambda v, a=a: int(v * a)))
                fr.alpha_composite(c, (0, int(20 * (1 - a))))
            for k, (s, (sx, sy)) in enumerate(stickers):
                a = eout((t - (END0 + 0.9 + 0.15 * k)) / 0.5)
                if a <= 0: continue
                c = s.copy(); c.putalpha(c.getchannel("A").point(lambda v, a=a: int(v * a)))
                fr.alpha_composite(c, (sx - s.width // 2, sy - s.height // 2 + int(18 * (1 - a))))
        writer.stdin.write(fr.convert("RGB").tobytes())
    writer.stdin.close(); writer.wait(); reader.kill()
    print(OUT)

if __name__ == "__main__":
    main()
