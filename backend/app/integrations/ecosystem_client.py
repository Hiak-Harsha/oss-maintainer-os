"""Client for consuming OpenSource Pulse (oss-community-sentinel) external intelligence."""

from typing import Any

import httpx


class PulseClient:
    """Non-blocking REST client for opensource-pulse."""

    def __init__(self, base_url: str, api_key: str = "", timeout: float = 5.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    async def fetch_recent_signals(self, limit: int = 10) -> dict[str, Any]:
        headers = {"X-API-Key": self.api_key} if self.api_key else {}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.get(
                    f"{self.base_url}/api/v1/signals",
                    params={"limit": limit},
                    headers=headers,
                )
                if resp.status_code == 200:
                    return {"available": True, "data": resp.json()}
                return {"available": False, "status_code": resp.status_code, "data": []}
        except httpx.RequestError:
            return {"available": False, "error": "opensource-pulse unreachable", "data": []}
