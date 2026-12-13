# OSS Maintainer OS

**Open-Source Repository Governance · Contribution Intelligence · Engineering Analytics**

[![CI Pipeline](https://github.com/Hiak-Harsha/oss-maintainer-os/actions/workflows/ci.yml/badge.svg)](https://github.com/Hiak-Harsha/oss-maintainer-os/actions/workflows/ci.yml)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-1E3A5F?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![React + TypeScript](https://img.shields.io/badge/React-18%20%7C%20TypeScript-3178C6?logo=react&logoColor=white)](https://react.dev/)
[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](https://opensource.org/licenses/MIT)

> **Core Philosophy:** Every repository should have clear contribution rules, every contributor should know what to do, every pull request should follow a consistent review process, and every maintainer should know what needs attention—even when no browser tab is open.

---

## Why OSS Maintainer OS?

Most GitHub tools are passive statistics dashboards or generic AI chatbots. **OSS Maintainer OS** is a standalone, API-first **technical co-maintainer** built as a modular monolith that continuously oversees multiple GitHub repositories:

- **Deterministic Governance First:** Branch naming, Conventional Commits, file presence, CI status, AST complexity, and 14-criterion readiness scoring are 100% deterministic.
- **Bounded AI Second:** 10 specialized agents (powered by local **Ollama `llama3.2:latest`** with automatic deterministic fallback) explain, mentor, and prioritize using `<untrusted_data>` prompt-injection delimiters.
- **Always-On Background Daemon:** Periodically syncs repositories via ETags, detects readiness regressions, enforces org checkpoints, and dispatches deduplicated alerts even when the UI is closed.
- **4-Tier Permission Model (`Observe → Recommend → Prepare → Execute`):** Mutating GitHub operations (opening draft governance PRs, posting PR review comments, approving workflows) are strictly gated behind explicit maintainer approval and logged to `audit_events`.

---

## System Architecture

```mermaid
flowchart TB
    UI["React + TypeScript + Tailwind UI<br/>10 Operational Screens · Ctrl+K Command Palette"]
    API["FastAPI Gateway (/api/v1)<br/>Fernet Token Vault · HMAC Webhooks · 4-Tier Permissions"]

    subgraph Core["Deterministic Governance & Intelligence Core"]
        REG["Repository Registry & ETag Sync"]
        SCAN["Repo & AST Deep Analyzer"]
        READY["14-Criterion Readiness Auditor"]
        GOV["Policy Engine & 6 Org Checkpoints"]
        ISSUE["Issue Quality Auditor & Mentorship"]
        PR["PR Intelligence & Review Engine"]
    end

    subgraph Auto["Continuous Operations & AI"]
        DAEMON["Always-On Reconciliation Daemon"]
        BOT["Approved GitHub Bot (Draft PRs & Comments)"]
        AGENTS["10 Bounded AI Agents (Ollama + Fallback)"]
        NOTIF["Deduplicated Alerts (In-App / Discord / Telegram)"]
    end

    DB[("SQLAlchemy 2.0 + Alembic<br/>SQLite (Dev) / PostgreSQL 16 (Prod)")]
    PULSE["opensource-pulse<br/>(External Community Intel)"]
    GSOC["gsoc-navigator-os<br/>(Contributor Strategy)"]

    UI <-->|REST API| API
    API --> Core
    API --> Auto
    Core --> DB
    Auto --> DB
    PULSE -->|Signals| API
    API -->|/api/v1/ecosystem/*| GSOC
```

---

## Key Capabilities & Modules

### 1. 14-Criterion Contribution Readiness Auditor
Evaluates every connected repository across measurable criteria (`C01`–`C14`) with explicit evidence, severity, confidence, and a prioritized remediation plan:

| Category | Criteria Evaluated |
|---|---|
| **Documentation** | `C01` Newcomer understandability (`README.md`), `C12` Architecture documentation |
| **Development Setup** | `C02` Install & quickstart instructions, `C03` `.env.example` & dev setup |
| **Contribution Policies** | `C04` `CONTRIBUTING.md`, `C10` PR template & branch protection, `C13` `CODE_OF_CONDUCT.md`, `C14` `CODEOWNERS` |
| **Issue Hygiene** | `C05` Issue templates & description quality, `C06` `good first issue` availability |
| **Testing & CI/CD** | `C07` Reproducible test suite, `C08` GitHub Actions CI, `C09` Linting & type checking |
| **Security** | `C11` `SECURITY.md` & `.github/dependabot.yml` |

### 2. Organization Checkpoints & Enforcement Gates
Enforces **6 org-grade checkpoints** across all repositories (especially those with active contributions):

1. `CP1_GOVERNANCE_DOCS` — `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, and `SECURITY.md` present.
2. `CP2_TEMPLATES_AND_OWNERSHIP` — `PULL_REQUEST_TEMPLATE.md`, `ISSUE_TEMPLATE/`, and `CODEOWNERS` present.
3. `CP3_CI_AND_TESTS` — Automated test suite and `.github/workflows/*.yml` active.
4. `CP4_COMMIT_AND_BRANCH_DISCIPLINE` — Conventional Commits & branch naming compliance.
5. `CP5_SECURITY_HYGIENE` — Zero open critical security findings + `SECURITY.md` + Dependabot.
6. `CP6_HUMAN_APPROVAL_GATE` — Branch protection / minimum human approval policy active.

When a repository fails checkpoints, the engine creates an **`awaiting_approval` workflow execution** and a **deduplicated `policy_violation` notification**.

### 3. Approved GitHub Bot (`EXECUTE` Tier)
- **Open Draft Governance PR (`POST /api/v1/repositories/{id}/governance/apply-pr`):** Creates branch `chore/ossm-governance-pack`, commits only missing governance files (never overwriting existing files), and opens a **draft Pull Request** on GitHub.
- **Post Advisory PR Comment (`POST /api/v1/pull-requests/{id}/post-comment`):** Posts deterministic findings + non-blocking advisory suggestions onto a GitHub PR after explicit approval.

### 4. Deep Python AST Quality & Security Analyzer
When a `local_path` is attached, statically parses Python source files via `ast` to track:
- Total functions, branch complexity (`>= 10`), long functions (`> 60` lines), bare `except:` blocks, missing public docstrings, and unsafe calls (`eval`, `exec`, `shell=True`).

### 5. 10 Bounded AI Agents & Command Center
- `repository_auditor`, `contribution_mentor`, `issue_analyst`, `pr_reviewer`, `governance_agent`, `security_analyst`, `analytics_analyst`, `maintenance_advisor`, `documentation_agent`, `notification_prioritization_agent`.
- Natural-language **Maintainer Command Center** (`/api/v1/command-center/query`) answers questions grounded strictly in synchronized database telemetry.

---

## Ecosystem Integration

OSS Maintainer OS is independently deployable and cleanly separated from your sibling OSS platforms:

- **Consumes `opensource-pulse`:** Fetches external community signals via `GET /api/v1/ecosystem/pulse-signals` without duplicating external Discourse/RSS monitoring.
- **Serves `gsoc-navigator-os`:** Exposes `GET /api/v1/ecosystem/readiness`, `GET /api/v1/ecosystem/issues`, and `GET /api/v1/ecosystem/health` for contributor issue matching and readiness checks.

---

## Quick Start (Local Development)

### Prerequisites
- **Python 3.11+** (tested on `3.14.3`)
- **Node.js 18+** (tested on `24.18.0`)
- **Optional:** [Ollama](https://ollama.com) with `ollama pull llama3.2:latest` (automatic deterministic fallback when offline)

### 1. Environment Configuration
```powershell
Copy-Item .env.example .env
```

### 2. Backend Setup & Database Migration
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\pip.exe install -e ".[dev]"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
- Interactive OpenAPI Docs: `http://localhost:8000/docs`
- Scheduler Daemon Status: `http://localhost:8000/api/v1/scheduler/status`

### 3. Frontend Setup
```powershell
cd frontend
npm install
npm run dev
```
- Web UI: `http://localhost:5173` (Press **`Ctrl+K`** for the Command Palette)

*(If port `8000` or `5173` is occupied, set `VITE_PORT` and `VITE_API_TARGET` when launching Vite and `--port` on Uvicorn.)*

### 4. Docker Compose (PostgreSQL 16 + Backend + Frontend)
```powershell
docker compose up --build
```
- Frontend UI: `http://localhost:3000`
- Backend API: `http://localhost:8000`

---

## Verification & Testing

```powershell
# Backend unit, integration, security, and bot tests + linter
cd backend
.\.venv\Scripts\pytest.exe -v
.\.venv\Scripts\ruff.exe check app tests --ignore E501

# Frontend component tests + TypeScript & Vite production build
cd ..\frontend
npm test
npm run build
```

---

## Documentation
- [Architecture Overview](docs/architecture.md)
- [Security & 4-Tier Permissions Model](docs/security.md)
- [Testing Guide](docs/testing.md)
- [Roadmap & Known Limitations](docs/roadmap.md)
- [Contributing Guidelines](CONTRIBUTING.md)
- [Security Policy](SECURITY.md)
