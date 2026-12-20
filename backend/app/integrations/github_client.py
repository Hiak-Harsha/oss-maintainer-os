"""Hardened async GitHub REST API client with ETag caching, rate-limit handling, and retries."""

import asyncio
import base64
import logging
from dataclasses import dataclass
from typing import Any

import httpx

logger = logging.getLogger(__name__)


class GitHubAPIError(Exception):
    """Raised when GitHub API returns an unrecoverable error."""

    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(f"GitHub API {status_code}: {message}")
        self.status_code = status_code
        self.message = message


@dataclass
class GitHubResponse:
    """Wrapper holding parsed JSON, ETag, and rate-limit metadata."""

    data: Any
    etag: str | None = None
    not_modified: bool = False
    rate_limit_remaining: int | None = None


class GitHubClient:
    """Async GitHub REST client with backoff, ETag support, and pagination."""

    def __init__(
        self,
        token: str | None = None,
        base_url: str = "https://api.github.com",
        timeout: float = 12.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout
        self.transport = transport
        self._headers: dict[str, str] = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "OSS-Maintainer-OS/0.1",
        }
        if token:
            self._headers["Authorization"] = f"Bearer {token}"

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        etag: str | None = None,
        max_retries: int = 3,
    ) -> GitHubResponse:
        url = path if path.startswith("http") else f"{self.base_url}{path}"
        headers = dict(self._headers)
        if etag:
            headers["If-None-Match"] = etag

        async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            for attempt in range(max_retries):
                try:
                    resp = await client.request(method, url, headers=headers, params=params)
                except httpx.RequestError as exc:
                    if attempt == max_retries - 1:
                        raise GitHubAPIError(0, f"Network error: {exc}") from exc
                    await asyncio.sleep(0.5 * (2**attempt))
                    continue

                remaining_raw = resp.headers.get("X-RateLimit-Remaining")
                remaining = (
                    int(remaining_raw) if remaining_raw and remaining_raw.isdigit() else None
                )

                if resp.status_code == 304:
                    return GitHubResponse(
                        data=None,
                        etag=resp.headers.get("ETag"),
                        not_modified=True,
                        rate_limit_remaining=remaining,
                    )

                if resp.status_code in (429, 500, 502, 503, 504):
                    if attempt == max_retries - 1:
                        raise GitHubAPIError(resp.status_code, resp.text[:300])
                    retry_after = resp.headers.get("Retry-After")
                    delay = (
                        float(retry_after)
                        if retry_after and retry_after.isdigit()
                        else 0.5 * (2**attempt)
                    )
                    logger.warning(
                        "GitHub transient %s on %s; retrying in %.1fs",
                        resp.status_code,
                        path,
                        delay,
                    )
                    await asyncio.sleep(min(delay, 5.0))
                    continue

                if resp.status_code >= 400:
                    raise GitHubAPIError(resp.status_code, resp.text[:300])

                return GitHubResponse(
                    data=resp.json(),
                    etag=resp.headers.get("ETag"),
                    not_modified=False,
                    rate_limit_remaining=remaining,
                )

        raise GitHubAPIError(0, "Exhausted retries")

    async def get_authenticated_user(self) -> dict[str, Any]:
        res = await self._request("GET", "/user")
        return res.data

    async def list_user_repositories(self, per_page: int = 50) -> list[dict[str, Any]]:
        res = await self._request(
            "GET",
            "/user/repos",
            params={"per_page": per_page, "sort": "updated", "affiliation": "owner,collaborator"},
        )
        return res.data if isinstance(res.data, list) else []

    async def get_repository(
        self, owner: str, name: str, etag: str | None = None
    ) -> GitHubResponse:
        return await self._request("GET", f"/repos/{owner}/{name}", etag=etag)

    async def get_contents(
        self, owner: str, name: str, path: str = ""
    ) -> list[dict[str, Any]] | dict[str, Any]:
        clean = path.lstrip("/")
        endpoint = (
            f"/repos/{owner}/{name}/contents/{clean}"
            if clean
            else f"/repos/{owner}/{name}/contents"
        )
        res = await self._request("GET", endpoint)
        return res.data

    async def get_file_text(self, owner: str, name: str, path: str) -> str | None:
        try:
            data = await self.get_contents(owner, name, path)
        except GitHubAPIError as exc:
            if exc.status_code == 404:
                return None
            raise
        if isinstance(data, dict) and data.get("encoding") == "base64" and data.get("content"):
            return base64.b64decode(data["content"]).decode("utf-8", errors="replace")
        return None

    async def list_issues(
        self, owner: str, name: str, state: str = "open", per_page: int = 30
    ) -> list[dict[str, Any]]:
        res = await self._request(
            "GET",
            f"/repos/{owner}/{name}/issues",
            params={"state": state, "per_page": per_page, "sort": "updated", "direction": "desc"},
        )
        items = res.data if isinstance(res.data, list) else []
        return [item for item in items if "pull_request" not in item]

    async def list_pull_requests(
        self, owner: str, name: str, state: str = "open", per_page: int = 30
    ) -> list[dict[str, Any]]:
        res = await self._request(
            "GET",
            f"/repos/{owner}/{name}/pulls",
            params={"state": state, "per_page": per_page, "sort": "updated", "direction": "desc"},
        )
        return res.data if isinstance(res.data, list) else []

    async def get_pull_request_files(
        self, owner: str, name: str, pr_number: int, per_page: int = 100
    ) -> list[dict[str, Any]]:
        res = await self._request(
            "GET",
            f"/repos/{owner}/{name}/pulls/{pr_number}/files",
            params={"per_page": per_page},
        )
        return res.data if isinstance(res.data, list) else []

    async def list_commits(self, owner: str, name: str, per_page: int = 30) -> list[dict[str, Any]]:
        res = await self._request(
            "GET", f"/repos/{owner}/{name}/commits", params={"per_page": per_page}
        )
        return res.data if isinstance(res.data, list) else []

    async def list_workflow_runs(
        self, owner: str, name: str, per_page: int = 20
    ) -> list[dict[str, Any]]:
        res = await self._request(
            "GET", f"/repos/{owner}/{name}/actions/runs", params={"per_page": per_page}
        )
        if isinstance(res.data, dict):
            return res.data.get("workflow_runs", [])
        return []

    async def get_community_profile(self, owner: str, name: str) -> dict[str, Any]:
        try:
            res = await self._request("GET", f"/repos/{owner}/{name}/community/profile")
            return res.data if isinstance(res.data, dict) else {}
        except GitHubAPIError as exc:
            if exc.status_code in (403, 404):
                return {}
            raise

    async def get_branch_protection(
        self, owner: str, name: str, branch: str
    ) -> dict[str, Any] | None:
        try:
            res = await self._request("GET", f"/repos/{owner}/{name}/branches/{branch}/protection")
            return res.data if isinstance(res.data, dict) else None
        except GitHubAPIError as exc:
            if exc.status_code in (403, 404):
                return None
            raise

    async def _mutate(self, method: str, path: str, json_body: dict[str, Any]) -> dict[str, Any]:
        """Execute an authorized write request against GitHub REST API."""
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self.timeout, transport=self.transport) as client:
            resp = await client.request(method, url, headers=self._headers, json=json_body)
            if resp.status_code >= 400:
                raise GitHubAPIError(resp.status_code, resp.text[:300])
            return resp.json() if resp.text else {}

    async def get_branch_sha(self, owner: str, name: str, branch: str) -> str:
        res = await self._request("GET", f"/repos/{owner}/{name}/git/ref/heads/{branch}")
        return str((res.data.get("object") or {}).get("sha", ""))

    async def create_branch(self, owner: str, name: str, new_branch: str, from_sha: str) -> dict[str, Any]:
        return await self._mutate(
            "POST",
            f"/repos/{owner}/{name}/git/refs",
            {"ref": f"refs/heads/{new_branch}", "sha": from_sha},
        )

    async def upsert_file(
        self,
        owner: str,
        name: str,
        path: str,
        content: str,
        message: str,
        branch: str,
    ) -> dict[str, Any]:
        encoded = base64.b64encode(content.encode("utf-8")).decode("ascii")
        return await self._mutate(
            "PUT",
            f"/repos/{owner}/{name}/contents/{path.lstrip('/')}",
            {"message": message, "content": encoded, "branch": branch},
        )

    async def create_pull_request(
        self,
        owner: str,
        name: str,
        *,
        title: str,
        body: str,
        head: str,
        base: str,
        draft: bool = True,
    ) -> dict[str, Any]:
        return await self._mutate(
            "POST",
            f"/repos/{owner}/{name}/pulls",
            {"title": title, "body": body, "head": head, "base": base, "draft": draft},
        )

    async def create_issue_comment(
        self, owner: str, name: str, issue_number: int, body: str
    ) -> dict[str, Any]:
        return await self._mutate(
            "POST",
            f"/repos/{owner}/{name}/issues/{issue_number}/comments",
            {"body": body},
        )

    async def put_branch_protection(
        self,
        owner: str,
        name: str,
        branch: str,
        *,
        required_approvals: int = 1,
        enforce_admins: bool = False,
        required_contexts: list[str] | None = None,
    ) -> dict[str, Any]:
        status_checks = (
            {"strict": True, "contexts": required_contexts}
            if required_contexts is not None
            else None
        )
        return await self._mutate(
            "PUT",
            f"/repos/{owner}/{name}/branches/{branch}/protection",
            {
                "required_status_checks": status_checks,
                "enforce_admins": enforce_admins,
                "required_pull_request_reviews": {
                    "dismiss_stale_reviews": True,
                    "require_code_owner_reviews": True,
                    "required_approving_review_count": required_approvals,
                },
                "restrictions": None,
                "required_conversation_resolution": True,
                "allow_force_pushes": False,
                "allow_deletions": False,
            },
        )

    async def create_check_run(
        self,
        owner: str,
        name: str,
        *,
        head_sha: str,
        check_name: str = "OSS Governance Gate",
        conclusion: str = "success",
        title: str = "Governance & Policy Check",
        summary: str = "",
    ) -> dict[str, Any]:
        """Publish a native GitHub Check Run result (requires GitHub App Checks:write scope)."""
        return await self._mutate(
            "POST",
            f"/repos/{owner}/{name}/check-runs",
            {
                "name": check_name,
                "head_sha": head_sha,
                "status": "completed",
                "conclusion": conclusion,
                "output": {"title": title, "summary": summary[:65000]},
            },
        )
