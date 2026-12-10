#!/usr/bin/env python3
"""Seedance 2.0 图生视频（FAL 队列 API，代理注入凭证）。
用法: python3 fal_video.py --name NAME --image first.png --prompt "..." [--end last.png] [--duration 5] [--resolution 1080p] [--aspect 16:9] [--audio]
"""
import argparse, json, os, sys, time, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fal_gen import req, data_uri

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True); ap.add_argument("--image", required=True)
    ap.add_argument("--prompt", required=True); ap.add_argument("--end")
    ap.add_argument("--duration", default="5"); ap.add_argument("--resolution", default="1080p")
    ap.add_argument("--aspect", default="16:9"); ap.add_argument("--audio", action="store_true")
    ap.add_argument("--model", default="bytedance/seedance-2.0/image-to-video")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "video", "clips"))
    a = ap.parse_args()
    payload = {"prompt": a.prompt, "image_url": data_uri(a.image), "duration": a.duration,
               "resolution": a.resolution, "aspect_ratio": a.aspect, "generate_audio": a.audio}
    if a.end: payload["end_image_url"] = data_uri(a.end)
    sub = req(f"https://queue.fal.run/{a.model}", payload)
    print("queued:", sub["request_id"], file=sys.stderr)
    while True:
        s = req(sub["status_url"])
        if s["status"] == "COMPLETED": break
        time.sleep(5)
    res = req(sub["response_url"])
    url = (res.get("video") or {}).get("url")
    if not url: print(json.dumps(res)[:800], file=sys.stderr); sys.exit(1)
    os.makedirs(a.out, exist_ok=True)
    p = os.path.join(a.out, a.name + ".mp4"); urllib.request.urlretrieve(url, p)
    json.dump({"model": a.model, "prompt": a.prompt, "image": a.image, "end": a.end, "duration": a.duration,
               "resolution": a.resolution, "seed": res.get("seed")}, open(p[:-4] + ".json", "w"), ensure_ascii=False, indent=2)
    print(p)

if __name__ == "__main__": main()
