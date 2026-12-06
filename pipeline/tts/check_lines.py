"""Check a narration file before any money is spent on speech synthesis.

Usage: .venv/bin/python pipeline/tts/check_lines.py chapters/ch01_lines.json

Exits with status 1 when a rule in skills/explainer-writer/SKILL.md or docs/CHAPTER_GUIDE.md is broken.
"""

import json
import re
import sys
from pathlib import Path

BANNED_WORDS = ["首先", "其次", "综上所述", "总的来说", "值得注意的是", "不难发现", "不可否认", "让我们来看看", "接下来让我们",
                "说白了", "意味着", "本质上", "换句话说"]
BANNED_PUNCT = ["：", ":", "——", "“", "”", '"']
# symbols the voice stumbles on: a line that shows one needs a "say" field that spells it out
NEEDS_SAY = re.compile(r"[α-ωΑ-Ω₀-₉⁰-⁹=+×÷≠≈→·]")
MAX_CHARS = 330      # a longer line is hard to align by character position and tiring to listen to
MAX_SUBTITLE = 32    # at 42 px per character, a longer chunk runs off the left edge of the screen


def subtitle_chunks(text):
    """The same split as engine.Timeline.subtitles()."""
    out = []
    for part in filter(None, re.split(r"(?<=[。！？；])", text)):
        if len(part) <= 24:
            out.append(part)
            continue
        buf = ""
        for piece in filter(None, re.split(r"(?<=，)", part)):
            if buf and len(buf) + len(piece) > 24:
                out.append(buf)
                buf = piece
            else:
                buf += piece
        if buf:
            out.append(buf)
    return [c.strip("，。；") for c in out]


def main():
    lines = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    problems, seen = [], set()
    for i, ln in enumerate(lines):
        lid = ln.get("id", f"第 {i + 1} 条")
        text = ln.get("text", "")
        def bad(msg):
            problems.append(f"{lid}: {msg}")
        if not re.fullmatch(r"[a-z0-9_]+", ln.get("id", "")):
            bad("id 只能用小写字母、数字和下划线")
        if lid in seen:
            bad("id 重复")
        seen.add(lid)
        if not ln.get("scene"):
            bad("缺少 scene")
        if not text:
            bad("缺少 text")
        if len(text) > MAX_CHARS:
            bad(f"这一条有 {len(text)} 个字，超过 {MAX_CHARS}，请拆成两条")
        for w in BANNED_WORDS:
            if w in text:
                bad(f"用了禁用词「{w}」")
        for p in BANNED_PUNCT:
            if p in text:
                bad(f"旁白里不能用 {p}")
        if NEEDS_SAY.search(text) and "say" not in ln:
            bad(f"含有符号 {sorted(set(NEEDS_SAY.findall(text)))}，需要加 say 字段写出口语读法")
        for c in subtitle_chunks(text):
            if len(c) > MAX_SUBTITLE:
                bad(f"字幕「{c}」有 {len(c)} 个字，超过 {MAX_SUBTITLE}，请在中间加逗号")
    for p in problems:
        print("不通过 |", p)
    chars = sum(len(ln.get("text", "")) for ln in lines)
    # episode 1 measured 5.24 characters per second at speed 1.1; pauses and page changes come on top
    print(f"{len(lines)} 条台词，{chars} 个字，旁白约 {chars / 5.24 / 60:.1f} 分钟（不含句间停顿和换页）")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
