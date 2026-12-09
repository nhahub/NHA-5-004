# Personal Job Search & Application Agent

An end-to-end web application that helps a job seeker move from a raw CV (PDF or DOCX) to a structured personal profile, targeted job search, skill-gap analysis, tailored cover letters, multi-day interview preparation, and application tracking.

The project pairs a **FastAPI** backend (`app/`) with a zero-build **HTML/CSS/JavaScript** frontend (`frontend/`), backed by **PostgreSQL**, **Chroma** (embedded vector store), and **Groq**-hosted LLMs.

## What this project does

- **Guided "Apply & Prepare" Workflow (`dashboard.html` + `/pipeline/apply-and-prepare`)**: Upload a CV, pick a matching job, and automatically track the application, run a skill-gap analysis, generate a tailored cover letter, mark the application as `applied`, and build a personalized multi-day interview-prep plan.
- **CV Upload & Profile Extraction (`/cv`)**: Parses PDF/DOCX resumes and extracts structured work experience, education, and skills into PostgreSQL.
- **Job Search (`/jobs`)**: Searches live job listings via the Adzuna API with keyword, location, country, remote, full-time, and recency filters.
- **Skill-Gap Analysis (`/skill-gap`)**: Compares the user's profile against a target job description to produce matched skills, missing skills, and a fit summary.
- **Tailoring & Cover Letters (`/tailoring`)**: Tailors resume bullet points, researches the target company (via Tavily), and generates a critiqued cover letter saved on the application.
- **Career-Resources Q&A (`/career-resources`)**: Scrapes, chunks, embeds (`all-MiniLM-L6-v2`), and retrieves career study guides from Chroma to answer questions with RAG.
- **Interview-Prep Agent (`/interview-agent` mounted at `/interview-prep`)**: Generates multi-day study plans, produces mock interview questions, scores user answers, and adapts next steps (advance, repeat, or nudge).
- **Application Tracker (`/applications`)**: Full CRUD for job applications (`saved`, `applied`, `interviewing`, `offer`, `rejected`) plus stale-application detection (`/applications/stale`).

## Design principles

Each concern lives in the simplest layer that fits it:

| Approach | Used for | Where |
|---|---|---|
| Normal LLM | Reasoning and writing on content already available | `app/cv_extraction/`, `app/skill_gap/`, `app/tailoring/` |
| RAG | Retrieval over external career knowledge | `app/career_rag/`, `app/job_rag/` (stretch) |
| Agent | Multi-step planning and branching runtime logic | `app/interview_agent/`, `app/pipeline/` |
| Memory | Persistent user profile & gap context | `app/memory/` |
| Normal software | Auth, database, job search, file storage, app tracking | `app/auth/`, `app/job_search/`, `app/application_tracker/`, `app/storage/` |

## Repository structure

```text
Job-Search-Agent/
├── app/
│   ├── main.py                 # FastAPI app assembly and router mounting
│   ├── config.py               # Central Pydantic settings (.env)
│   ├── database.py             # SQLAlchemy engine & session setup
│   ├── models/                 # SQLAlchemy ORM models (9 tables)
│   ├── schemas/                # Pydantic request/response contracts
│   ├── common/                 # Shared auth dependencies, exceptions, logging
│   ├── auth/                   # JWT authentication (signup / login)
│   ├── storage/                # Local resume file storage
│   ├── memory/                 # Persistent user context builder
│   ├── llm/                    # Shared Groq LLM clients (client.py, groq_client.py)
│   ├── cv_extraction/          # PDF/DOCX parsing + structured profile extraction
│   ├── job_search/             # Adzuna job search integration & filters
│   ├── skill_gap/              # CV-to-job skill-gap analysis
│   ├── tailoring/              # Resume bullet tailoring & cover letter generation
│   ├── career_rag/             # Web scraper, chunker, Chroma vector store & RAG Q&A
│   ├── interview_agent/        # Multi-day interview-prep planner, scorer & nudge logic
│   ├── application_tracker/    # Application CRUD and stale-application detection
│   ├── pipeline/               # End-to-end /pipeline/apply-and-prepare orchestrator
│   └── job_rag/                # Optional semantic job-search stretch module (unmounted)
├── frontend/
│   ├── index.html              # Login / Signup entry point
│   ├── dashboard.html          # 3-step guided flow (CV -> Job -> Apply & Prepare)
│   ├── tools.html              # Hub linking to all standalone feature pages
│   ├── cv-upload.html          # Standalone CV upload & profile view
│   ├── job-search.html         # Standalone job search
│   ├── skill-gap.html          # Standalone skill-gap analysis
│   ├── applications.html       # Standalone application tracker
│   ├── tailoring.html          # Standalone cover letter generator
│   ├── career-rag.html         # Standalone career resources Q&A
│   ├── interview-agent.html    # Standalone interview prep workspace
│   ├── css/style.css           # Shared styling
│   ├── js/                     # api.js + per-page scripts
│   └── README.md               # Frontend-specific notes
├── migrations/                 # Alembic migrations (versions/)
├── scripts/                    # seed_db.py & ingest_career_resources.py
├── tests/                      # Pytest suite across all modules
├── .env.example                # Required environment variables
├── alembic.ini                 # Alembic configuration
├── docker-compose.yml          # Local dev stack (API + PostgreSQL)
├── Dockerfile                  # Container definition
├── requirements.txt            # Python dependencies
└── README.md                   # Project documentation
```

## Local setup

1. Create a local environment file:

```bash
cp .env.example .env
```

2. Fill in the values in `.env`, especially:

- `DATABASE_URL` (PostgreSQL connection string)
- `SECRET_KEY` (JWT signing secret)
- `GROQ_API_KEY` (and optionally `LLM_MODEL` / `GROQ_MODEL`)
- `TAVILY_API_KEY` (company research for cover letters)
- `JOB_API_APP_ID` and `JOB_API_KEY` (Adzuna credentials; `JOB_API_BASE_URL` defaults to `https://api.adzuna.com/v1/api/jobs`)

3. Install dependencies:

```bash
pip install -r requirements.txt
```

4. Initialize the database and optionally ingest career resources:

```bash
# Option A: Alembic migrations (recommended)
alembic upgrade head

# Option B: quick local dev (creates all tables directly from models)
python -m scripts.seed_db

# Optional: populate the Chroma vector store for Career Q&A
python -m scripts.ingest_career_resources
```

5. Start the backend API:

```bash
uvicorn app.main:app --reload
```

The API is available at `http://127.0.0.1:8000`:
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI schema: `http://127.0.0.1:8000/openapi.json`
- Health check: `http://127.0.0.1:8000/health`

6. Start the frontend (in a second terminal):

```bash
cd frontend
python -m http.server 5500
```

Then open `http://127.0.0.1:5500` in your browser. (Serving over HTTP avoids `file://` origin CORS issues; see [`frontend/README.md`](frontend/README.md).)

## Docker

```bash
docker-compose up --build
```

This starts PostgreSQL (`db`) and the FastAPI backend (`api` on port `8000`), persisting Postgres data in a Docker volume and local `./data` (resumes and Chroma vector store) via bind mount. Serve `frontend/` separately on port `5500` as shown above.

## Module conventions

- Each feature folder has a `router.py` for HTTP concerns and a `service.py` (or dedicated orchestrator) for business logic.
- `app/models/` defines database tables (`users`, `profiles`, `work_experiences`, `education`, `skills`, `applications`, `skill_gap_reports`, `practice_sessions`, `practice_answers`); `app/schemas/` defines Pydantic API contracts.
- LLM calls go through `app/llm/client.py` (or `app/llm/groq_client.py` for `interview_agent` and `career_rag`) rather than instantiating ad-hoc provider clients.
- User memory is centralized in `app/memory/`.
- `app/pipeline/` is the only module that chains multiple feature services together.

## Testing

```bash
pytest tests/ -v
```
