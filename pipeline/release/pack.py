"""Check a finished episode against the delivery spec, then collect what gets published into release/epNN/.

Usage (from the repo root):
  .venv/bin/python pipeline/release/pack.py ch01 --ep 1 --video build/ch01/ep01.mp4
  .venv/bin/python pipeline/release/pack.py ep02 --ep 2
  .venv/bin/python pipeline/release/pack.py sp01 --special 7      # a special: covers come from make_covers_sp / make_covers_43

<name> is the chapter name given to engine.run(), so its narration is in build/<name>/audio.
Nothing is copied unless every check passes. The review sheet still has to be looked at by a person or a model
that can see images: the checks here only cover what a program can measure.
"""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from pipeline.cover import make_covers, make_covers_43 as m43, make_covers_sp  # noqa: E402
from pipeline.render.engine import FPS, H, SR, W, Timeline, write_srt  # noqa: E402
from pipeline.render.series import EPISODES  # noqa: E402

MEAN_DB = (-24.0, -15.0)  # loudness window for the whole mix; the narration is normalised, so this rarely moves
MAX_TAIL = 8.0            # seconds allowed between the last subtitle and the end of the file


def probe(video, stream, entries):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", stream, "-show_entries", entries,
                          "-of", "default=nw=1", str(video)], check=True, capture_output=True, text=True).stdout
    return dict(line.split("=", 1) for line in out.splitlines() if "=" in line)


def loudness(video):
    err = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(video), "-vn", "-af", "volumedetect", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    return tuple(float(re.search(key + r": (-?[\d.]+) dB", err).group(1)) for key in ("mean_volume", "max_volume"))


def clock(t):
    return f"{int(t) // 60}:{int(t) % 60:02d}"


def review_sheet(video, tl, out, cols=4, cell=640):
    """Two frames per narration line (halfway through and just before it ends), labelled, for the visual check."""
    shots = []
    for ln in tl.lines:
        a, b = tl.start[ln["id"]], tl.end(ln["id"])
        shots += [((a + b) / 2, ln["id"]), (b - 0.3, ln["id"] + " 末")]
    ch, band = cell * 9 // 16, 34  # each frame sits under its own label band, so the label never hides the page
    sheet = Image.new("RGB", (cell * cols, (ch + band) * ((len(shots) + cols - 1) // cols)), (30, 30, 36))
    d = ImageDraw.Draw(sheet)
    font = ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", 22)
    tmp = out.with_suffix(".frame.png")
    for i, (t, label) in enumerate(shots):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1", str(tmp)],
                       check=True)
        x, y = (i % cols) * cell, (i // cols) * (ch + band)
        d.text((x + 8, y + 4), f"{clock(t)}  {label}", font=font, fill=(255, 235, 60))
        sheet.paste(Image.open(tmp).convert("RGB").resize((cell, ch), Image.LANCZOS), (x, y + band))
    tmp.unlink()
    sheet.save(out, quality=88)


def registered(args):
    if args.special:
        return args.special in m43.EPISODES and "chips" in m43.EPISODES[args.special] and args.special in make_covers_sp.ART16
    return args.ep in EPISODES and args.ep in make_covers.EPISODES


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--ep", type=int)
    ap.add_argument("--special", type=int, help="slot number in make_covers_43.EPISODES (7 = sp01); replaces --ep")
    ap.add_argument("--video")
    args = ap.parse_args()
    if not (args.ep or args.special):
        sys.exit("give --ep N for a numbered episode or --special SLOT for a special")
    video = ROOT / (args.video or f"build/{args.name}/{args.name}.mp4")
    tl = Timeline(ROOT / f"build/{args.name}/audio")
    subs = tl.subtitles()
    last = subs[-1][1]

    v = probe(video, "v:0", "stream=codec_name,width,height,r_frame_rate,pix_fmt,nb_frames")
    a = probe(video, "a:0", "stream=codec_name,sample_rate")
    dur = float(probe(video, "v:0", "format=duration")["duration"])
    mean, peak = loudness(video)
    frames = int(v["nb_frames"])
    checks = [
        ("画面 1920×1080", (int(v["width"]), int(v["height"])) == (W, H), f'{v["width"]}×{v["height"]}'),
        ("帧率 30", v["r_frame_rate"] == f"{FPS}/1", v["r_frame_rate"]),
        ("视频编码 H.264 yuv420p", (v["codec_name"], v["pix_fmt"]) == ("h264", "yuv420p"), f'{v["codec_name"]} {v["pix_fmt"]}'),
        ("音频编码 AAC 48 kHz", (a["codec_name"], int(a["sample_rate"])) == ("aac", SR), f'{a["codec_name"]} {a["sample_rate"]}'),
        ("帧数与时长一致（渲染没有中断）", abs(frames - dur * FPS) <= 1, f"{frames} 帧 / {dur:.2f} s"),
        ("旁白全部在片内，片尾留白不超过 8 s", 0.5 <= dur - last <= MAX_TAIL, f"最后一条字幕结束于 {last:.1f} s"),
        ("平均响度在 −24 到 −15 dB 之间", MEAN_DB[0] <= mean <= MEAN_DB[1], f"{mean} dB"),
        ("峰值不超过 0 dB", peak <= 0.0, f"{peak} dB"),
        ("这一集登记了标题和封面", registered(args), "番外 " + str(args.special) if args.special else f"第 {args.ep} 集"),
    ]
    for label, ok, got in checks:
        print("通过" if ok else "不通过", "|", label, "|", got)
    if not all(ok for _, ok, _ in checks):
        sys.exit("有检查项没通过，未打包。")

    tag = f"ep{args.ep:02d}" if args.ep else m43.stem(args.special)
    out = ROOT / "release" / tag
    out.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(video, out / f"{tag}.mp4")
    write_srt(tl, out / f"{tag}.srt")
    if args.special:
        make_covers_sp.make(args.special, "classic")
        make_covers_sp.make(args.special, "cute")
        m43.make(args.special, "classic")
        m43.make(args.special, "cute")
        for src, dst in (("covers_sp/classic", f"{tag}_cover"), ("covers_sp/cute", f"{tag}_cover_cute"),
                         ("covers_43/classic", f"{tag}_cover_4x3"), ("covers_43/cute", f"{tag}_cover_4x3_cute")):
            for ext in ("png", "jpg"):
                shutil.copyfile(ROOT / f"build/{src}/{tag}_cover.{ext}", out / f"{dst}.{ext}")
    else:
        make_covers.make(args.ep)
        for ext in ("png", "jpg"):
            shutil.copyfile(ROOT / f"build/covers/{tag}_cover.{ext}", out / f"{tag}_cover.{ext}")
    review_sheet(video, tl, out / "review.jpg")

    rev = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--untracked-files=no"], cwd=ROOT, capture_output=True,
                           text=True).stdout.strip()
    title = m43.EPISODES[args.special]["topic"] if args.special else EPISODES[args.ep][0]
    rows = "\n".join(f"| {clock(tl.start[ln['id']])} | `{ln['id']}` | `{ln['scene']}` | {ln['text'][:22]}… |" for ln in tl.lines)
    (out / "README.md").write_text(f"""# 程序化动画 · {"番外" if args.special else f"第 {args.ep} 集"}「{title}」

由 `pipeline/release/pack.py` 生成，不要手改。

| 文件 | 说明 |
|---|---|
| `{tag}.mp4` | 成片，{W}×{H}，{FPS} fps，H.264 + AAC，时长 {clock(dur)}（{dur:.1f} s）。体积大，不入库 |
| `{tag}_cover.png` / `.jpg` | 封面，{W}×{H} |
| `{tag}.srt` | 字幕，{len(subs)} 条，和画面里烧录的字幕逐条一致 |
| `review.jpg` | 验收用的抽帧表：每句旁白取中间和结尾各一帧 |

- 响度：平均 {mean} dB，峰值 {peak} dB
- 打包时的源码版本：`{rev}`{"（工作区有未提交的改动）" if dirty else ""}
- 重新生成：`.venv/bin/python pipeline/release/pack.py {args.name} {f"--special {args.special}" if args.special else f"--ep {args.ep}"}{" --video " + args.video if args.video else ""}`

## 分段时间点

| 开始 | 台词 id | 场景 | 开头 |
|---|---|---|---|
{rows}
""", encoding="utf-8")
    print("已打包到", out)


if __name__ == "__main__":
    main()
