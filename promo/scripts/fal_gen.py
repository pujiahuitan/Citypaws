#!/usr/bin/env python3
"""CityPaws 宣传图生成：调用 FAL 队列 API（代理自动注入凭证）。
用法: python3 fal_gen.py --name NAME --prompt "..." [--ref img1 --ref img2] [--aspect 9:16] [--model fal-ai/nano-banana-pro/edit]
"""
import argparse, base64, json, mimetypes, os, sys, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "output")

def req(url, data=None, method=None):
    headers = {"Content-Type": "application/json", "Authorization": "Key dummy"}
    r = urllib.request.Request(url, data=json.dumps(data).encode() if data else None, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=120) as resp:
        return json.loads(resp.read())

def data_uri(path):
    mime = mimetypes.guess_type(path)[0] or "image/png"
    return f"data:{mime};base64," + base64.b64encode(open(path, "rb").read()).decode()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--prompt", required=True)
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--aspect", default="9:16")
    ap.add_argument("--resolution", default="2K")
    ap.add_argument("--n", type=int, default=1)
    ap.add_argument("--model", default=None)
    a = ap.parse_args()
    model = a.model or ("fal-ai/nano-banana-pro/edit" if a.ref else "fal-ai/nano-banana-pro")
    payload = {"prompt": a.prompt, "aspect_ratio": a.aspect, "resolution": a.resolution,
               "num_images": a.n, "output_format": "png"}
    if a.ref:
        payload["image_urls"] = [data_uri(p) for p in a.ref]
    sub = req(f"https://queue.fal.run/{model}", payload)
    status_url, resp_url = sub["status_url"], sub["response_url"]
    print("queued:", sub["request_id"], file=sys.stderr)
    while True:
        s = req(status_url)
        if s["status"] == "COMPLETED": break
        time.sleep(3)
    res = req(resp_url)
    os.makedirs(OUT, exist_ok=True)
    saved = []
    for i, img in enumerate(res.get("images", [])):
        p = os.path.join(OUT, f"{a.name}{'' if a.n == 1 else '-' + str(i + 1)}.png")
        urllib.request.urlretrieve(img["url"], p)
        saved.append(p)
    with open(os.path.join(OUT, f"{a.name}.json"), "w") as f:
        json.dump({"model": model, "prompt": a.prompt, "refs": a.ref, "aspect": a.aspect, "files": saved,
                   "description": res.get("description")}, f, ensure_ascii=False, indent=2)
    print("\n".join(saved))

if __name__ == "__main__":
    main()
