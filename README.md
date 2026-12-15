# Job Hunter Agent

**Live demo:** https://job-hunter-agent-21b6.onrender.com

An AI job-search assistant. Upload your resume, pull jobs from free public job boards (or paste any job post), and get a match score with the exact skills you are missing for every job. A LangGraph agent then drafts a tailored cover note and answers to common application questions, checks every claim against your resume, and saves it to a tracker board.

Free to run: the default AI is Google Gemini's free API, and Groq (free) or Ollama (local) work too. The app also runs with no AI at all, using rule-based parsing and template drafts.

## Screenshots

<!-- Take screenshots of your running app, save them in docs/screenshots/, then remove these comment marks:
![Dashboard](docs/screenshots/dashboard.png)
![Job matches](docs/screenshots/matches.png)
![AI agent draft](docs/screenshots/agent.png)
![Tracker](docs/screenshots/tracker.png)
-->
_Screenshots coming soon._

## Features

- **Resume parsing:** PDF or pasted text. Extracts name, skills (grouped by category), experience, projects, education and years of experience. Skills are editable.
- **Job sources:** Remotive, Arbeitnow and Jobicy public APIs, plus "Add job" for any post you paste (LinkedIn, Naukri, company sites). No scraping.
- **Match score (0 to 100):** 60% required-skill coverage, 25% semantic similarity from embeddings in Chroma, 15% experience fit. Shows matched, missing and nice-to-have skills with a plain-English explanation.
- **AI agent (LangGraph):** analyze job → score match → draft cover note → draft form answers → review. If the review finds a skill the resume doesn't support, it revises once. Three tones, custom questions.
- **Tracker:** kanban board (saved, applied, interview, offer, rejected) with drag and drop, notes, editable drafts, download as .txt.
- **Dashboard:** stats, response rate, 14-day activity chart, pipeline, top matches.
- **Premium UI:** "Midnight Glow" design, dark and light mode, responsive, keyboard accessible, skeleton loading, toasts.
- **Evaluation set:** 3 resumes × 12 jobs with human labels to measure match-score quality.

## Architecture

```
React (Vite)  ──/api──▶  FastAPI
                          ├─ resume_parser   pypdf + rules + optional LLM
                          ├─ job_sources     Remotive / Arbeitnow / Jobicy (httpx)
                          ├─ matching        skills + embeddings + experience
                          │    └─ Chroma     vector index of jobs (rebuilt from DB on start)
                          ├─ agent/graph     LangGraph StateGraph (5 nodes + revise loop)
                          ├─ llm/            Gemini | Groq | Ollama | Offline  (REST via httpx)
                          └─ SQLAlchemy      SQLite (default) or PostgreSQL (Neon)
```

```
backend/
  app/            FastAPI app (routers, models, services, agent, llm providers)
  tests/          pytest suite (50 tests, no network or key needed)
  eval/           labelled dataset + run_eval.py
  scripts/        check_llm.py (test your key), seed_demo.py (sample data)
frontend/
  src/pages       Dashboard, Matches, Resume, Tracker, Settings
  src/components  ScoreRing, JobCard, AgentDrawer, ApplicationDrawer, modals
  src/__tests__   vitest + Testing Library
Dockerfile        one image: API + built frontend
docker-compose.yml  app + PostgreSQL
```

## How the match score works

1. Skills come from a curated taxonomy (85 skills with aliases, e.g. "JS" → JavaScript, "sklearn" → scikit-learn). Ambiguous words like "Go", "Spring" or "REST" only count with the right capitalisation or context.
2. The job description is split into required and preferred sections. Missing preferred skills count half.
3. Resume and job text are embedded (local feature-hashing embedder by default, or Gemini embeddings) and stored in Chroma. Cosine similarity is calibrated to 0–1.
4. Experience fit compares your years with what the job asks for. Fresher roles count as 0 years.
5. `score = 0.60 × skills + 0.25 × semantic + 0.15 × experience`. Labels: strong ≥ 70, fair ≥ 45.

The agent never invents experience: drafts are built only from resume facts, and the review step removes skills that aren't in the resume.

## Run it locally

Needs Python 3.11+ and Node 20+. Windows step-by-step: see [GUIDE_HINGLISH.md](GUIDE_HINGLISH.md).

```bash
# 1. Backend
cd backend
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                 # Windows: copy .env.example .env
# put your GEMINI_API_KEY in .env (or set LLM_PROVIDER=offline)
python scripts/check_llm.py          # tests your key and shows which models it can use
python scripts/seed_demo.py          # optional: sample resume + 12 jobs
uvicorn app.main:app --reload        # http://localhost:8000/docs

# 2. Frontend (new terminal)
cd frontend
npm install
npm run dev                          # http://localhost:5173
```

### With Docker

```bash
cp backend/.env.example backend/.env   # add your key
docker compose up --build              # app + PostgreSQL on http://localhost:8000
```

## Get a free Gemini API key

1. Open [Google AI Studio](https://aistudio.google.com/apikey) and sign in with a Google account.
2. Click **Create API key** and copy it.
3. Paste it in `backend/.env` as `GEMINI_API_KEY=...` (`LLM_PROVIDER=auto`, the default, uses it automatically).
4. Run `python scripts/check_llm.py`. It lists the models your key can use and sends a test prompt.

Keep the key only in `.env`. Never commit it or paste it anywhere public. `LLM_MODEL` can stay empty: the app picks the newest stable Flash model your key has access to, so a renamed or retired model doesn't break it. If Gemini fails, the Settings page and `check_llm.py` show the reason (invalid key, region, quota, model not found) and how to fix it. You can switch to Groq (`LLM_PROVIDER=groq`, free key at console.groq.com) or Ollama without code changes.

## Tests and evaluation

```bash
cd backend && pytest                    # 50 tests: parser, skills, matching, LLM providers (mocked), job sources (mocked), agent, API
cd backend && python -m eval.run_eval   # match quality on the labelled set
cd frontend && npm test                 # 12 UI tests
```

Current eval with the local embedder: pairwise ranking accuracy 1.00, precision@k 1.00, band accuracy 1.00 on 3 resumes × 12 jobs. The set is small; add your own labelled pairs to `eval/dataset.json` to make it stricter.

## Deploy for free (Render + Neon)

One Render web service runs the API and the React app. Neon (free PostgreSQL) is optional but recommended: without it the app uses SQLite on Render's temporary disk, which is wiped on every restart or redeploy.

1. **Neon (optional):** create a project at neon.tech and copy the connection string (`postgresql://user:pass@host/db?sslmode=require&channel_binding=require`). Paste it as is.
2. **Render:** New → Web Service → connect the repo → Runtime **Docker** → Instance type **Free**.
   - Dockerfile path: `./Dockerfile` (repo root). Docker Command: **leave empty** (the image runs `scripts/start.sh`).
   - Health Check Path: `/api/health`
3. **Environment variables:**

| Name | Value |
|---|---|
| `DATABASE_URL` | the Neon connection string (leave unset to use temporary SQLite) |
| `SEED_DEMO` | `1` (optional: adds a sample resume and 12 jobs, only when the database is empty) |
| `LLM_PROVIDER` | `auto` (default): Groq if `GROQ_API_KEY` is set, then the free Pollinations.ai API (no key), then offline answers |
| `GROQ_API_KEY` | optional, free at console.groq.com. Add it in the Render dashboard only |

The AI never stops the app. For each request the app tries Groq (when a key is set), then Pollinations, and if both fail (bad key, rate limit, timeout, outage) it uses the offline rule-based answer. A provider that just failed is skipped for a minute. With no AI at all everything still works: resume parsing (rules), match scores (local embeddings), skill gaps, job search on the public boards, the tracker, and template-based cover notes. Render sets `PORT` and `RENDER_EXTERNAL_HOSTNAME`; the app listens on `PORT` and allows the Render address for CORS. Tables are created on start and the Chroma index is rebuilt from the database.

## More free hosting options

The free tiers below have no card requirement at the time of writing; check each site's current limits before you rely on them.

**Database: Neon (free PostgreSQL)**
1. Create a project at neon.tech and copy the connection string.
2. Use it as `DATABASE_URL` exactly as Neon gives it (`postgresql://...?sslmode=require`); the app picks the psycopg driver itself.

**Option A: one service on Render (API + frontend)**
1. Push the repo to GitHub.
2. On render.com: New → Web Service → connect the repo → Runtime: Docker → Instance type: Free.
3. Environment variables: `DATABASE_URL` (Neon), optionally `GROQ_API_KEY`. Render sets `PORT` itself.
4. Free services sleep when idle, so the first request after a while is slow. The disk is temporary, which is why the database lives on Neon; the Chroma index is rebuilt from the database on start.

**Option B: Hugging Face Spaces (Docker)**
1. Create a Space with SDK "Docker" (free CPU).
2. Push this repo to the Space. Add these lines at the very top of the Space's README so it uses port 8000:
   ```
   ---
   title: Job Hunter Agent
   sdk: docker
   app_port: 8000
   ---
   ```
3. Add `GEMINI_API_KEY` and `DATABASE_URL` as Space secrets.

**Option C: frontend on Vercel, API on Render or Spaces**
1. Import the repo on vercel.com with root directory `frontend`.
2. Set `VITE_API_URL` to your API's URL.
3. On the API, set `CORS_ORIGINS` to your Vercel URL.

## Tech stack

Python, FastAPI, SQLAlchemy, LangGraph, Chroma, pypdf, httpx, PostgreSQL/SQLite, React 19, Vite, React Router, lucide-react, vitest, Docker, GitHub Actions.

## Resume bullet

> Built Job Hunter Agent, an AI job-search assistant (FastAPI, LangGraph, Chroma, React): resume parsing, hybrid skill + embedding match scoring evaluated on a labelled set, a 5-step LangGraph agent that drafts grounded cover notes with a self-review loop, and a kanban tracker; Dockerised with CI and 60+ automated tests.
