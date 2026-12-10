#!/usr/bin/env python3
"""v3：以用户的 3D 毛绒 Lucky 实拍为主线（小猫完全不改），App 真实操作画面以「场景内的小手机窗口」出现。
开场：Lucky 走路 → 手机弹出「附近有老店」提醒 → 右侧小窗导航过去（叠在用户自己的地图动画上）。
之后：拱门/小巷 + 故事卡/牛肉治卡 → Lucky 拿手机拍照 → 冰室 + 留言板 → 看书 + 漫步日记 → Logo。
转场只用实拍自己的剪切和柔和淡入淡出，不再用整屏翻页。慢动作用 minterpolate 运动补帧。
用法：python3 promo/scripts/build_promo_v3.py
"""
import os, sys
from concurrent.futures import ThreadPoolExecutor
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_promo as B
from build_promo import ff, dur, W, H, FPS

ROOT, V = B.ROOT, B.V
BUILD = os.path.join(V, "build_v3"); os.makedirs(BUILD, exist_ok=True)
B.BUILD = BUILD
B.RAW = os.path.join(V, "screens", "app-flow-westernmarket.mp4")
SRC = os.path.join(ROOT, "promo", "user", "宣传30s_1080p.mp4")
BEEF = os.path.join(V, "screens", "beef-card-flip.mp4")
WALL = os.path.join(V, "screens", "app-flow-wall.mp4")
POLAROID = os.path.join(V, "clips", "photo-polaroid.mp4")
ICON = os.path.join(ROOT, "assets", "food", "cards", "memo-cat-face.png")
ENC = ["-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p"]
GREEN, BROWN = (47, 72, 52), (92, 62, 40)

# ---------- 手机小窗素材 ----------
SW, SH, BEZ, PAD = 300, 652, 12, 40            # 屏幕尺寸、边框、阴影留白
PW, PH = SW + 2 * BEZ + 2 * PAD, SH + 2 * BEZ + 2 * PAD

def phone_assets():
    fr, mk = os.path.join(BUILD, "mini_phone.png"), os.path.join(BUILD, "mini_mask.png")
    im = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
    sd = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(sd).rounded_rectangle((PAD + 6, PAD + 16, PW - PAD + 6, PH - PAD + 16), 52, fill=110)
    im.paste((30, 22, 18, 255), (0, 0), sd.filter(ImageFilter.GaussianBlur(18)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((PAD, PAD, PW - PAD, PH - PAD), 50, fill=(40, 34, 30, 255))
    d.rounded_rectangle((PAD + 2, PAD + 2, PW - PAD - 2, PH - PAD - 2), 48, outline=(110, 96, 86, 255), width=2)
    hole = Image.new("L", (PW, PH), 0)
    ImageDraw.Draw(hole).rounded_rectangle((PAD + BEZ, PAD + BEZ, PAD + BEZ + SW, PAD + BEZ + SH), 38, fill=255)
    im.putalpha(Image.composite(Image.new("L", (PW, PH), 0), im.getchannel("A"), hole))
    ImageDraw.Draw(im).rounded_rectangle((PW // 2 - 40, PAD + BEZ + 9, PW // 2 + 40, PAD + BEZ + 31), 11, fill=(18, 16, 15, 255))
    im.save(fr); hole.save(mk)
    return fr, mk

def chip(name, text):
    """手机下方的说明小标签（白色胶囊 + 绿点），跟参考片一致。"""
    f = ImageFont.truetype(B.FONT_BODY, 30)
    tw = int(f.getlength(text)); w, h = tw + 84, 62
    im = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
    sd = Image.new("L", im.size, 0); ImageDraw.Draw(sd).rounded_rectangle((20, 26, 20 + w, 26 + h), 31, fill=90)
    im.paste((30, 22, 18, 255), (0, 0), sd.filter(ImageFilter.GaussianBlur(10)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((20, 20, 20 + w, 20 + h), 31, fill=(253, 249, 240, 245))
    d.ellipse((44, 20 + h // 2 - 7, 58, 20 + h // 2 + 7), fill=GREEN + (255,))
    d.text((72, 20 + h // 2), text, font=f, fill=BROWN + (255,), anchor="lm")
    p = os.path.join(BUILD, f"chip_{name}.png"); im.save(p); return p, im.size

def banner():
    """系统推送样式的提醒横幅。"""
    w, h = 860, 150
    im = Image.new("RGBA", (w + 60, h + 60), (0, 0, 0, 0))
    sd = Image.new("L", im.size, 0); ImageDraw.Draw(sd).rounded_rectangle((30, 40, 30 + w, 40 + h), 36, fill=110)
    im.paste((20, 16, 14, 255), (0, 0), sd.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((30, 30, 30 + w, 30 + h), 36, fill=(252, 248, 240, 240))
    ic = Image.open(ICON).convert("RGBA"); ic.thumbnail((92, 92), Image.LANCZOS)
    bg = Image.new("RGBA", (100, 100), (0, 0, 0, 0)); ImageDraw.Draw(bg).rounded_rectangle((0, 0, 99, 99), 24, fill=(247, 230, 205, 255))
    bg.alpha_composite(ic, ((100 - ic.width) // 2, (100 - ic.height) // 2)); im.alpha_composite(bg, (56, 55))
    ft, fb, fs = ImageFont.truetype(B.FONT_TITLE, 34), ImageFont.truetype(B.FONT_BODY, 32), ImageFont.truetype(B.FONT_BODY, 26)
    d.text((180, 62), "CityPaws 時光貓跡", font=ft, fill=GREEN + (255,))
    d.text((30 + w - 34, 66), "現在", font=fs, fill=(150, 130, 110, 255), anchor="ra")
    d.text((180, 116), "附近有間百年老店「西港城」，跟 Lucky 去看看？", font=fb, fill=BROWN + (255,))
    p = os.path.join(BUILD, "banner.png"); im.save(p); return p, im.size

# ---------- 实拍片段（慢动作补帧，缓存） ----------
def film(name, parts, hold=0.0):
    out = os.path.join(BUILD, f"film_{name}.mp4")
    if os.path.exists(out): return out
    fl, ins = [], []
    for i, (a, b, s) in enumerate(parts):
        mi = ",minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1" if s < 0.97 else ",fps=30"
        fl.append(f"[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{s}{mi},setsar=1[p{i}]"); ins.append(f"[p{i}]")
    tail = f",tpad=stop_mode=clone:stop_duration={hold}" if hold else ""
    fl.append("".join(ins) + f"concat=n={len(parts)}:v=1:a=0{tail}[o]")
    ff("-i", SRC, "-filter_complex", ";".join(fl), "-map", "[o]", *ENC, out + ".tmp.mp4")
    os.replace(out + ".tmp.mp4", out)
    return out

def screen(name, parts, extra=None):
    scr = B.raw_cut(name, parts)
    if extra:
        j = os.path.join(BUILD, f"scr_{name}_x.mp4")
        ff("-i", scr, "-i", extra, "-filter_complex", f"[0:v]fps={FPS},setsar=1[a];[1:v]fps={FPS},setsar=1[b];[a][b]concat=n=2:v=1:a=0[o]",
           "-map", "[o]", *ENC, j)
        scr = j
    return scr

# ---------- 合成：实拍底 + 场景内手机小窗 + 标签/横幅 ----------
def scene(name, bg, scr=None, x=1420, y=150, t_in=0.4, chip_text=None, chip_pos=None, ban=None, ban_t=(0.6, 3.2), fade_out=0.0):
    d = dur(bg); out = os.path.join(BUILD, f"seg_{name}.mp4")
    ins = ["-i", bg]; fc = [f"[0:v]fps={FPS},format=yuv420p,setsar=1[v0]"]; cur, k = "[v0]", 1
    ease = lambda t0, D: f"(1-pow(max(0\\,1-(t-{t0})/{D})\\,3))"
    if scr:
        fr, mk = phone_assets()
        n = ins.count("-i"); ins += ["-i", scr, "-loop", "1", "-i", fr, "-loop", "1", "-i", mk]
        s, f_, m = n, n + 1, n + 2
        so = d - t_in - (fade_out or 0)
        fc += [f"[{m}:v]format=gray,crop={SW}:{SH}:{PAD + BEZ}:{PAD + BEZ},trim=0:60,setsar=1[mc]",
               f"[{s}:v]scale={SW}:{SH}:flags=lanczos,setsar=1,format=rgba[s0];[s0][mc]alphamerge[s1]",
               f"[s1]tpad=stop_mode=clone:stop_duration=30,trim=0:{so + 1:.3f},setpts=PTS-STARTPTS+{t_in}/TB[sc]",
               f"color=c=0x00000000:s={PW}x{PH}:r={FPS}:d={d:.3f},format=rgba[cv]",
               f"[cv][sc]overlay={PAD + BEZ}:{PAD + BEZ}:eof_action=pass[c1]",
               f"[{f_}:v]format=rgba,trim=0:{d:.3f}[fr]",
               f"[c1][fr]overlay=0:0:shortest=1[ph0]",
               f"[ph0]fade=in:st={t_in}:d=0.45:alpha=1" + (f",fade=out:st={d - fade_out:.3f}:d={fade_out}:alpha=1" if fade_out else "") + "[ph]",
               f"{cur}[ph]overlay=x={x - PAD}:y='{y - PAD}+70*(1-{ease(t_in, 0.6)})':shortest=1[v{k}]"]
        cur = f"[v{k}]"; k += 1
    if chip_text:
        p, (cw, ch) = chip(name, chip_text)
        cx, cy = chip_pos or (x + SW // 2 + BEZ - cw // 2, y + SH + 2 * BEZ + 8)
        n = ins.count("-i"); ins += ["-loop", "1", "-i", p]
        fc += [f"[{n}:v]format=rgba,fade=in:st={t_in + 0.35:.2f}:d=0.4:alpha=1" + (f",fade=out:st={d - fade_out:.3f}:d={fade_out}:alpha=1" if fade_out else "") + f"[ch{k}]",
               f"{cur}[ch{k}]overlay=x={cx}:y={cy}:shortest=1[v{k}x]"]
        cur = f"[v{k}x]"; k += 1
    if ban:
        p, (bw, bh) = banner(); a, b = ban
        n = ins.count("-i"); ins += ["-loop", "1", "-i", p]
        yexpr = f"if(lt(t\\,{b})\\,-{bh}+({bh}+20)*{ease(a, 0.55)}\\,20-({bh}+20)*(1-pow(max(0\\,1-(t-{b})/0.45)\\,2)))"
        fc += [f"{cur}[{n}:v]overlay=x={(W - bw) // 2}:y='{yexpr}':shortest=1[v{k}b]"]
        cur = f"[v{k}b]"; k += 1
    fc.append(f"{cur}format=yuv420p[o]")
    ff(*ins, "-filter_complex", ";".join(fc), "-map", "[o]", "-t", f"{d:.3f}", "-r", str(FPS), *ENC, out)
    return out

def wall_screen(name, parts):
    """收集牆录屏（另一段录制：走完西港城后打开冰室・收集牆 → 地點圖鑑 → 美食圖鑑）。"""
    old = B.RAW; B.RAW = WALL
    try: return B.raw_cut(name, parts)
    finally: B.RAW = old

def rack_bg(name, clip, d):
    """取一段实拍的最后一帧：先清楚，0.7 秒内虚化（像对焦拉到手机上），同时缓慢推近。"""
    still = os.path.join(BUILD, f"still_{name}.png"); out = os.path.join(BUILD, f"rack_{name}.mp4")
    ff("-sseof", "-0.1", "-i", clip, "-frames:v", "1", still)
    ff("-loop", "1", "-t", f"{d}", "-i", still, "-loop", "1", "-t", f"{d}", "-i", still, "-filter_complex",
       f"[1:v]gblur=sigma=26,eq=brightness=0.03[bl];[0:v][bl]xfade=transition=fade:duration=0.7:offset=0.1,"
       f"scale={int(W*1.06)}:-1,zoompan=z='1+0.04*on/({d}*{FPS})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},format=yuv420p[o]",
       "-map", "[o]", "-t", f"{d}", *ENC, out)
    return out

def photo_bg(clip):
    """拿手机拍照的实拍 + 拍立得片段接成一段。"""
    out = os.path.join(BUILD, "film_photo_pol.mp4")
    ff("-i", clip, "-i", POLAROID, "-filter_complex", f"[0:v]fps={FPS},setsar=1[a];[1:v]fps={FPS},setsar=1[b];[a][b]concat=n=2:v=1:a=0[o]",
       "-map", "[o]", *ENC, out)
    return out

def main():
    films = {
        # 走路（慢放）→ 用户自己的地图动画（导航），地图结尾定格，让小窗里的导航走完
        # 地图那段原片自带「地图变成西港城」的变形，不能补帧慢放（小猫会糊），保持原速
        "walkmap2": ([(0.0, 3.0, 0.6), (6.0, 11.9, 1.0)], 2.8),
        "arch":    ([(12.0, 14.0, 0.75), (14.0, 16.3, 0.45)], 0.5),
        "photo2":  ([(3.0, 4.85, 0.75)], 0.0),   # 只要拿手机拍的部分，原片的拍立得换成冰室照片
        "cafe":    ([(16.4, 21.0, 0.62)], 0.4),
        "book":    ([(21.0, 23.3, 0.5)], 0.8),
        "logo2":   ([(23.3, 26.9, 1.0)], 1.6),
    }
    with ThreadPoolExecutor(4) as ex:
        fut = {k: ex.submit(film, k, p, h) for k, (p, h) in films.items()}
        F = {k: f.result() for k, f in fut.items()}
    segs = [
        # 01 走路时弹出提醒 → 点开 → 右侧小窗：发现新地方 → 导航 → 到达
        scene("s1", F["walkmap2"], screen("n1", [(26.0, 29.8, 1.0), (30.5, 47.5, 5.0), (48.0, 51.0, 1.0)]),
              x=1440, y=150, t_in=3.0, chip_text="附近老店提醒 · 一鍵導航", ban=(0.5, 3.0), fade_out=0.5),
        # 02 走进拱门、小巷：故事卡 → 牛肉治卡（正面→翻面→背面）
        scene("s2", F["arch"], screen("n2", [(58.5, 63.85, 2.0)], extra=BEEF),
              x=1440, y=150, t_in=0.3, chip_text="解鎖地點往事 · 收集美食卡", fade_out=0.4),
        # 03 Lucky 自己拿手机拍照（实拍）→ 拍立得：冰室里拍的 Lucky（make_photo.py）
        scene("s3", photo_bg(F["photo2"]), chip_text="與 Lucky 合照打卡", chip_pos=(80, 940), t_in=0.2),
        # 04 冰室：留言板 → 写下留言 → 发布
        scene("s4", F["cafe"], screen("n4", [(76.0, 77.6, 1.0), (86.0, 96.4, 3.2), (98.5, 100.0, 1.0)]),
              x=180, y=150, t_in=0.4, chip_text="留言板 · 留下城市記憶", fade_out=0.4),
        # 05 看书：漫步日记
        scene("s5", F["book"], screen("n5", [(103.3, 105.0, 1.0), (105.0, 116.0, 2.4)]),
              x=1440, y=150, t_in=0.2, chip_text="生成今天的漫步日記", fade_out=0.4),
        # 06 收尾：书里的美食贴纸虚化，手机升起 → 冰室・收集牆 → 地點圖鑑 → 美食圖鑑
        scene("s6", rack_bg("book", F["book"], 11.2), wall_screen("n6", [(0.0, 2.8, 1.0), (3.2, 6.8, 1.2), (7.0, 11.8, 1.15)]),
              x=(W - SW) // 2 - BEZ, y=150, t_in=0.6, chip_text="冰室・收集牆 · 地點與美食圖鑑", fade_out=0.5),
        F["logo2"],
    ]
    # 实拍段之间直接切（原片本来就是这样剪的，叠化会出现两只猫重影）；只有进 Logo 用淡化
    X = 0.5
    ds = [dur(s) for s in segs]; ins, fc = [], []
    for s in segs: ins += ["-i", s]
    n = len(segs) - 1
    for i in range(n + 1): fc.append(f"[{i}:v]fps={FPS},scale={W}:{H},format=yuv420p,setsar=1,settb=AVTB[n{i}]")
    fc.append("".join(f"[n{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[body]")
    off = sum(ds[:n]) - X
    fc.append(f"[body][n{n}]xfade=transition=fade:duration={X}:offset={off:.3f}[xl]"); prev = "[xl]"
    total = off + ds[-1]
    silent = os.path.join(BUILD, "promo_v3_silent.mp4")
    ff(*ins, "-filter_complex", ";".join(fc) + f";{prev}fade=in:st=0:d=0.4,fade=out:st={total - 0.8:.3f}:d=0.8,format=yuv420p[o]",
       "-map", "[o]", "-c:v", "libx264", "-crf", "17", "-preset", "medium", silent)
    final = os.path.join(V, "CityPaws_promo_v3_16x9.mp4")
    bgm = os.path.join(V, "audio", "bgm_v2.mp3")
    ff("-i", silent, "-i", bgm, "-filter_complex", f"[1:a]apad,atrim=0:{total:.3f},afade=in:st=0:d=0.5,afade=out:st={total - 2.5:.3f}:d=2.5[a]",
       "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final)
    print(final, f"{total:.1f}s")

if __name__ == "__main__":
    main()
