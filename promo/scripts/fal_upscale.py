#!/usr/bin/env python3
"""Topaz 视频超分（FAL）。用法: python3 fal_upscale.py in.mp4 out.mp4 [倍数=1.5] [模型=Proteus]"""
import base64, json, sys, time, urllib.request, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fal_gen import req
src, out = sys.argv[1], sys.argv[2]
factor = float(sys.argv[3]) if len(sys.argv) > 3 else 1.5
model = sys.argv[4] if len(sys.argv) > 4 else "Proteus"
uri = "data:video/mp4;base64," + base64.b64encode(open(src, "rb").read()).decode()
sub = req("https://queue.fal.run/fal-ai/topaz/upscale/video", {"video_url": uri, "upscale_factor": factor, "model": model, "H264_output": True})
print("queued", sub["request_id"], file=sys.stderr)
while True:
    s = req(sub["status_url"])
    if s["status"] == "COMPLETED": break
    time.sleep(6)
res = req(sub["response_url"])
url = (res.get("video") or {}).get("url")
if not url: print(json.dumps(res)[:800]); sys.exit(1)
urllib.request.urlretrieve(url, out); print(out)
