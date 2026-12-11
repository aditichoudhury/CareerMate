# Career Copilot

A personal, self-hosted tool for placement prep: build one master resume profile, tailor
a resume + cover letter to any job description with a RAG-matched, no-fabrication rewrite
pipeline, prep for interviews with questions grounded in real reported interview
experiences, and track every application in one dashboard.

This is **not** an auto-apply bot. It never submits applications on your behalf — it
prepares materials for you to send yourself.

## Contents

- [Features](#features)
- [Architecture](#architecture)
- [Quick start (local)](#quick-start-local)
- [Configuration](#configuration)
- [Running tests](#running-tests)
- [Deployment](#deployment-render--neon---free-cost-public-url)
- [Design decisions & trade-offs](#design-decisions--trade-offs)
- [Known limitations](#known-limitations)

## Features

1. **Master profile** — one structured form (not free text) for education, experience,
   projects, skills and certifications.
2. **JD-tailored resume + cover letter** — paste a job description; the backend parses it
   (LLM or a rule-based fallback), retrieves your most relevant profile chunks with a FAISS
   vector index, and rewrites bullets to match — **rephrasing only**. Every AI rewrite is
   checked against the original bullet (`services/resume_generator.is_safe_rewrite`) and
   discarded if it introduces a new number or technology that wasn't already there.
3. **ATS checker** — rule-based + keyword-coverage report (missing sections, bad email
   format, non-standard glyphs, length, missing required JD keywords).
4. **PDF / DOCX export** — single-column, ATS-parseable, real text (not images).
5. **Interview prep** — paste real interview experiences (GeeksforGeeks, Reddit, your own
   interviews) into a second knowledge base; questions are generated grounded in that
   corpus, with `grounded: true/false` shown honestly per question. Answers get structured
   feedback (clarity, structure, technical accuracy, a rewrite suggestion) and sessions are
   scored and saved so you can track improvement.
6. **Application tracker** — company, role, JD link, resume version used, status, notes,
   plus a dashboard (totals, status breakdown, applications-over-time).
7. **Company/role research** (stretch) — a best-effort briefing from the model's own
   knowledge; see [Known limitations](#known-limitations) for what this is not.

## Architecture

```
backend/
  app/
    main.py            FastAPI app, CORS, router wiring
    config.py           all settings from environment variables
    db.py                SQLAlchemy engine/session (SQLite locally, Postgres in prod)
    models/
      orm.py             tables: profiles, jd_cache, resume_versions, applications,
                         interview_sessions, interview_docs
      schemas.py         Pydantic request/response schemas
    services/
      llm.py             single Anthropic client wrapper: retries, JSON extraction,
                         dry-run switch
      embeddings.py      fastembed (ONNX) by default, falls back to a deterministic
                         hashing embedder if the model can't be downloaded
      skills.py          canonical skill vocabulary + alias matching (used by JD
                         parsing, matching, and the fabrication guard)
      jd_parser.py       structured JD extraction (LLM or heuristic), cached by hash
      resume_matcher.py  FAISS RAG retrieval + match score
      resume_generator.py bullet rewriting with the fabrication guard, cover letters
      ats_checker.py     rule-based ATS report
      interview_kb.py    interview-experience ingestion + FAISS retrieval
      interview_bot.py   question generation + answer feedback
      tracker.py         application CRUD + dashboard aggregation
      auth.py            single-user password auth (signed cookie)
    routers/             one file per feature, thin — all logic lives in services/
    export/              docx_export.py, pdf_export.py
  tests/                 pytest suite (dry-run, no external services needed)
frontend/
  index.html, styles.css, app.js, api.js, components.js, views/*.js
  Plain HTML/CSS/vanilla JS — no build step, no framework.
infra/
  Dockerfile, docker-compose.yml
.github/workflows/deploy.yml   CI: lint + test on every push/PR
```

### Data flow for "Tailor Resume"

1. Frontend posts `{jd_text, company, role}` to `POST /api/tailor`.
2. `jd_parser.parse_jd` extracts structured requirements (cached by a hash of the JD text,
   so re-tailoring the same JD doesn't re-spend an LLM call).
3. `resume_matcher.ProfileIndex` embeds every profile bullet/skill-group and retrieves the
   ones most relevant to the JD via FAISS cosine similarity, and computes a 0–100 match
   score from required/preferred keyword coverage + semantic similarity.
4. `resume_generator.build_resume` selects the best-scoring bullets per section and asks
   the LLM to rephrase them to match the JD's language — **never to add a fact**. Every
   rewrite is checked by `is_safe_rewrite` (no new numbers, no new technology terms beyond
   what's in the original bullet + JD context); failed rewrites keep the original wording
   and are reported back as `rejected_rewrites`.
5. `ats_checker.check` scores the result against ATS pitfalls and the JD's keyword list.
6. The version is saved (`resume_versions` table) and returned with resume, cover letter,
   match score, matched/gap keywords, and the ATS report.

## Quick start (local)

Requires Python 3.11+ (3.13 also works) and Node is **not** required (no frontend build
step).

```bash
# 1. Backend
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt     # includes test/lint tools; use requirements.txt for prod-only
cp ../.env.example .env                 # then edit .env — see Configuration below
uvicorn app.main:app --reload --port 8000

# 2. Frontend (separate terminal) — plain static files, any static server works
cd frontend
python3 -m http.server 8080
```

Open `http://localhost:8080`. The frontend auto-detects `localhost` and points at
`http://localhost:8000/api`. To point a *deployed* frontend at a separately-hosted
backend, edit `frontend/config.js` (see [Deployment](#deployment-render--neon---free-cost-public-url))
— or, just for a one-off local test against a remote backend, run this in the browser
console: `localStorage.setItem('cc_api_base', 'https://your-api.onrender.com/api')`.

**No `ANTHROPIC_API_KEY` set?** Everything still works — JD parsing, matching, bullet
selection and the ATS checker all have a rule-based fallback. What you lose without a key:
AI rewrites of bullets/cover letters (you get faithfully reordered originals instead,
`rewrite_mode: "reorder-only"`), AI-generated interview questions (templates + verbatim
corpus excerpts instead), and AI answer feedback (a heuristic rubric instead). Set
`LLM_DRY_RUN=true` to force this mode even with a key configured (useful for demos without
burning API calls).

## Configuration

All configuration is environment variables (see `.env.example` for the full list and
defaults) — nothing is ever hardcoded. Backend reads them via `app/config.py`
(`pydantic-settings`), so a local `.env` file next to `backend/` is picked up automatically.

| Variable | Required in prod | Notes |
|---|---|---|
| `DATABASE_URL` | yes | Defaults to a local SQLite file if unset — fine for dev, **not** for a deployed instance (Render's filesystem is ephemeral). Use a Postgres URL in production. |
| `ANTHROPIC_API_KEY` | no (see above) | Enables AI rewriting/question-generation/feedback. |
| `ANTHROPIC_MODEL` | no | Defaults to `claude-sonnet-5-5`. |
| `LLM_DRY_RUN` | no | Forces the no-LLM fallback path everywhere. |
| `APP_PASSWORD` | yes (for any public URL) | Single-user password; leaving this unset disables auth entirely — fine for local dev, **never** leave unset on a public deployment since this holds your personal data. |
| `SECRET_KEY` | yes (in prod) | Signs the session cookie. Generate with `python3 -c "import secrets; print(secrets.token_hex(32))"`. |
| `EMBEDDING_BACKEND` | no | `auto` (default): tries `fastembed`, falls back to a deterministic hashing embedder if the model can't be downloaded (e.g. a sandboxed CI runner with no internet). `hashing` forces the no-download path. |
| `CORS_ORIGINS` | yes (in prod) | Comma-separated list of frontend origin(s) allowed to call the API. |
| `REDDIT_CLIENT_ID` / `REDDIT_CLIENT_SECRET` | no | Only needed if you wire up the optional Reddit ingestion script (see below). |

## Running tests

```bash
cd backend
source .venv/bin/activate
ruff check app          # lint
pytest -q                # 12 tests: profile CRUD, tailoring, fabrication guard, ATS,
                          # exports, applications, interview ingestion/questions/feedback
```

Tests run fully offline against an in-memory SQLite DB with `LLM_DRY_RUN=true` and the
hashing embedder — no API key, no Postgres, no network access needed.

## Deployment (Render + Neon) — free-cost, public URL

Three pieces, all free-tier: **Neon** for Postgres (persistent — Render's own free Postgres
expires after 30 days, so it's a poor fit for an app you intend to keep using), and
**Render** for both the backend (Web Service) and the frontend (Static Site), so you only
manage one hosting dashboard.

This app is a **personal** tool — one shared password protects it, not a separate account
per visitor. "Public URL" means anyone with the link *and* your `APP_PASSWORD` can use it;
don't skip setting that password if the link could ever leak.

### 1. Database — Neon

1. Create a free account at [neon.com](https://neon.com), create a project (any region).
2. On the project's dashboard, copy the **connection string** (it looks like
   `postgresql://user:password@ep-xxx.region.aws.neon.tech/neondb?sslmode=require`).
   Keep this — you'll paste it into Render as `DATABASE_URL` in step 2.4 below.

### 2. Backend — Render Web Service

1. [render.com](https://render.com) → **New +** → **Web Service** → connect this repo.
2. Settings:
   - **Root Directory:** `backend`
   - **Runtime:** Python 3
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** Free
   - **Health Check Path:** `/api/health`
3. Create the service (don't worry about env vars yet — you can add them before or after
   the first deploy; it'll just fail to start until `DATABASE_URL` and `SECRET_KEY` exist).
4. Under **Environment**, add:
   | Key | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string from step 1, with `postgresql://` → `postgresql+psycopg://` at the start |
   | `SECRET_KEY` | click Render's "Generate" link, or run `python3 -c "import secrets; print(secrets.token_hex(32))"` locally |
   | `APP_PASSWORD` | a password only you know — this is what protects the public URL |
   | `ANTHROPIC_API_KEY` | optional — omit to run fully in heuristic fallback mode (see Quick start above) |
   | `LLM_DRY_RUN` | `false` |
   | `EMBEDDING_BACKEND` | `hashing` (recommended on free tier — see note below) |
   | `CORS_ORIGINS` | leave as `https://placeholder` for now; you'll fix this in step 3.4 |
5. Save → Render deploys. Note the assigned URL, e.g. `https://career-copilot-api.onrender.com`.
   Confirm it's alive: `curl https://career-copilot-api.onrender.com/api/health` → `{"status":"ok"}`.

**Why `EMBEDDING_BACKEND=hashing` here:** Render's free web services spin down after 15
minutes of inactivity and lose local filesystem changes on every spin-down. The default
`fastembed` backend downloads a small model to disk on first use — on free tier that
download would repeat on every cold start. `hashing` needs no download and degrades match
quality only slightly; switch to `fastembed` or `auto` if you later move off the free plan.

### 3. Frontend — Render Static Site

1. Edit `frontend/config.js` locally to point at your backend from step 2:
   ```js
   window.CAREER_COPILOT_API_BASE = "https://career-copilot-api.onrender.com/api";
   ```
2. Commit and push that change.
3. Render dashboard → **New +** → **Static Site** → same repo.
   - **Root Directory:** `frontend`
   - **Build Command:** (leave empty — no build step)
   - **Publish Directory:** `.`
4. Create the service. Note its URL, e.g. `https://career-copilot-frontend.onrender.com`.
5. Go back to the **backend** service → Environment → set `CORS_ORIGINS` to that exact
   frontend URL (no trailing slash) → Save. Render redeploys the backend automatically.

### 4. Verify it end-to-end

Open the frontend URL. You should see the password screen (from `APP_PASSWORD`); log in,
fill in the Profile tab, save, then generate a tailored resume on the Tailor tab. The
**first request after any idle period takes about a minute** while the free backend wakes
up — this is expected Render free-tier behavior, not a failure.

### Optional: one-click reinstall via Blueprint

`render.yaml` at the repo root describes both services for Render's **Blueprint** feature
(New + → Blueprint). It still requires you to paste the Neon `DATABASE_URL`,
`ANTHROPIC_API_KEY`, `APP_PASSWORD`, and `CORS_ORIGINS` in by hand (Render prompts for
these on creation) — the manual walkthrough above is the more foolproof path for a first
deploy, and the Blueprint is there for rebuilding the same setup later without re-clicking
through every field.

**CI** (`.github/workflows/deploy.yml`): lints and tests the backend on every push/PR to
`main` and `develop`. Deployment itself isn't done through this workflow — Render
redeploys automatically on every push to the branch each service is connected to (set that
per-service under its Settings → Build & Deploy), which is simpler than wiring deploy
secrets into Actions for a single-owner personal tool.

## Design decisions & trade-offs

A few places where this implementation made a specific call instead of the original spec,
and why:

- **No Glassdoor/LeetCode Discuss scraping.** Both explicitly prohibit automated scraping
  in their Terms of Service. The interview knowledge base instead supports: pasting any
  experience you find (GeeksforGeeks, Reddit, your own interviews) via `/api/interview/ingest`,
  and is built to grow as you add more. See [Known limitations](#known-limitations).
- **Embeddings via `fastembed`, not a hosted embeddings API.** Anthropic doesn't offer an
  embeddings endpoint, so adding one would mean a second paid API (e.g. OpenAI) just for
  vectors. `fastembed` runs a small ONNX model locally for free; if its model download is
  blocked (a fully offline host), the app automatically falls back to a deterministic
  feature-hashing embedder rather than crashing — RAG retrieval than degrades gracefully in
  quality rather than breaking.
- **Single-user password auth**, not a full account system — this is a personal tool with
  exactly one owner and one deployed URL.
- **Fabrication guard is enforced in code, not just prompted.** The system prompt tells the
  LLM not to invent anything, but `resume_generator.is_safe_rewrite` independently checks
  every rewrite for new numbers or new technology terms versus the original bullet, and
  silently falls back to the original wording if the check fails. This is covered by
  dedicated tests (`tests/test_ats_and_safety.py`).
- **JSONB profile storage**, not normalized education/experience/project tables. This is a
  single-user app whose profile shape will keep evolving; a JSON column avoids a migration
  for every schema tweak while `resume_versions.resume_json` keeps each generated version
  self-contained and re-exportable without re-running the pipeline.

## Known limitations

Being upfront about what "fully functional" doesn't mean here:

- **Interview corpus starts empty.** There is no bundled dataset of real interview
  experiences — you populate it yourself via the paste-in form (or by scripting against
  `POST /api/interview/ingest`, including from the Reddit API if you configure
  `REDDIT_CLIENT_ID`/`REDDIT_CLIENT_SECRET` — that integration ships as ingestion-ready
  endpoint + schema, not a pre-built scraper, since what subreddits/companies matter is
  personal to your job search).
- **Company/role research (`/api/research`) is model-knowledge only, not a live web
  search** — the backend has no web-search tool wired in, so it can't look up today's
  news. It says this plainly in its own response rather than presenting stale knowledge as
  current.
- **Docker image build was not verified in this environment** (no Docker daemon available
  in the sandbox this was built in — the CLI was present but not a running daemon). The
  Dockerfile is a standard `pip install -r requirements.txt` + `uvicorn` image and was
  reviewed for correctness, but build it once yourself before relying on it:
  `docker build -f infra/Dockerfile -t career-copilot-backend .`
- **No live deployment was created** — this requires your own Render/Neon/Anthropic
  accounts and API keys, which weren't available to configure here. Everything needed to
  deploy is in place (see Deployment above); the app was instead fully run and tested
  locally end-to-end against a **real Postgres instance** (not just SQLite) — backend
  test suite, plus a real browser driving every feature against a live local server:
  profile save, resume tailoring with the fabrication guard verified against real output,
  PDF/DOCX export validated by parsing the generated PDF, interview
  ingestion/question-generation/feedback, and the application tracker/dashboard.
- **Cross-origin session cookie:** with the frontend and backend on different `onrender.com`
  subdomains, the login cookie is set with `SameSite=None; Secure` (see `COOKIE_SAMESITE` /
  `COOKIE_SECURE` in `.env.example`) so the browser sends it cross-site. This requires both
  services to be served over HTTPS, which Render provides by default — don't disable it.
- **Match score and ATS score are heuristics**, not a guarantee of how a real ATS or
  recruiter will read your resume — treat them as directional signals, and use your own
  judgment about what's actually true of your experience.
