# Roadmap & Known Limitations

## Implemented in v0.1.0
- Complete modular monolith backend (FastAPI + SQLAlchemy 2.0 + Alembic) across all 10 phases.
- 14-criterion Contribution Readiness Auditor, versioned Governance Policy Engine, Issue Quality Auditor, Contributor Mentorship, PR Intelligence, Analytics, Deduplicated Notifications, 10 Bounded AI Agents, Approval-Gated Workflows, and Ecosystem APIs.
- 10-screen React + TypeScript + Tailwind + Recharts UI with `Ctrl+K` Command Palette.

## Known Limitations & Next Steps
- **Automated PR Apply:** Governance file previews (`PREPARE`) are generated safely for review; direct GitHub commit/PR creation (`EXECUTE`) is intentionally gated for future GitHub App installation write-scope integration.
- **Background Scheduler:** Currently triggered via API/webhooks; an APScheduler/Celery worker can be attached for periodic multi-repo reconciliation.
- **Multi-Tenant Auth:** Currently uses `X-API-Key` + local dev mode; full GitHub OAuth session login can be layered onto `users` and `github_connections`.
