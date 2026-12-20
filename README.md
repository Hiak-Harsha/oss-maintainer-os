<p align="center">
  <img src="docs/assets/hero-banner.svg" alt="OSS Maintainer OS — Repository Governance, Contribution Intelligence & Engineering Analytics" width="100%" />
</p>

<p align="center">
  <a href="https://github.com/Hiak-Harsha/oss-maintainer-os/actions/workflows/ci.yml"><img src="https://github.com/Hiak-Harsha/oss-maintainer-os/actions/workflows/ci.yml/badge.svg" alt="CI Pipeline" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11%2B-1E3A5F?logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="https://fastapi.tiangolo.com/"><img src="https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white" alt="FastAPI" /></a>
  <a href="https://react.dev/"><img src="https://img.shields.io/badge/React-18%20%7C%20TypeScript-3178C6?logo=react&logoColor=white" alt="React + TypeScript" /></a>
  <a href="https://opensource.org/licenses/MIT"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT" /></a>
</p>

> **Core Philosophy:** Every repository should have clear contribution rules, every contributor should know what to do, every pull request should follow a consistent review process, and every maintainer should know what needs attention—even when no browser tab is open.

---

## Why OSS Maintainer OS?

Most GitHub tools are passive statistics dashboards or generic AI chatbots. **OSS Maintainer OS** is a standalone, API-first **technical co-maintainer** built as a modular monolith that continuously oversees multiple GitHub repositories:

- **Deterministic Governance First:** Branch naming, Conventional Commits, file presence, CI status, Python AST complexity, and 14-criterion readiness scoring are 100% deterministic.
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

## 4-Tier Permission & Bot Execution Lifecycle

```mermaid
sequenceDiagram
    participant GH as GitHub Repo / Webhook
    participant Daemon as Scheduler & Core Engine
    participant Maintainer as Human Maintainer
    participant Bot as GitHub Bot (EXECUTE Tier)

    GH->>Daemon: ETag Sync or Signed Webhook (X-Hub-Signature-256)
    Note over Daemon: 1. OBSERVE: Store repo, issues, PRs, commits, CI runs
    Daemon->>Daemon: 2. RECOMMEND: Run 14-Criterion Readiness & 6 Org Checkpoints
    Daemon->>Maintainer: Emit deduplicated alert & awaiting_approval workflow
    Note over Daemon: 3. PREPARE: Generate CONTRIBUTING.md, SECURITY.md, ci.yml previews
    Maintainer->>Bot: Explicit Approval (approved: true)
    Note over Bot: 4. EXECUTE: Open Draft PR or Post Review Comment + AuditEvent
    Bot->>GH: Draft PR (chore/ossm-governance-pack) or Advisory Comment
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

| Checkpoint ID | Gate Name | What It Verifies |
|---|---|---|
| `CP1_GOVERNANCE_DOCS` | Contribution & Conduct Docs | `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, and `SECURITY.md` present |
| `CP2_TEMPLATES_AND_OWNERSHIP` | Templates & Ownership | `PULL_REQUEST_TEMPLATE.md`, `ISSUE_TEMPLATE/`, and `CODEOWNERS` present |
| `CP3_CI_AND_TESTS` | Automated Tests & CI Gate | Automated test suite and `.github/workflows/*.yml` active |
| `CP4_COMMIT_AND_BRANCH_DISCIPLINE` | Commit & Branch Policy | Conventional Commits (`feat:`, `fix:`) and branch naming compliance |
| `CP5_SECURITY_HYGIENE` | Security & Dependencies | Zero open critical findings + `SECURITY.md` + `.github/dependabot.yml` |
| `CP6_HUMAN_APPROVAL_GATE` | Maintainer Review Gate | Branch protection / minimum human approval (`min_approvals >= 1`) |

### 3. Approved GitHub Bot (`EXECUTE` Tier)
- **Open Draft Governance PR (`POST /api/v1/repositories/{id}/governance/apply-pr`):** Creates branch `chore/ossm-governance-pack`, commits only missing governance files (including monorepo-aware `.github/dependabot.yml` and `feature_request.yml`), and opens a **draft Pull Request** on GitHub.
- **Publish Native GitHub Check Run (`POST /api/v1/pull-requests/{id}/publish-check`):** Publishes an `OSS Governance Gate` Check Run directly on the PR commit (`success` / `action_required`).
- **Post Advisory PR Comment (`POST /api/v1/pull-requests/{id}/post-comment`):** Posts deterministic findings + non-blocking advisory suggestions onto a GitHub PR after explicit approval (`"approved": true`).
- **Enable Org Branch Protection (`POST /api/v1/repositories/{id}/governance/protect-branch`):** Enforces `CODEOWNERS` review, conversation resolution, stale review dismissal, and blocks direct/force pushes.
- **Webhook Auto-Triage (`POST /api/v1/webhooks/github`):** Automatically upserts and deterministically analyzes incoming `pull_request` and `issues` events on registered repositories.

### 4. Deep Python AST Quality & Security Analyzer
When `local_path` is attached, statically parses Python source files via `ast` to track:
- Total functions, branch complexity (`>= 10`), long functions (`> 60` lines), bare `except:` blocks, missing public docstrings, and unsafe calls (`eval`, `exec`, `shell=True`).
- Powers the **`good first issue` Auto-Drafter** (`GET /api/v1/repositories/{id}/good-first-issue-drafts`) to propose scoped starter tasks with acceptance criteria.

### 5. 10 Bounded AI Agents & Command Center
- `repository_auditor`, `contribution_mentor`, `issue_analyst`, `pr_reviewer`, `governance_agent`, `security_analyst`, `analytics_analyst`, `maintenance_advisor`, `documentation_agent`, `notification_prioritization_agent`.
- Natural-language **Maintainer Command Center** (`/api/v1/command-center/query`) and **Specialized Agent Runner** (`/api/v1/agents/{name}/run`) grounded strictly in synchronized database telemetry, with instant deterministic mode or optional local Ollama (`llama3.2:latest`).

---

## Web Operations Interface (11 Lazy-Loaded Screens + `Ctrl+K` Command Palette)

| Screen | Purpose |
|---|---|
| **Overview** | Portfolio KPIs, health, readiness & merge lead-time summary across all connected repositories |
| **Repositories** | Inventory, one-click **Import Account**, GitHub sync, 14-criterion Readiness Report, **AST Deep Scan Metrics**, and **Security Findings** |
| **Contributors** | Add/update contributors, skill-matched **Issue Recommendations**, and **Onboarding Guide** modals |
| **Issues** | Repo/open filters, Issue Quality Auditor, **Improve Template**, **Mentorship Guide**, and **`good first issue` Auto-Drafter** |
| **Pull Requests** | Repo/open filters, deterministic vs. advisory findings, **Review Checklist** modal + history, and **Post Bot Comment** |
| **Governance** | **6 Org Checkpoints**, live **Compliance Rate**, visual **Policy Editor & Version History**, previews, **Protect Branch**, and **Open Draft PR** |
| **Analytics** | Recharts Health vs. Readiness BarChart, **Historical Health Trend LineChart**, and **Contributor Analytics Table** |
| **Workflows** | **Custom Workflow Builder**, **Run Scheduler Now**, `awaiting_approval` checkpoints, and execution logs |
| **Notifications** | Deduplicated alert inbox (readiness regressions, policy violations, CI failures) |
| **AI Command** | Natural-language maintainer Q&A + **10-Agent Runner** with optional local Ollama toggle |
| **Settings** | Encrypted **GitHub Connections Vault**, **OpenSource Pulse** status, and searchable **`audit_events` Log** |

---

## REST API Surface (`/api/v1`)

| Domain | Key Endpoints |
|---|---|
| **Registry & Auth** | `POST /connections`, `POST /repositories`, `POST /registry/import-account`, `POST /repositories/{id}/sync`, `GET /audit-events` |
| **Intelligence & Readiness** | `POST /repositories/{id}/scan`, `POST /repositories/{id}/readiness`, `GET /repositories/{id}/security-findings` |
| **Governance & Bot** | `POST /policies`, `GET /repositories/{id}/compliance`, `POST /repositories/{id}/governance/preview`, `POST /repositories/{id}/governance/apply-pr`, `POST /organizations/enforce-checkpoints` |
| **Issues & Mentorship** | `POST /repositories/{id}/issues/audit`, `GET /issues/{id}/mentorship`, `POST /contributors`, `POST /repositories/{id}/onboarding/{contributor_id}` |
| **Pull Requests** | `GET /pull-requests`, `POST /pull-requests/{id}/analyze`, `POST /pull-requests/{id}/reviews`, `POST /pull-requests/{id}/post-comment` |
| **Analytics & Daemon** | `GET /analytics/overview`, `GET /analytics/repositories/{id}`, `GET /scheduler/status`, `POST /scheduler/run-now` |
| **Notifications & Webhooks** | `GET /notifications`, `POST /notifications/{id}/read`, `POST /webhooks/github` |
| **AI & Workflows** | `GET /agents`, `POST /command-center/query`, `GET /workflows`, `POST /workflows/{id}/trigger`, `POST /workflow-executions/{id}/approve` |
| **Ecosystem** | `GET /ecosystem/readiness`, `GET /ecosystem/issues`, `GET /ecosystem/health`, `GET /ecosystem/pulse-signals` |

---

## Repository Structure

```text
oss-maintainer-os/
├── backend/
│   ├── alembic/                  # SQLAlchemy 2.0 migrations
│   ├── app/
│   │   ├── api/v1/               # Versioned FastAPI routers
│   │   ├── core/                 # Config, Fernet TokenVault, 4-tier security, secret redaction
│   │   ├── db/                   # Engine, session, base mixins
│   │   ├── integrations/         # Hardened GitHubClient, GitHub Bot, PulseClient
│   │   ├── models/               # 22 normalized ORM models
│   │   └── modules/              # registry, intelligence, readiness, governance, issues,
│   │                             # mentorship, pull_requests, analytics, notifications,
│   │                             # scheduler, workflows, agents
│   ├── tests/                    # 15 pytest unit, integration, webhook & bot tests
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/client.ts         # Typed API client
│   │   ├── App.tsx               # 10-screen UI + Ctrl+K Command Palette + Modals
│   │   └── tests/                # Vitest + React Testing Library
│   └── Dockerfile
├── docs/                         # Architecture, Security, Testing, Roadmap & SVG assets
├── docker-compose.yml            # PostgreSQL 16 + Backend + Frontend
└── .env.example
```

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

## Environment Variables (`.env.example`)

| Variable | Default | Purpose |
|---|---|---|
| `OSSM_DATABASE_URL` | `sqlite:///./oss_maintainer_os.db` | SQLite (dev) or PostgreSQL connection string |
| `OSSM_ENCRYPTION_KEY` | *(auto-generated in dev)* | Fernet key for encrypting stored GitHub tokens |
| `OSSM_ADMIN_API_KEY` | `dev-local-admin-key` | `X-API-Key` for non-debug API authentication |
| `OSSM_GITHUB_WEBHOOK_SECRET` | `""` | HMAC-SHA256 secret for `/api/v1/webhooks/github` |
| `OSSM_SCHEDULER_ENABLED` | `true` | Enable/disable the always-on background daemon |
| `OSSM_SCHEDULER_INTERVAL_SECONDS` | `900` | Reconciliation interval in seconds |
| `OSSM_AI_PROVIDER` | `ollama` | AI provider (`ollama` with deterministic fallback) |
| `OSSM_OLLAMA_MODEL` | `llama3.2:latest` | Local Ollama model name |
| `OSSM_PULSE_BASE_URL` | `http://localhost:8001` | Upstream `opensource-pulse` API URL |
| `OSSM_DISCORD_WEBHOOK_URL` | `""` | Optional Discord webhook for critical/high alerts |
| `OSSM_TELEGRAM_BOT_TOKEN` | `""` | Optional Telegram bot token for critical/high alerts |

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
