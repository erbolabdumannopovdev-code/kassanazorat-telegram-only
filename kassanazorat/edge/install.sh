#!/usr/bin/env bash
set -euo pipefail

echo "KassaNazorat Edge o'rnatilmoqda..."
python3 -m venv .venv-edge
source .venv-edge/bin/activate
pip install --upgrade pip
pip install -r edge/requirements.txt

if [ ! -f edge/config.yaml ]; then
  cp edge/config.example.yaml edge/config.yaml
  echo "edge/config.yaml yaratildi. Iltimos, RTSP/USB manbani va EDGE_DEVICE_SECRET ni sozlang."
fi

echo "O'rnatish yakunlandi. Ishga tushirish: source .venv-edge/bin/activate && python3 -m edge.runner --config edge/config.yaml"
