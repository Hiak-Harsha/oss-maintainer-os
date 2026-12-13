# Security & Permissions Model

1. **Token Encryption:** GitHub PATs / App tokens are encrypted at rest via Fernet (`OSSM_ENCRYPTION_KEY`) and never returned in API responses or logs.
2. **Log Redaction:** `SecretRedactingFilter` masks `ghp_`, `gho_`, `github_pat_`, and `Bearer` tokens.
3. **Webhook Integrity:** `/api/v1/webhooks/github` verifies `X-Hub-Signature-256` HMAC-SHA256 and deduplicates `X-GitHub-Delivery` IDs in `webhook_deliveries`.
4. **4-Tier Permission Model:**
   - `observe`: Read-only sync and telemetry.
   - `recommend`: Audits, readiness scores, and issue/PR findings.
   - `prepare`: Preview generation for `CONTRIBUTING.md`, `SECURITY.md`, templates, and CI YAML.
   - `execute`: Mutating operations; blocked (`403 Forbidden`) unless `approved=True` and logged to `audit_events`.
5. **Prompt-Injection Defense:** Untrusted repository/issue/PR text is wrapped in `<untrusted_data>` delimiters before any LLM call. No untrusted contributor code is executed on the host.
