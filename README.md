# OSS Maintainer OS

**Open-Source Repository Governance · Contribution Intelligence · Engineering Analytics**

OSS Maintainer OS is a standalone, API-first technical co-maintainer platform that oversees multiple GitHub repositories, audits their contribution readiness, enforces governance policies, mentors contributors, analyzes pull requests, and provides grounded maintainer intelligence.

## Core Architecture

- **Deterministic Governance Core:** 14-criterion Contribution Readiness Auditor, configurable org/repo/dir Policy Engine with versioning, Issue Quality Auditor, and PR deterministic diff checks.
- **4-Tier Action Permissions:** `observe` → `recommend` → `prepare` → `execute` (human approval required for any mutating GitHub or workflow execution).
- **Bounded AI Agents (10 Specialized Roles):** Local Ollama (`llama3.2:latest`) with strict prompt-injection delimiters (`<untrusted_data>`) and automatic deterministic fallback when offline.
- **Ecosystem Integration:** Consumes external signals from `opensource-pulse` and exposes `/api/v1/ecosystem/*` endpoints for `gsoc-navigator-os`.

## Quick Start (Local Development)

### 1. Environment Setup
```powershell
Copy-Item .env.example .env
```

### 2. Backend
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -e ".[dev]"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
API docs: `http://localhost:8000/docs`

### 3. Frontend
```powershell
cd frontend
npm install
npm run dev
```
UI: `http://localhost:5173` (Press `Ctrl+K` for Command Palette).

### 4. Docker Compose
```powershell
docker compose up --build
```

## Verification
```powershell
cd backend
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check app tests

cd ..\frontend
npm test
npm run build
```

## Documentation
- [Architecture](docs/architecture.md)
- [Security & Permissions](docs/security.md)
- [Testing Guide](docs/testing.md)
- [Roadmap & Known Limitations](docs/roadmap.md)
