#!/usr/bin/env bash
# One-shot environment setup for macOS: ./setup.sh
#
# What it does, and why:
#   1. brew install cairo, ffmpeg      the native libraries
#   2. create .venv                    PYTHON=python3.12 ./setup.sh picks another interpreter
#   3. pip install meson-python meson ninja pkgconf
#                                      pycairo has no macOS wheel, so it is built from source; these are its build tools
#   4. build pycairo against Homebrew's cairo
#      PKG_CONFIG_PATH has to include Homebrew's own .pc files for system libraries (zlib, expat, bzip2 ...),
#      otherwise pkgconf reports "Package 'zlib' ... not found"
#   5. pip install -r requirements.txt
set -euo pipefail
cd "$(dirname "$0")"

command -v brew >/dev/null || { echo "Homebrew is required: https://brew.sh"; exit 1; }
for pkg in cairo ffmpeg; do
  brew list "$pkg" >/dev/null 2>&1 || brew install "$pkg"
done

PY="${PYTHON:-python3}"
"$PY" -m venv .venv
.venv/bin/pip install -q --upgrade pip meson-python meson ninja pkgconf

BREW="$(brew --prefix)"
MACOS="$(sw_vers -productVersion | cut -d. -f1)"
export PATH="$PWD/.venv/bin:$PATH"
export PKG_CONFIG_PATH="$BREW/lib/pkgconfig:$BREW/share/pkgconfig:$BREW/Library/Homebrew/os/mac/pkgconfig/$MACOS"
.venv/bin/pip install -q --no-build-isolation pycairo
.venv/bin/pip install -q -r requirements.txt

.venv/bin/python - <<'EOF'
import cairo, numpy, PIL, fontTools
print("ok: pycairo", cairo.version, "/ cairo", cairo.cairo_version_string())
EOF
[ -f .env ] || echo "Next: cp .env.example .env, then fill in the speech-synthesis endpoint and key."
