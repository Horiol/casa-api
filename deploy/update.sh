#!/bin/bash
# Update casa-api on the Pi with the latest code from GitHub (run as pi).
set -euo pipefail
cd /opt/casa-api
git pull --ff-only
.venv/bin/pip install -q -r requirements.txt
sudo install -m 644 deploy/casa-api.service /etc/systemd/system/casa-api.service
sudo systemctl daemon-reload
sudo systemctl restart casa-api
# Startup takes a few seconds on a Pi 2: wait up to 30 s.
for _ in $(seq 30); do
  if curl -fsS http://127.0.0.1:8000/api/healthz 2>/dev/null; then echo " ✅ casa-api updated"; exit 0; fi
  sleep 1
done
echo "❌ casa-api did not start: journalctl -u casa-api -n 30" >&2
exit 1
