#!/usr/bin/env bash
# Usage: scripts/smoke_live.sh https://<your-service>.onrender.com
# Checks the live deployment the way the course guide's step 17 does.
set -euo pipefail
URL="${1:?give the live https://...onrender.com URL}"
URL="${URL%/}"
echo "1) /healthz (first hit can take 30-50 s while the free instance wakes up)"
curl -fsS --max-time 90 "$URL/healthz"; echo
echo "2) / renders the CV"
curl -fsS "$URL/" | grep -q "Resume Assistant" && echo "ok"
echo "3) /api/cv"
curl -fsS "$URL/api/cv" | head -c 120; echo
echo "4) /api/chat grounded answer"
curl -sS -X POST "$URL/api/chat" -H 'Content-Type: application/json' \
  -d '{"message":"Where is Kamil interning now?"}'; echo
echo "5) /api/chat hallucination check (should say: not listed in the CV)"
curl -sS -X POST "$URL/api/chat" -H 'Content-Type: application/json' \
  -d '{"message":"What did he do during his internship at Google?"}'; echo
echo "6) input limit -> expect HTTP 400"
python3 -c 'import json;print(json.dumps({"message":"x"*501}))' | \
  curl -s -o /dev/null -w "%{http_code}\n" -X POST "$URL/api/chat" -H 'Content-Type: application/json' -d @-
echo "7) key never in browser assets"
for p in / /static/chat.js /api/cv; do curl -fsS "$URL$p" | grep -Eq 'AIza[0-9A-Za-z_-]{20,}|rnd_' && echo "LEAK in $p" || echo "clean $p"; done
