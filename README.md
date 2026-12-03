# Bug Reproduction & Triage Assistant

**IT314 Software Engineering — Group 9**  
*Dhirubhai Ambani University (formerly DA-IICT)*

---

## 📌 Project Overview

Bug reports submitted by testers and end users often arrive as messy, unstructured paragraphs that leave out crucial reproduction steps, expected vs. actual behaviour, logs, or system environment. 

The **Bug Reproduction & Triage Assistant** is an intelligent web application designed to turn raw, informal bug reports into structured, developer-ready issues. It automatically extracts key details using LLMs, verifies and sanitizes sensitive data (PII/secrets), flags missing reproduction info, suggests severity and priority through a deterministic rules engine, and detects duplicates against past issues using vector embeddings. 

Developers can edit generated sections, take duplicate decisions, and export finalized reports directly to GitHub as formatted issues.

---

## 🌐 Live Deployment

| | URL |
|---|---|
| **Application** | https://bug-reproduction-triage-assistant.vercel.app |
| **API documentation (Swagger UI)** | https://bug-reproduction-triage-assistant.onrender.com/docs |

The React frontend is hosted on **Vercel**, and the FastAPI backend on **Render**. The frontend forwards every `/api` request to the backend (`frontend/vercel.json`), so the browser sees one origin and the session cookie works without CORS. The backend sleeps when idle on Render's free tier, so the first request after a quiet period can take up to a minute.

---

## 🚀 Sprint Progress (Sprint 1 to Sprint 5)

This project was built iteratively across 5 Scrum sprints. All five are complete:

- **Sprint 1: Core Foundation & Ingestion**
  - Project architecture setup (FastAPI + PostgreSQL + React/Vite in Docker).
  - User authentication with salted Argon2 password hashing and JWT sessions.
  - Raw bug report submission, listing, and persistent database storage.

- **Sprint 2: LLM Extraction, Masking & Clarification**
  - Automatic extraction of title, actual vs. expected behavior, repro steps, and environment.
  - Client-side and server-side secret/PII masking preview before sending data to LLM.
  - Dynamic completeness scoring and automated follow-up question generation for missing info.

- **Sprint 3: Triage Engine & Semantic Duplicate Detection**
  - Deterministic triage rules engine suggesting bug severity, priority, and reproducibility.
  - Vector duplicate search using local embeddings (`sentence-transformers/all-MiniLM-L6-v2` via FastEmbed).
  - CLI utility to ingest and index historical GitHub bug issues into vector storage.

- **Sprint 4: Human-in-the-Loop Refinement & GitHub Integration**
  - Section-by-section inline report editing with override persistence surviving re-analysis.
  - Duplicate candidate decisions (marking candidates as *Duplicate* or *Not a Duplicate*).
  - Secure GitHub integration: Fernet-encrypted Personal Access Token (PAT) storage and direct issue filing.
  - Interactive Analytics dashboard tracking triage acceptance rates and bug volume over time.

- **Sprint 5: Administration, Explainability, Testing & Deployment**
  - Admin portal: account deactivation and reactivation, duplicate-threshold settings and automatic corpus import settings, behind an administrator-only route.
  - Automatic background sync of the duplicate corpus from a GitHub repository.
  - "Why similar" explanations for every duplicate candidate, and a triage change log showing who changed what and when.
  - App shell, landing page and dashboard; image and PDF attachments on reports; most-often-missing fields in analytics.
  - Full testing: 100% white-box coverage, black-box system and acceptance tests, end-to-end browser tests, mutation and non-functional testing (see [`docs/testing/`](docs/testing/README.md)).
  - Production deployment on Vercel (frontend) and Render (backend and database).

---

## 🏗️ Architecture & Tech Stack

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2
- **Database & Storage:** PostgreSQL 16, pgvector
- **AI & NLP:** Google Gemini Flash API (field extraction & follow-up questions)
- **Vector Search:** FastEmbed (`all-MiniLM-L6-v2`) for local cosine similarity search
- **Security:** Argon2 hashing, Fernet symmetric encryption for stored GitHub tokens
- **Frontend:** TypeScript, React 18, Vite, Tailwind CSS, TanStack React Query, Recharts, Lucide Icons
- **Testing & Quality:** Pytest (603 tests), Vitest + React Testing Library (250 tests), Playwright end-to-end tests in Chromium and Firefox, mutmut mutation testing, 100% line and branch coverage enforced in CI, Ruff, ESLint, Prettier, pre-commit hooks
- **Infrastructure:** Docker & Docker Compose multi-container stack; GitHub Actions CI; Vercel and Render hosting

---

## 💻 Quickstart & Local Setup

### Prerequisites
- [Docker Desktop](https://www.docker.com/) (or Docker Engine with Compose)
- [Node.js 20+](https://nodejs.org/) & npm
- [Python 3.12+](https://www.python.org/)
- Git

### 1. Clone & Setup Environment

```bash
git clone https://github.com/Kartik21407/Bug-Reproduction-Triage-Assistant.git
cd Bug-Reproduction-Triage-Assistant
```

Create `.env` from template:
```bash
cp .env.example .env
```

Generate secure secrets for JWT and GitHub token encryption:
```bash
# JWT Secret
python -c "import secrets; print(secrets.token_urlsafe(32))"

# Fernet Key for GitHub PAT encryption
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```
Paste both generated keys into `.env` under `JWT_SECRET_KEY` and `TOKEN_ENCRYPTION_KEY`.

---

### 2. Run with Docker Compose

Start the full stack (PostgreSQL, Backend API, and Vite Frontend):
```bash
docker compose up --build
```

- **Frontend Client:** http://localhost:5173
- **FastAPI Docs (Swagger UI):** http://localhost:8000/docs
- **Database:** `localhost:5432`

---

### 3. Apply Database Migrations

Apply Alembic migrations to set up all tables and relationships:
```bash
docker compose exec backend alembic upgrade head
```

---

### 4. Seed the Duplicate Detection Corpus

Index real-world bug issues to enable vector search matching:
```bash
# Fetch bug issues from an open-source project
docker compose exec backend python -m app.corpus.cli fetch-github nextcloud/server --label bug --limit 300 --out /tmp/issues.json

# Import and compute FastEmbed embeddings
docker compose exec backend python -m app.corpus.cli import /tmp/issues.json
```

---

## 🧪 Running Tests & Quality Checks

### Backend (Python)
From `backend/`:
```bash
# Linting & Formatting
ruff check .
ruff format --check .

# Run pytest suite with the 100% coverage gate
pytest --cov
```

### Frontend (React)
From `frontend/`:
```bash
# Linting & Formatting
npm run lint
npm run format:check

# Run Vitest suite (component-level GUI tests) with the 100% coverage gate
npm run test:coverage

# End-to-end GUI tests in real Chromium and Firefox (Playwright).
# Starts the real backend on a throwaway SQLite database and the Vite dev
# server by itself; needs the backend's Python dependencies installed.
npx playwright install chromium firefox   # first time only
npm run test:e2e
```

Every push and pull request runs all of the above in GitHub Actions (`.github/workflows/ci.yml`). Test reports, results and methodology are in [`docs/testing/`](docs/testing/README.md).

---

## 📁 Repository Structure

```text
├── backend/
│   ├── alembic/              # Database migration scripts
│   ├── app/
│   │   ├── analysis/         # Extraction prompts, schema & verification
│   │   ├── api/              # REST routes (auth, reports, duplicates, github, analytics)
│   │   ├── corpus/           # Embeddings generator & vector search
│   │   ├── github/           # GitHub REST client & Fernet security
│   │   ├── models/           # SQLAlchemy database entities
│   │   ├── report/           # Report persistence store & Markdown export
│   │   ├── schemas/          # Pydantic request/response schemas
│   │   └── triage/           # Rules engine for severity & priority
│   ├── system_tests/         # Black-box system, acceptance & NFR test scripts; E2E test server
│   └── tests/                # Full pytest test suite (models, api, report)
├── frontend/
│   ├── src/
│   │   ├── components/       # UI components, section editor & charts
│   │   ├── hooks/            # Custom React Query hooks
│   │   ├── pages/            # Application views (Report, Review, GitHub, Analytics)
│   │   ├── types/            # TypeScript contracts
│   │   └── router.tsx        # Application routing
│   ├── src/tests/            # Vitest unit & integration tests
│   └── e2e/                  # Playwright end-to-end browser tests
├── docs/
│   ├── testing/              # Test reports (unit, system, acceptance, GUI, mutation, NFR) & raw results
│   └── Software_Engineering_Requirements_Report.pdf
├── .github/workflows/ci.yml  # CI: lint, format, type check, tests with coverage gate, E2E
├── docker-compose.yml        # Multi-container orchestration
└── requirements.txt          # Python dependencies
```

---

## 👥 Team Members (Group 9)

| Name | Student ID |
| :--- | :--- |
| **Kartik Shah** | 202401084 |
| **Katuri Anushree** | 202401086 |
| **Muneet Sadhwani** | 202401123 |
| **Kevin Rank** | 202401091 |
| **Dhruv Nagani** | 202401124 |
| **Harshil Patel** | 202401144 |
| **Dev Parmar** | 202401138 |
| **Priyanshi Kotadiya** | 202401097 |
| **Yashraj Jadeja** | 202401072 |
| **Shubham Mishra** | 202301100 |

---
