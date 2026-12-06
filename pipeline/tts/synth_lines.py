"""Synthesize each line in a lines.json and write a timeline.

Model, voice and speed default to pipeline/tts/voice.json.
Usage: .venv/bin/python pipeline/tts/synth_lines.py pilot/lines.json build/pilot/audio
"""

import argparse
import json
import os
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load_env() -> None:
    for line in (ROOT / ".env").read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def synth(text: str, voice: str, out: Path, model: str = "miyang-tts-v1-pro",
          speed: float | None = None, instructions: str | None = None) -> None:
    payload = {"model": model, "input": text, "voice": voice, "response_format": "mp3"}
    if speed:
        payload["speed"] = speed
    if instructions:
        payload["instructions"] = instructions
    body = json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request(
        os.environ["ALICE_TTS_BASE_URL"] + "/audio/speech",
        data=body,
        headers={
            "Authorization": "Bearer " + os.environ["ALICE_TTS_API_KEY"],
            "Content-Type": "application/json",
        },
    )
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=240) as r:
                out.write_bytes(r.read())
            return
        except urllib.error.HTTPError as e:
            print(f"  HTTP {e.code} on attempt {attempt + 1}: {e.read()[:120]!r}")
        except Exception as e:  # noqa: BLE001
            print(f"  error on attempt {attempt + 1}: {e}")
        time.sleep(6 * (attempt + 1))
    raise RuntimeError(f"TTS failed for {out.name}")


def duration(path: Path) -> float:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    return float(out.strip())


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("lines")
    ap.add_argument("outdir")
    preset = json.loads((Path(__file__).with_name("voice.json")).read_text(encoding="utf-8"))
    ap.add_argument("--voice", default=preset["voice"])
    ap.add_argument("--model", default=preset["model"])
    ap.add_argument("--speed", type=float, default=preset["speed"])
    ap.add_argument("--instructions")
    args = ap.parse_args()
    load_env()
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    lines = json.loads(Path(args.lines).read_text(encoding="utf-8"))
    timeline = []
    for line in lines:
        mp3 = out / f"{line['id']}.mp3"
        wav = out / f"{line['id']}.wav"
        if not wav.exists():
            print("synth", line["id"])
            # "say" spells out symbols the voice would stumble on; "text" stays as shown in subtitles
            synth(line.get("say", line["text"]), args.voice, mp3, args.model, args.speed, args.instructions)
            subprocess.run(
                ["ffmpeg", "-v", "error", "-y", "-i", str(mp3), "-ac", "1", "-ar", "48000", str(wav)],
                check=True,
            )
        timeline.append({**line, "wav": str(wav), "duration": duration(wav)})
    (out / "timeline.json").write_text(json.dumps(timeline, ensure_ascii=False, indent=1), encoding="utf-8")
    print("total", round(sum(t["duration"] for t in timeline), 2), "s")


if __name__ == "__main__":
    main()
