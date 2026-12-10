#!/usr/bin/env python3
"""把 Seedance 镜头 + App 真实录屏（手机样机）剪成 16:9 宣传片。
依赖：ffmpeg、Pillow。素材：promo/video/clips/*.mp4、promo/video/screens/app-flow-raw.mp4、promo/video/audio/bgm.mp3
用法：python3 promo/scripts/build_promo.py
"""
import os, subprocess, json
from PIL import Image, ImageDraw, ImageFont, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
V = os.path.join(ROOT, "promo", "video")
BUILD = os.path.join(V, "build"); os.makedirs(BUILD, exist_ok=True)
FONT_TITLE = os.path.join(ROOT, "assets/fonts/df-yankai-simp-trad-w9.ttf")
FONT_BODY = os.path.join(ROOT, "assets/fonts/df-kaiti-w5-a.ttf")
LOGO = os.path.join(ROOT, "assets/onboarding/citypawslogo.png")
RAW = os.path.join(V, "screens", "app-flow-raw.mp4")
W, H, FPS = 1920, 1080, 30
CREAM, RED, BROWN, GREEN = (250, 243, 224), (185, 74, 58), (90, 70, 57), (68, 97, 63)

# 手机屏幕在画面里的位置（屏幕 804x1748 → 414x900）
SW, SH = 414, 900
PX, PY = 1180, (H - SH) // 2
BEZ = 16

def sh(cmd):
    subprocess.run(cmd, check=True)

def ff(*a):
    sh(["ffmpeg", "-loglevel", "error", "-y", *a])

# ---------- 静态图层 ----------
def background():
    p = os.path.join(BUILD, "bg.png")
    im = Image.new("RGB", (W, H), CREAM)
    g = Image.new("L", (W, H), 0); d = ImageDraw.Draw(g)
    d.ellipse((PX - 520, PY - 260, PX + SW + 520, PY + SH + 260), fill=255)
    g = g.filter(ImageFilter.GaussianBlur(220))
    warm = Image.new("RGB", (W, H), (247, 226, 180))
    im = Image.composite(warm, im, g)
    # 淡淡的猫爪印
    d = ImageDraw.Draw(im, "RGBA")
    for (x, y, s) in [(140, 860, 1.0), (260, 930, .8), (1720, 140, 1.1), (1820, 300, .8), (980, 120, .7), (1040, 980, .9)]:
        c = (185, 74, 58, 26)
        d.ellipse((x - 26 * s, y - 20 * s, x + 26 * s, y + 24 * s), fill=c)
        for dx, dy in [(-30, -34), (-10, -48), (12, -48), (32, -34)]:
            d.ellipse((x + dx * s - 9 * s, y + dy * s - 11 * s, x + dx * s + 9 * s, y + dy * s + 11 * s), fill=c)
    im.save(p); return p

def phone_frame():
    """手机外壳：透明屏幕区 + 阴影；另输出屏幕圆角遮罩。"""
    p, m = os.path.join(BUILD, "phone.png"), os.path.join(BUILD, "screenmask.png")
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sd).rounded_rectangle((PX - BEZ + 14, PY - BEZ + 30, PX + SW + BEZ + 14, PY + SH + BEZ + 30), 70, fill=120)
    sd = sd.filter(ImageFilter.GaussianBlur(28))
    im.paste((60, 40, 30, 255), (0, 0), sd)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((PX - BEZ, PY - BEZ, PX + SW + BEZ, PY + SH + BEZ), 66, fill=(46, 38, 34, 255))
    d.rounded_rectangle((PX - BEZ + 3, PY - BEZ + 3, PX + SW + BEZ - 3, PY + SH + BEZ - 3), 63, outline=(92, 78, 70, 255), width=2)
    hole = Image.new("L", (W, H), 0)
    ImageDraw.Draw(hole).rounded_rectangle((PX, PY, PX + SW, PY + SH), 50, fill=255)
    a = im.getchannel("A"); a = Image.composite(Image.new("L", (W, H), 0), a, hole); im.putalpha(a)
    ImageDraw.Draw(im).rounded_rectangle((PX + SW // 2 - 52, PY + 12, PX + SW // 2 + 52, PY + 42), 15, fill=(20, 18, 17, 255))
    im.save(p)
    hole.crop((PX, PY, PX + SW, PY + SH)).save(m)
    return p, m

def caption(num, title, sub, name):
    p = os.path.join(BUILD, f"cap_{name}.png")
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    fn, ft, fs = ImageFont.truetype(FONT_TITLE, 46), ImageFont.truetype(FONT_TITLE, 96), ImageFont.truetype(FONT_BODY, 44)
    x, y = 200, 360
    d.rounded_rectangle((x, y, x + 96, y + 60), 30, fill=RED + (255,))
    d.text((x + 48, y + 30), num, font=fn, fill=(255, 248, 235, 255), anchor="mm")
    d.text((x, y + 100), title, font=ft, fill=RED + (255,))
    d.line((x, y + 240, x + 120, y + 240), fill=GREEN + (255,), width=6)
    d.text((x, y + 272), sub, font=fs, fill=BROWN + (255,))
    im.save(p); return p

def title_card(name, slogan, logo_xy, logo_w, slogan_y, shade=True):
    p = os.path.join(BUILD, f"title_{name}.png")
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    if shade:
        g = Image.new("L", (W, H), 0)
        ImageDraw.Draw(g).ellipse((logo_xy[0] - 140, logo_xy[1] - 120, logo_xy[0] + logo_w + 140, slogan_y + 120), fill=170)
        g = g.filter(ImageFilter.GaussianBlur(70))
        im.paste((252, 246, 230, 255), (0, 0), g)
    lg = Image.open(LOGO).convert("RGBA"); lg = lg.resize((logo_w, int(lg.height * logo_w / lg.width)), Image.LANCZOS)
    im.alpha_composite(lg, logo_xy)
    d = ImageDraw.Draw(im)
    d.text((logo_xy[0] + logo_w // 2, slogan_y), slogan, font=ImageFont.truetype(FONT_TITLE, 54), fill=BROWN + (255,), anchor="mm")
    im.save(p); return p

# ---------- 片段 ----------
def raw_cut(name, parts):
    """从录屏里截取若干 (开始, 结束, 倍速) 拼成一段。"""
    out = os.path.join(BUILD, f"scr_{name}.mp4"); fl, ins = [], []
    for i, (a, b, s) in enumerate(parts):
        fl.append(f"[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{s},fps={FPS}[p{i}]"); ins.append(f"[p{i}]")
    fl.append("".join(ins) + f"concat=n={len(parts)}:v=1:a=0[o]")
    ff("-i", RAW, "-filter_complex", ";".join(fl), "-map", "[o]", "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", out)
    return out

def phone_scene(name, parts, num, title, sub, bg, frame, mask):
    scr = raw_cut(name, parts)
    cap = caption(num, title, sub, name)
    out = os.path.join(BUILD, f"seg_{name}.mp4")
    fc = (f"[1:v]scale={SW}:{SH}:flags=lanczos,format=rgba[s];[4:v]format=gray[m];[s][m]alphamerge[sm];"
          f"[0:v][sm]overlay={PX}:{PY}[a];[a][2:v]overlay=0:0[b];"
          f"[3:v]format=rgba,fade=in:st=0.15:d=0.6:alpha=1[c];[b][c]overlay=x='-60*max(0\\,1-t/0.75)':y=0:shortest=1,format=yuv420p[o]")
    ff("-loop", "1", "-i", bg, "-i", scr, "-loop", "1", "-i", frame, "-loop", "1", "-i", cap, "-loop", "1", "-i", mask,
       "-filter_complex", fc, "-map", "[o]", "-t", f"{dur(scr):.3f}", "-r", str(FPS), "-c:v", "libx264", "-crf", "16", "-preset", "fast", out)
    return out

def film_scene(name, clip, start, dur, overlay=None, ov_in=1.0):
    out = os.path.join(BUILD, f"seg_{name}.mp4")
    src = os.path.join(V, "clips", clip)
    base = f"[0:v]trim={start}:{start + dur},setpts=PTS-STARTPTS,fps={FPS},scale={W}:{H}"
    if overlay:
        fc = base + f"[v];[1:v]format=rgba,fade=in:st={ov_in}:d=0.9:alpha=1[t];[v][t]overlay=0:0:shortest=1,format=yuv420p[o]"
        ff("-i", src, "-loop", "1", "-i", overlay, "-filter_complex", fc, "-map", "[o]", "-t", f"{dur:.3f}", "-c:v", "libx264", "-crf", "16", "-preset", "fast", out)
    else:
        ff("-i", src, "-filter_complex", base + ",format=yuv420p[o]", "-map", "[o]", "-c:v", "libx264", "-crf", "16", "-preset", "fast", out)
    return out

def dur(p):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)

def main():
    bg = background(); frame, mask = phone_frame()
    t_open = title_card("open", "跟著貓咪，走進舊香港", (720, 150), 480, 420)
    t_end = title_card("end", "香港城市故事探索 App", (180, 300), 540, 600)
    segs = [
        film_scene("s1", "s1-opening.mp4", 0, 4.6, t_open, 1.0),
        phone_scene("a", [(5.5, 17.2, 2.0)], "01", "遇見 Lucky", "想在香港開冰室的貓店長", bg, frame, mask),
        film_scene("s3", "s3-walk.mp4", 0, 4.5),
        phone_scene("b", [(25.0, 28.4, 1.0), (28.4, 45.6, 4.0), (45.6, 47.6, 1.0)], "02", "發現身邊錨點", "Lucky 陪你走進老街小巷", bg, frame, mask),
        film_scene("s5", "s5-memory.mp4", 0, 5.0),
        phone_scene("c", [(47.6, 50.0, 1.0), (50.0, 64.7, 3.0), (64.7, 70.0, 1.0)], "03", "解鎖地點往事", "聽故事，收集傳世美食卡", bg, frame, mask),
        phone_scene("d", [(75.8, 78.3, 1.0), (78.6, 86.0, 1.5), (86.0, 97.2, 3.4), (97.2, 99.6, 1.0)], "04", "合照打卡留言", "留下屬於你的城市記憶", bg, frame, mask),
        phone_scene("e", [(103.3, 105.0, 1.0), (105.0, 116.4, 1.8)], "05", "生成漫步日記", "每一天，都是一段新的故事", bg, frame, mask),
        film_scene("s9", "s9-ending.mp4", 0, 6.0, t_end, 0.8),
    ]
    X = 0.5
    ds = [dur(s) for s in segs]
    ins, fc, prev, off = [], [], "[0:v]", 0.0
    for i, s in enumerate(segs): ins += ["-i", s]
    for i in range(1, len(segs)):
        off += ds[i - 1] - X
        fc.append(f"{prev}[{i}:v]xfade=transition=fade:duration={X}:offset={off:.3f}[x{i}]"); prev = f"[x{i}]"
    total = off + ds[-1]
    silent = os.path.join(BUILD, "promo_silent.mp4")
    ff(*ins, "-filter_complex", ";".join(fc) + f";{prev}fade=in:st=0:d=0.6,fade=out:st={total - 1.0:.3f}:d=1.0,format=yuv420p[o]",
       "-map", "[o]", "-c:v", "libx264", "-crf", "17", "-preset", "medium", silent)
    final = os.path.join(V, "CityPaws_promo_16x9.mp4")
    bgm = os.path.join(V, "audio", "bgm.mp3")
    if os.path.exists(bgm):
        ff("-i", silent, "-i", bgm, "-filter_complex", f"[1:a]apad,atrim=0:{total:.3f},afade=in:st=0:d=0.8,afade=out:st={total - 2.5:.3f}:d=2.5[a]",
           "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final)
    else:
        ff("-i", silent, "-c", "copy", "-movflags", "+faststart", final)
    print(final, f"{total:.1f}s")

if __name__ == "__main__":
    main()
