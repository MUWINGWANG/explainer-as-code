#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; . ./.env; set +a

OUT=build/voice_samples
mkdir -p "$OUT"
TEXT='眼前这个像素小世界里，蘑菇在晃，毛毛虫在爬，鱼群在转弯，变色龙还会追着苍蝇吐舌头。可你拉开它的时间轴，上面空空如也，一个关键帧都没有。这些动作压根不是动画师提前画好的，而是代码每一帧现场算出来的，这就是程序化动画。'

for v in "$@"; do
  for i in 1 2 3 4; do
    code=$(curl -sS -m 180 "$ALICE_TTS_BASE_URL/audio/speech" \
      -H "Authorization: Bearer $ALICE_TTS_API_KEY" -H "Content-Type: application/json" \
      -d "{\"model\":\"miyang-tts-v1-pro\",\"input\":\"$TEXT\",\"voice\":\"$v\"}" \
      -o "$OUT/$v.mp3" -w "%{http_code}") || code=000
    [ "$code" = 200 ] && break
    sleep 5
  done
  echo "$v $code"
done
