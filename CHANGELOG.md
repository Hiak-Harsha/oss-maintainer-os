# Changelog

All notable changes to **OSS Maintainer OS** are documented in this file.
This project follows [Conventional Commits](https://www.conventionalcommits.org/).

## [Unreleased]
- Added MIT `LICENSE`, `CHANGELOG.md`, and `feature_request.yml` issue template.

## [1.0.0] - 2026-12-14
### Added
- Modular monolith backend (FastAPI, SQLAlchemy 2.0, Alembic, 22 normalized tables).
- 14-criterion deterministic Contribution Readiness Auditor (`C01`–`C14`).
- 6 mandatory Organization Checkpoints (`CP1`–`CP6`) & versioned Policy Engine.
- Approved GitHub Bot (`apply-pr`, `post-comment`, `protect-branch`) with 4-tier permissions (`observe` → `recommend` → `prepare` → `execute`).
- Always-on background reconciliation daemon (`worker.py`) with ETag sync and regression alerts.
- Deep Python AST quality & security analyzer.
- 10 bounded AI agents (Ollama `llama3.2:latest` with deterministic fallback) & Command Center.
- 10-screen React + TypeScript + Tailwind + Recharts operations UI with `Ctrl+K` Command Palette.
- Ecosystem APIs (`/api/v1/ecosystem/*`) for `gsoc-navigator-os` and `opensource-pulse`.

### Fixed
- Deduplicated `awaiting_approval` workflow executions in org checkpoint enforcement.
- Prevented `Import Account` from undeleting excluded repositories or dropping metadata.
- Persisted `AnalyticsSnapshot` records during scheduler cycles.
- Added global action feedback banner, auto-loaded readiness reports, repo/open filters, and `Protect Branch` UI control.
- Updated `.github/dependabot.yml` to scan `/backend` (`pip`) and `/frontend` (`npm`).
