import subprocess
import sys
from pathlib import Path

import numpy as np

SR = 16000


def load(path: Path) -> np.ndarray:
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"],
        check=True,
        capture_output=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0


def median_f0(x: np.ndarray) -> float:
    frame, hop = 1024, 256
    lo, hi = SR // 400, SR // 70
    f0s = []
    for start in range(0, len(x) - frame, hop):
        seg = x[start : start + frame]
        if np.sqrt(np.mean(seg**2)) < 0.02:
            continue
        seg = seg - seg.mean()
        ac = np.correlate(seg, seg, mode="full")[frame - 1 :]
        if ac[0] <= 0:
            continue
        lag = lo + int(np.argmax(ac[lo:hi]))
        if ac[lag] / ac[0] > 0.4:
            f0s.append(SR / lag)
    return float(np.median(f0s)) if f0s else float("nan")


if __name__ == "__main__":
    for p in sorted(Path(sys.argv[1]).glob("*.mp3")):
        x = load(p)
        print(f"{p.stem:12s} {len(x) / SR:5.2f}s  F0≈{median_f0(x):6.1f} Hz")
