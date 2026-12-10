#!/usr/bin/env python3
"""v2：用户的 3D 毛绒 Lucky 实景短片 + App 西港城路线真实录屏，按 App 浏览顺序重新剪辑。
素材：
  promo/user/宣传30s_1080p.mp4（Topaz 超分后的用户视频；没有则用原片放大）
  promo/video/screens/app-flow-westernmarket.mp4（西港城路线录屏）
  promo/video/audio/bgm_v2.mp3（新配乐；没有则用 bgm.mp3）
用法：python3 promo/scripts/build_promo_v2.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_promo as B
from build_promo import ff, dur, W, H, FPS, PX, PY, SW, SH

ROOT, V = B.ROOT, B.V
BUILD = os.path.join(V, "build_v2"); os.makedirs(BUILD, exist_ok=True)
B.BUILD = BUILD
B.RAW = os.path.join(V, "screens", "app-flow-westernmarket.mp4")
UP = os.path.join(ROOT, "promo", "user", "宣传30s_1080p.mp4")
SRC = UP if os.path.exists(UP) else os.path.join(ROOT, "promo", "user", "宣传30s.mp4")
BEEF = os.path.join(V, "screens", "beef-card-flip.mp4")
ENC = ["-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p"]

def film(name, parts, hold=0.0):
    """从用户视频截取 (开始, 结束, 倍速) 片段，统一到 1920x1080/30fps，可在结尾定格 hold 秒。"""
    out = os.path.join(BUILD, f"seg_{name}.mp4"); fl, ins = [], []
    for i, (a, b, s) in enumerate(parts):
        fl.append(f"[0:v]trim={a}:{b},setpts=(PTS-STARTPTS)/{s},scale={W}:{H}:flags=lanczos,fps={FPS},setsar=1[p{i}]"); ins.append(f"[p{i}]")
    tail = f",tpad=stop_mode=clone:stop_duration={hold}" if hold else ""
    fl.append("".join(ins) + f"concat=n={len(parts)}:v=1:a=0{tail}[o]")
    ff("-i", SRC, "-filter_complex", ";".join(fl), "-map", "[o]", *ENC, out)
    return out

def phone(name, parts, num, title, sub, bg, frame, mask, extra=None):
    """手机段落：背景缓慢推近，手机从下方滑入（ease-out），字幕从左滑入。extra：接在录屏后的补拍画面。"""
    scr = B.raw_cut(name, parts); cap = B.caption(num, title, sub, name)
    if extra:
        joined = os.path.join(BUILD, f"scr_{name}_x.mp4")
        ff("-i", scr, "-i", extra, "-filter_complex", f"[0:v]fps={FPS},setsar=1[a];[1:v]fps={FPS},setsar=1[b];[a][b]concat=n=2:v=1:a=0[o]",
           "-map", "[o]", "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", joined)
        scr = joined
    out = os.path.join(BUILD, f"seg_{name}.mp4"); d = dur(scr)
    ease = "(1-pow(max(0\\,1-t/0.7)\\,3))"
    fc = (f"[0:v]scale={int(W*1.04)}:-1,zoompan=z='1+0.03*on/({d}*{FPS})':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS}[bg];"
          f"[1:v]scale={SW}:{SH}:flags=lanczos,format=rgba[s];[4:v]format=gray[m];[s][m]alphamerge[sm];"
          f"color=c=0x00000000:s={W}x{H}:r={FPS}:d={d:.3f},format=rgba[t];[t][sm]overlay={PX}:{PY}[t2];[2:v]format=rgba[fr];[t2][fr]overlay=0:0[ph];"
          f"[bg][ph]overlay=x=0:y='220*(1-{ease})':shortest=1[a];"
          f"[3:v]format=rgba,fade=in:st=0.25:d=0.6:alpha=1[c];[a][c]overlay=x='-60*max(0\\,1-(t-0.25)/0.75)':y=0,format=yuv420p[o]")
    ff("-loop", "1", "-framerate", str(FPS), "-i", bg, "-i", scr, "-loop", "1", "-i", frame, "-loop", "1", "-i", cap, "-loop", "1", "-i", mask,
       "-filter_complex", fc, "-map", "[o]", "-t", f"{d:.3f}", "-r", str(FPS), *ENC, out)
    return out

def main():
    bg = B.background(); frame, mask = B.phone_frame()
    # 手机外壳图层原本是整幅画面的透明 PNG，这里直接用它当“手机”图层（屏幕区域透明）
    S = [
        (film("f1", [(0.0, 3.0, 1.0)]), "fade"),
        (phone("u1", [(5.5, 17.2, 2.3)], "01", "遇見 Lucky", "想在香港開冰室的貓店長", bg, frame, mask), "smoothup"),
        (film("f2", [(6.0, 11.9, 1.0)]), "zoomin"),
        (phone("u2", [(25.3, 28.3, 1.0), (28.3, 45.5, 5.0), (45.5, 47.5, 1.0)], "02", "發現身邊錨點", "Lucky 陪你走進老街小巷", bg, frame, mask), "smoothup"),
        (film("f3", [(11.95, 12.55, 0.5)]), "zoomin"),
        # 美食卡：录屏里先闪出错误的「華篤治」卡，改接用户提供的牛肉治卡（正面→翻面→背面），见 make_beef_card.py
        (phone("u3", [(47.6, 50.0, 1.0), (50.0, 63.4, 4.0), (63.4, 63.85, 1.0)], "03", "解鎖地點往事", "聽故事，收集傳世美食卡", bg, frame, mask,
               extra=BEEF), "smoothup"),
        (film("f4", [(3.0, 5.0, 1.0)]), "zoomin"),
        (phone("u4", [(75.6, 77.6, 1.0), (77.7, 84.8, 1.8), (84.8, 96.4, 4.0), (96.4, 98.6, 1.0)], "04", "合照打卡留言", "留下屬於你的城市記憶", bg, frame, mask), "smoothup"),
        (film("f5", [(5.0, 6.0, 0.7), (12.6, 21.0, 1.0)]), "zoomin"),
        (phone("u5", [(102.4, 104.2, 1.0), (104.2, 115.6, 1.8)], "05", "生成漫步日記", "每一天，都是一段新的故事", bg, frame, mask), "smoothup"),
        (film("f6", [(21.0, 23.3, 1.0), (23.45, 26.85, 1.0)], hold=1.5), "zoomin"),
    ]
    X = 0.45
    segs = [s for s, _ in S]; ds = [dur(s) for s in segs]
    ins, fc, prev, off = [], [], "[0:v]", 0.0
    for s in segs: ins += ["-i", s]
    for i in range(1, len(segs)):
        off += ds[i - 1] - X
        tr = S[i][1]   # 进入手机段：smoothup（整屏上推）；回到实景：zoomin（推近穿过去）
        fc.append(f"{prev}[{i}:v]xfade=transition={tr}:duration={X}:offset={off:.3f}[x{i}]"); prev = f"[x{i}]"
    total = off + ds[-1]
    silent = os.path.join(BUILD, "promo_v2_silent.mp4")
    ff(*ins, "-filter_complex", ";".join(fc) + f";{prev}fade=in:st=0:d=0.5,fade=out:st={total - 0.8:.3f}:d=0.8,format=yuv420p[o]",
       "-map", "[o]", "-c:v", "libx264", "-crf", "17", "-preset", "medium", silent)
    final = os.path.join(V, "CityPaws_promo_v2_3D_16x9.mp4")
    bgm = os.path.join(V, "audio", "bgm_v2.mp3")
    if not os.path.exists(bgm): bgm = os.path.join(V, "audio", "bgm.mp3")
    ff("-i", silent, "-i", bgm, "-filter_complex", f"[1:a]apad,atrim=0:{total:.3f},afade=in:st=0:d=0.5,afade=out:st={total - 2.5:.3f}:d=2.5[a]",
       "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", final)
    print(final, f"{total:.1f}s", "src:", os.path.basename(SRC))

if __name__ == "__main__":
    main()
