# Architecture — OSS Maintainer OS

## Modular Monolith Boundaries
- `app/core`: Configuration (`OSSM_*`), Fernet `TokenVault`, HMAC webhook verification, 4-tier `ActionLevel` permission guards, secret-redacting logging.
- `app/integrations`: Hardened async `GitHubClient` (ETag caching, rate-limit handling, exponential backoff) and `PulseClient` (`opensource-pulse`).
- `app/modules/registry`: Repository registration, encrypted connection management, idempotent GitHub sync.
- `app/modules/intelligence`: Stack detector, local/remote file inventory, engineering quality & security scanner.
- `app/modules/readiness`: 14-criterion deterministic Contribution Readiness Auditor.
- `app/modules/governance`: Versioned policy engine, compliance evaluator, safe configuration file preview generator.
- `app/modules/issues` & `app/modules/mentorship`: Issue classification/quality auditing, contributor profiles, onboarding, and skill-matched recommendations.
- `app/modules/pull_requests`: Diff analysis separating deterministic findings from advisory AI suggestions, CI correlation, and review checklists.
- `app/modules/analytics` & `app/modules/notifications`: Real-data metrics, snapshots, deduplicated alerts, and replay-protected GitHub webhook processing.
- `app/modules/agents` & `app/modules/workflows`: 10 bounded agents with Ollama + deterministic fallback, and approval-gated workflow automation.
