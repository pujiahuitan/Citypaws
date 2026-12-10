#!/usr/bin/env python3
"""ElevenLabs Music（FAL）生成配乐。用法: python3 fal_music.py out.mp3 "prompt" [毫秒]"""
import json, sys, time, urllib.request, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fal_gen import req
out, prompt = sys.argv[1], sys.argv[2]
ms = int(sys.argv[3]) if len(sys.argv) > 3 else 60000
sub = req("https://queue.fal.run/fal-ai/elevenlabs/music", {"prompt": prompt, "music_length_ms": ms, "force_instrumental": True})
while req(sub["status_url"])["status"] != "COMPLETED": time.sleep(4)
res = req(sub["response_url"])
url = (res.get("audio") or {}).get("url")
if not url: print(json.dumps(res)[:800]); sys.exit(1)
urllib.request.urlretrieve(url, out); print(out)
