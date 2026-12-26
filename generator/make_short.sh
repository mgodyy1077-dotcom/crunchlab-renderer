#!/usr/bin/env bash
set -euo pipefail

if [ $# -lt 2 ]; then
  echo "Usage: $0 <seed> <scenario: press|marbles|crystal|shatter|dominoes|domino|random> [frames=450] [res=450] [samples=8]"
  exit 1
fi

SEED="$1"
SCENARIO="$2"
FRAMES="${3:-450}"
RES="${4:-450}"
SAMPLES="${5:-8}"
FPS=30

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RENDERS_DIR="${OUT_DIR:-${SCRIPT_DIR}/../renders}"
BLENDER="${BLENDER_BIN:-blender}"
DATE_STR="$(date -u +%Y%m%d)"
BASE_NAME="short_${DATE_STR}_${SCENARIO}_${SEED}"
WORKDIR="${SCRIPT_DIR}/work_${SCENARIO}_${SEED}"

mkdir -p "${RENDERS_DIR}"
rm -rf "${WORKDIR}"
mkdir -p "${WORKDIR}"

T0=$(date +%s)
echo "=== [1/4] Rendering 3D physics simulation (seed=${SEED}, scenario=${SCENARIO}, frames=${FRAMES}, res=${RES}p, samples=${SAMPLES}) ==="
"${BLENDER}" -b -P "${SCRIPT_DIR}/generate.py" -- \
  --seed "${SEED}" \
  --scenario "${SCENARIO}" \
  --out "${WORKDIR}" \
  --frames "${FRAMES}" \
  --fps "${FPS}" \
  --res "${RES}" \
  --samples "${SAMPLES}"

T1=$(date +%s)
RENDER_SECS=$((T1 - T0))
echo "=== [2/4] Synthesizing synced ASMR audio (CC0 procedural, no music) ==="
python3 "${SCRIPT_DIR}/audio_synth.py" "${WORKDIR}/events.json" "${WORKDIR}/audio_raw.wav"

echo "=== [3/4] Normalizing audio to -14 LUFS & encoding 1080x1920 H.264 MP4 ==="
ffmpeg -y -hide_banner -loglevel warning \
  -i "${WORKDIR}/audio_raw.wav" \
  -af "alimiter=level_in=2.2:limit=0.88:attack=3:release=40,loudnorm=I=-14:TP=-1.5:LRA=11" \
  -ar 48000 -ac 2 "${WORKDIR}/audio_norm.wav"

OUT_MP4="${RENDERS_DIR}/${BASE_NAME}.mp4"
OUT_JSON="${RENDERS_DIR}/${BASE_NAME}.json"

VF="scale=1080:1920:flags=lanczos,unsharp=3:3:0.35:3:3:0.0"
if [ "${RES}" -eq 1080 ]; then
  VF="null"
fi

ffmpeg -y -hide_banner -loglevel warning \
  -framerate "${FPS}" \
  -i "${WORKDIR}/frames/frame_%04d.png" \
  -i "${WORKDIR}/audio_norm.wav" \
  -vf "${VF}" \
  -c:v libx264 -preset slow -crf 18 -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 \
  -movflags +faststart -shortest \
  "${OUT_MP4}"

T2=$(date +%s)
TOTAL_SECS=$((T2 - T0))

echo "=== [4/4] Generating viral English Shorts metadata JSON ==="
EXTRA_JSON=$(printf '{"engine":"CYCLES_CPU_OIDN","internal_res":"%dx%d","samples":%d,"render_time_s":%d,"total_time_s":%d}' \
  "${RES}" "$(( (RES * 16 / 9) - ((RES * 16 / 9) % 2) ))" "${SAMPLES}" "${RENDER_SECS}" "${TOTAL_SECS}")
python3 "${SCRIPT_DIR}/metadata.py" "${WORKDIR}/events.json" "${OUT_JSON}" "${OUT_MP4}" "${EXTRA_JSON}"

rm -rf "${WORKDIR}/frames" "${WORKDIR}/audio_raw.wav" "${WORKDIR}/audio_norm.wav"

echo "=== DONE in ${TOTAL_SECS}s (render: ${RENDER_SECS}s) ==="
echo "MP4:  ${OUT_MP4}"
echo "JSON: ${OUT_JSON}"
