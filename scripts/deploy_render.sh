#!/usr/bin/env bash
# Optional alternative to the dashboard/Blueprint: create the Render web service
# through the Render API, reading RENDER_API_KEY and GEMINI_API_KEY from .env.
# Prerequisites: the GitHub repo exists and Render is connected to GitHub.
# Usage: scripts/deploy_render.sh https://github.com/kpostaagasi/mis251-cv-kamil
set -euo pipefail
REPO="${1:?give the GitHub repo URL}"
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
: "${RENDER_API_KEY:?missing in .env}" "${GEMINI_API_KEY:?missing in .env}"
API=https://api.render.com/v1
AUTH=(-H "Authorization: Bearer ${RENDER_API_KEY}" -H "Accept: application/json")
OWNER_ID=$(curl -fsS "${AUTH[@]}" "$API/owners?limit=1" | python3 -c 'import sys,json;print(json.load(sys.stdin)[0]["owner"]["id"])')
BODY=$(REPO="$REPO" OWNER_ID="$OWNER_ID" python3 - <<'PY'
import json, os
print(json.dumps({
  "type": "web_service", "name": "mis251-cv-kamil", "ownerId": os.environ["OWNER_ID"],
  "repo": os.environ["REPO"], "branch": "main", "autoDeploy": "yes",
  "envVars": [
    {"key": "GEMINI_API_KEY", "value": os.environ["GEMINI_API_KEY"]},
    {"key": "LLM_PROVIDER", "value": "gemini"},
    {"key": "LLM_MODEL", "value": "gemini-3.5-flash-lite"},
    {"key": "PYTHON_VERSION", "value": "3.12.8"},
  ],
  "serviceDetails": {
    "runtime": "python", "plan": "free", "region": "frankfurt", "healthCheckPath": "/healthz",
    "envSpecificDetails": {
      "buildCommand": "pip install -r requirements.txt",
      "startCommand": "gunicorn app:app --workers 2 --timeout 60 --bind 0.0.0.0:$PORT",
    },
  },
}))
PY
)
curl -fsS "${AUTH[@]}" -H "Content-Type: application/json" -X POST "$API/services" -d "$BODY" \
  | python3 -c 'import sys,json;d=json.load(sys.stdin);s=d.get("service",d);print("service:",s.get("id"));print("url:",(s.get("serviceDetails") or {}).get("url"))'
echo "Deploy started. Watch it in the Render dashboard, then run scripts/smoke_live.sh <url>."
