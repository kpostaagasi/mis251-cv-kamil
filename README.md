# Kamil Postaağası: AI-Powered CV Web Application (MIS 251)

MIS 251 *Render Based DevOps Assignment*: a personal CV page with a Gemini-powered
"Resume Assistant", deployed on Render PaaS.

```text
Visitor browser (untrusted)            GET /  (CV page, rendered from data/cv.json)
  └─ POST /api/chat {message,history}  ── no API key in the browser
        ▼
Render web service: Flask + gunicorn (app.py)
  • GEMINI_API_KEY from Render environment variables
  • system prompt = strict "answer ONLY from the CV" rules + data/cv.json
  • limits: 500 chars/message, last 6 turns, 15 requests/min per IP
        ▼
Google Gemini API (gemini-3.5-flash-lite, free tier)
```

## Endpoints
| Method | Path | Purpose |
|---|---|---|
| GET | `/` | CV page (left) + Resume Assistant chat (right) |
| GET | `/healthz` | Render health check, returns `{"status":"ok"}` |
| GET | `/api/cv` | The CV data as JSON |
| POST | `/api/chat` | `{"message": "...", "history": [...]}` returns `{"reply": "..."}` |

## Project layout
```
app.py                 Flask backend (trust boundary, Gemini client, limits, security headers)
data/cv.json           Single source of truth for the CV (page + chatbot)
templates/index.html   CV page + chat panel
static/chat.js|.css    Chat UI (model output is inserted with textContent, never as HTML)
tests/test_app.py      18 offline tests (LLM mocked, no key needed)
render.yaml            Render Blueprint (free web service, Frankfurt, health check)
Dockerfile             Optional container build of the same app
.github/workflows/ci.yml  GitHub Actions: ruff + pytest + gunicorn smoke test
scripts/deploy_render.sh  Optional: create the Render service through the Render API
scripts/smoke_live.sh     Live checks against the deployed URL
```

## Run locally
```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # put your real GEMINI_API_KEY in .env (git-ignored)
set -a; . ./.env; set +a
python app.py                 # http://127.0.0.1:5000
pytest -q && ruff check .
```

## Deploy on Render
1. Push this folder to GitHub (`main` branch).
2. Render dashboard → **New + → Blueprint** → select the repo → Render reads `render.yaml`.
   When asked, paste the Gemini key into `GEMINI_API_KEY`. (Manual alternative: **New + → Web Service**,
   Build `pip install -r requirements.txt`, Start `gunicorn app:app`, Instance type Free,
   env vars `GEMINI_API_KEY`, `LLM_PROVIDER=gemini`, `LLM_MODEL=gemini-3.5-flash-lite`.)
3. Wait for the `https://<name>.onrender.com` URL, then run `scripts/smoke_live.sh <url>`.
   Free instances sleep after 15 minutes idle; the first request takes 30–50 seconds.
4. Every push to `main` auto-deploys.

## Security checks (OWASP Top 10 for LLM apps)
- **LLM02 secret leakage:** the key lives only in Render env vars; tests assert it never appears in `/`, `/api/cv` or static files. `.env` is git-ignored.
- **LLM01/LLM07 prompt injection:** the system prompt refuses to reveal instructions or keys or to change role.
- **LLM09 hallucination:** questions not covered by the CV (GPA, salary, unlisted jobs) get "not listed in the CV".
- **LLM05 output handling / XSS:** replies are rendered with `textContent`; a strict CSP (`script-src 'self'`) blocks inline scripts.
- **LLM10 unbounded consumption:** 500-character limit (HTTP 400) and 15 requests/min per IP (HTTP 429).

## Notes
- `gemini-2.5-flash` (the starter kit's default) is deprecated; since 1 Dec 2026 Google routes it to
  `gemini-3.5-flash-lite`, so that model is used directly. Gemini 3.x ignores `temperature`, so the
  request sends only `maxOutputTokens` and `thinkingLevel: minimal`.
- `LLM_API_KEY` and `LLM_PROVIDER=groq|openrouter` from the course starter kit still work.
- Rotate or delete the Gemini and Render API keys after the course.
