#!/bin/bash
# Actualiza casa-api en la Pi con lo último de GitHub (ejecutar como pi).
set -euo pipefail
cd /opt/casa-api
git pull --ff-only
.venv/bin/pip install -q -r requirements.txt
sudo systemctl restart casa-api
sleep 3
curl -fsS http://127.0.0.1:8000/api/salud && echo " ✅ casa-api actualizada"
