#!/bin/sh
# Container start (used by the Dockerfile). Tables are created by the app on start.
# SEED_DEMO=1 adds the sample resume + 12 jobs, but only to an empty database.
set -e
if [ "${SEED_DEMO:-0}" = "1" ] || [ "${SEED_DEMO:-}" = "true" ]; then
  python scripts/seed_demo.py --if-empty || echo "Demo seeding failed; starting anyway."
fi
# --proxy-headers / --forwarded-allow-ips: behind Render's HTTPS proxy, so redirects keep https.
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --proxy-headers --forwarded-allow-ips '*'
