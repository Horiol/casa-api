#!/bin/bash
# Update casa-api on the Pi with the latest code from GitHub (run as pi).
set -euo pipefail
cd /opt/casa-api
git pull --ff-only
.venv/bin/pip install -q -r requirements.txt
sudo systemctl restart casa-api
sleep 3
curl -fsS http://127.0.0.1:8000/api/healthz && echo " ✅ casa-api updated"
