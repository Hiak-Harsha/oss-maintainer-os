# Contributing to OSS Maintainer OS

Welcome! **OSS Maintainer OS** follows standard open-source organization governance. Direct pushes to `main`, unreviewed merges, and failing CI checks are blocked by branch protection.

---

## 1. Contribution Workflow (Step-by-Step)

1. **Find or Open an Issue First**
   - Pick an open issue (look for `good first issue` if you are new) or open a new issue using `.github/ISSUE_TEMPLATE/bug_report.yml` before starting major work.
2. **Fork & Clone**
   ```bash
   git clone https://github.com/<your-username>/oss-maintainer-os.git
   cd oss-maintainer-os
   git remote add upstream https://github.com/Hiak-Harsha/oss-maintainer-os.git
   ```
3. **Create a Topic Branch**
   - Always branch from an up-to-date `main` (`git pull upstream main`).
   - Follow the required branch naming convention:
     - `feat/<short-description>` — new feature
     - `fix/<short-description>` — bug fix
     - `docs/<short-description>` — documentation updates
     - `refactor/<short-description>` — code restructuring without behavior change
     - `test/<short-description>` — adding or improving tests
     - `chore/<short-description>` — tooling, dependencies, or CI updates
4. **Make Focused Changes & Follow Standards**
   - Keep changes scoped to the linked issue.
   - Never commit `.env`, API keys, tokens, or `*.db` files.
   - Follow existing module boundaries (`app/core`, `app/integrations`, `app/modules`, `app/api/v1`).

---

## 2. Commit Message Rules

All commits **must** follow [Conventional Commits](https://www.conventionalcommits.org/):

```text
<type>(<optional-scope>): <concise imperative summary>
```

Examples:
- `feat(readiness): add license check to criterion C11`
- `fix(webhooks): reject replay deliveries with duplicate ID`
- `docs(readme): document local Ollama setup`
- `test(bot): verify draft PR creation requires explicit approval`

---

## 3. Local Verification Before Opening a PR

Run all checks locally before pushing your branch:

```powershell
# Backend lint + tests
cd backend
.\.venv\Scripts\ruff.exe check app tests --ignore E501
.\.venv\Scripts\pytest.exe -v

# Frontend tests + TypeScript & Vite build
cd ..\frontend
npm test
npm run build
```

---

## 4. How to Submit a Pull Request

1. Push your branch to your fork:
   ```bash
   git push origin feat/<short-description>
   ```
2. Open a Pull Request against `Hiak-Harsha/oss-maintainer-os:main` using `.github/PULL_REQUEST_TEMPLATE.md`.
3. **Required PR Metadata:**
   - **Title:** Must follow Conventional Commits (`feat: ...`, `fix: ...`).
   - **Linked Issue:** Include `Fixes #<issue-number>` in the PR description.
   - **Checklist:** Confirm tests, lint, and documentation checks are complete.
   - Open as a **Draft PR** if work is still in progress; mark **Ready for review** only when all checks pass.

---

## 5. Review & Merge Rules (Enforced by GitHub)

No contributor can bypass these gates to merge into `main`:
- **CI Status Checks:** Both `backend` (`ruff` + `pytest`) and `frontend` (`vitest` + `tsc` + `vite build`) must pass.
- **Branch Up-to-Date:** Your branch must be up to date with `main` before merging.
- **Code Owner Approval:** At least **1 approval** from `.github/CODEOWNERS` is required; new commits dismiss stale approvals.
- **Conversation Resolution:** All review comments/threads must be resolved before merge.
- **No Force Pushes / No Direct Pushes:** Direct commits and force-pushes to `main` are disabled.

---

## 6. Code of Conduct & Security

- All participants must follow [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md).
- To report a security vulnerability, follow [SECURITY.md](SECURITY.md) — **never** disclose vulnerabilities in public issues or PRs.
