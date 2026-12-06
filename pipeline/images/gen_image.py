"""Generate (or edit) one illustration with gpt-image-2 through the Alice API and save it as PNG.

The key is read from .env (ALICE_TTS_API_KEY / ALICE_TTS_BASE_URL) and is never printed.

Usage:
  .venv/bin/python pipeline/images/gen_image.py out.png "prompt" [--size 1536x1024] [--ref ref.png] [--opaque]
"""

import argparse
import base64
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODEL = "maisi-ai/gpt-image-2"


def load_env():
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("prompt")
    ap.add_argument("--size", default="1536x1024")
    ap.add_argument("--ref", action="append", default=[])
    ap.add_argument("--opaque", action="store_true")
    args = ap.parse_args()
    load_env()
    base, key = os.environ["ALICE_TTS_BASE_URL"], os.environ["ALICE_TTS_API_KEY"]
    resp = Path("/tmp") / (Path(args.out).stem + "_resp.json")
    bg = "opaque" if args.opaque else "transparent"
    if args.ref:
        cmd = ["curl", "-sS", "-m", "400", base + "/images/edits", "-K", "-",
               "-F", "model=" + MODEL, "-F", "prompt=" + args.prompt, "-F", "size=" + args.size,
               "-F", "background=" + bg, "-F", "output_format=png", "-o", str(resp), "-w", "%{http_code}"]
        for r in args.ref:
            cmd += ["-F", "image=@" + r]
    else:
        body = json.dumps({"model": MODEL, "prompt": args.prompt, "size": args.size, "background": bg,
                           "output_format": "png", "n": 1}, ensure_ascii=False)
        cmd = ["curl", "-sS", "-m", "400", base + "/images/generations", "-K", "-",
               "-H", "Content-Type: application/json", "-d", body, "-o", str(resp), "-w", "%{http_code}"]
    # the auth header goes in through stdin so the key never shows up in the process list
    code = subprocess.run(cmd, input=f'header = "Authorization: Bearer {key}"\n', capture_output=True,
                          text=True).stdout.strip()
    try:
        data = json.loads(resp.read_text(encoding="utf-8"))["data"][0]
    except Exception:  # noqa: BLE001
        print("HTTP", code, resp.read_text(encoding="utf-8", errors="replace")[:400])
        sys.exit(1)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    if data.get("b64_json"):
        out.write_bytes(base64.b64decode(data["b64_json"]))
    else:
        with urllib.request.urlopen(data["url"], timeout=180) as r:
            out.write_bytes(r.read())
    print("HTTP", code, "saved", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
