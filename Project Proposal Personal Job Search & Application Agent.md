# Project Proposal: Personal Job Search & Application Agent

We propose building **Personal Job Search & Application Agent**, a web application that takes a job seeker from resume review to tailored applications and interview practice in one workspace, using a FastAPI backend, PostgreSQL, an embedded Chroma vector store, Groq-hosted language models, and a zero-build HTML/CSS/JavaScript frontend.

**Team:** Ahmed Yasser Kamel Sheta, Rawda Abdelsalam Abdelaziz, Salma Mohamed Elsayed, Kareem Ahmed Abdelgawad, Seif Alla Hafez Abuelsaud

## Problem

Job seekers juggle separate tools for resumes, job boards, spreadsheets, cover letters, and interview study. Context is lost between steps, so applications are generic, follow-ups are missed, and preparation is not tied to the role being targeted.

## Proposed solution

One connected pipeline where each stage feeds the next, usable both as a 3-step guided flow (`dashboard.html` → `/pipeline/apply-and-prepare`) and as standalone feature tools (`tools.html`):

- Extract a structured profile (work experience, education, skills) from an uploaded PDF or DOCX resume.
- Search live job listings via Adzuna with keyword, location, country, remote, full-time, and recency filters, then compare a role against the user's profile to get matched skills, missing skills, and a fit summary.
- Tailor resume bullet points, research the target company via Tavily, generate a critiqued cover letter, and track each application through `saved`, `applied`, `interviewing`, `offer`, and `rejected` (with stale-application detection after 14 days).
- Build a personalized multi-day interview-prep plan with generated mock questions, scored answers, and adaptive next steps.
- Answer study questions from ingested career resources using retrieval-augmented generation (RAG).

## Objectives

- Let a user go from resume upload to a tracked, tailored application and personalized interview plan in a single guided session.
- Keep all user data private per account using JWT authentication, with sign-in required for protected features.
- Use AI only where it adds value (extraction, skill-gap analysis, bullet tailoring, cover-letter writing/critique, interview planning/scoring, RAG) and plain software logic for search, persistence, and tracking.
- Run the backend and database locally with Docker Compose and serve the static frontend with no build step or Node.js toolchain.

## System design

| Layer | Choice | Role |
|---|---|---|
| Browser UI | Static HTML, CSS, JavaScript (`frontend/`) | 3-step guided flow (`dashboard.html`) and standalone feature pages (`tools.html`), served locally (e.g., port `5500`) against the FastAPI API |
| API & Orchestration | FastAPI routers, feature services, and `app/pipeline/` | HTTP handling in routers, business logic in services, and end-to-end `/pipeline/apply-and-prepare` orchestration |
| Database | PostgreSQL, SQLAlchemy, Alembic | Users, profiles, applications, skill-gap reports, and interview practice sessions |
| Language model | Groq API via `app/llm/client.py` and `app/llm/groq_client.py` | Extraction, skill-gap analysis, bullet tailoring, cover-letter generation/critique, question generation, scoring, and RAG synthesis |
| Vector store | Embedded Chroma (`chromadb` + `all-MiniLM-L6-v2`) | Career-resource chunks (`app/career_rag/`) and optional semantic job postings (`app/job_rag/`) |
| Integrations | Adzuna, Tavily | Live job search (`app/job_search/`) and company research (`app/tailoring/`) |

The PostgreSQL database holds **nine tables**: `users`, `profiles`, `work_experiences`, `education`, `skills`, `applications`, `skill_gap_reports`, `practice_sessions`, and `practice_answers`. Uploaded resume files are stored on disk under `RESUME_STORAGE_PATH` and referenced by path.

## Work plan

| Phase | Scope | Outcome |
|---|---|---|
| 1. Foundations | Models, JWT authentication, resume file storage, application tracking | Users sign in and keep private records |
| 2. Resume and profile | PDF/DOCX parsing, AI extraction, centralized profile memory (`app/memory/`) | Resume becomes structured, reusable data |
| 3. Job search | Filters, Adzuna job-board client | Users find matching live roles |
| 4. Fit and tailoring | Skill-gap analysis, bullet tailoring, Tavily-grounded cover letters | Users prepare role-specific materials |
| 5. Career resources | Web scraping, chunking, embeddings, Chroma RAG Q&A | Users ask grounded study questions |
| 6. Interview prep | Multi-day plans, mock questions, answer scoring, adaptive nudges | Multi-day practice toward a target role |
| 7. Extensions | Semantic job search (`app/job_rag/`), stale-application detection (`/applications/stale`) | Similarity search module and follow-up detection |
| 8. Guided pipeline & Browser UI | `/pipeline/apply-and-prepare` orchestrator and full `frontend/` web app | End-to-end guided workflow plus standalone tools without needing `/docs` |

## Deliverables

- Working web application with login/signup (`index.html`), the 3-step guided dashboard (`dashboard.html`), and seven standalone tool pages (`tools.html` → CV Upload, Job Search, Skill Gap, Applications, Cover Letter, Career Q&A, Interview Prep).
- End-to-end `/pipeline/apply-and-prepare` endpoint chaining application creation, skill-gap analysis, cover-letter generation, status update, and interview-plan creation.
- Alembic migrations and SQLAlchemy models for the full 9-table schema, plus `scripts/seed_db.py` and `scripts/ingest_career_resources.py`.
- Interactive API documentation at `/docs`, Docker Compose setup (`db` + `api`), and a `pytest` suite in `tests/`.
- Project documentation (`README.md`, `frontend/README.md`, and this proposal).

## Scope and limitations

- Live job search requires valid Adzuna API credentials (`JOB_API_APP_ID`, `JOB_API_KEY`); regular search results are returned on demand and not stored in PostgreSQL unless tracked as an application.
- The backend does not yet provide manual profile-field editing, formatted resume file export, or automated email/push reminders (stale applications are returned via `GET /applications/stale`).
- `app/job_rag/` is implemented as a stretch module and is not currently mounted in `app/main.py`.
- The frontend is served as static files (e.g., via `python -m http.server 5500`) separately from the FastAPI container, and stores the JWT token and in-progress guided/interview UI state in `localStorage`.
- AI and web-research features require provider credentials (`GROQ_API_KEY`, `TAVILY_API_KEY`) in a local `.env` file kept out of source control.

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Resume extraction errors | Validate extracted JSON, display the structured profile for review, and preserve raw resume text |
| LLM output quality or formatting varies | Route calls through central clients with `tenacity` retries and JSON/fallback parsing; ground answers with RAG and Tavily |
| External API limits or outages | Surface explicit `ExternalAPIError` / HTTP 502 responses and keep search/tracking decoupled from AI calls |
| Secrets leaking | Keep all credentials in `.env` (excluded via `.gitignore`), never in code or documentation |

## Success criteria

- A new user completes the full journey (sign up, upload CV, pick a job, run Apply & Prepare, review skill gap & cover letter, update application status, and practice interview questions) through the browser UI without needing `/docs`.
- Each user sees and modifies only their own profile, applications, skill-gap reports, and practice sessions.
- The backend and PostgreSQL stack starts with `docker-compose up --build`, and the frontend connects cleanly over HTTP.
