"""HTTP client for api.erabot.ai."""

from __future__ import annotations

import time
from typing import Any

import httpx


class ErabotAPIError(Exception):
    """Generic API failure."""


class AuthError(ErabotAPIError):
    """401/403 from the API."""


class ErabotAPIClient:
    def __init__(
        self,
        api_url: str,
        api_key: str | None,
        httpx_client: httpx.Client | None = None,
    ):
        self.api_url = api_url.rstrip("/")
        self.api_key = api_key
        self._own_client = httpx_client is None
        self._client = httpx_client or httpx.Client(timeout=60.0)

    def close(self):
        if self._own_client:
            self._client.close()

    def _headers(self) -> dict[str, str]:
        if not self.api_key:
            raise AuthError("ERABOT_API_KEY not set. Sign up at https://erabot.ai for a free key.")
        return {"Authorization": f"Bearer {self.api_key}"}

    def submit_paste_scan(self, code: str) -> dict[str, Any]:
        resp = self._client.post(
            f"{self.api_url}/api/scans/submit",
            headers=self._headers(),
            data={"source": "paste", "code": code},
        )
        if resp.status_code in (401, 403):
            raise AuthError(self._error_message(resp, "unauthorized"))
        if not resp.is_success:
            raise ErabotAPIError(f"HTTP {resp.status_code}: {resp.text[:200]}")
        return resp.json()

    def poll_scan(self, job_id: str, *, max_seconds: int = 120, interval_seconds: float = 2.0) -> dict[str, Any]:
        deadline = time.time() + max_seconds
        while time.time() < deadline:
            resp = self._client.get(
                f"{self.api_url}/api/scans/{job_id}",
                headers=self._headers(),
            )
            if resp.is_success:
                body = resp.json()
                if body.get("status") in ("complete", "failed"):
                    return body
            time.sleep(interval_seconds)
        raise ErabotAPIError(f"Scan {job_id} did not complete within {max_seconds}s")

    def download_agent_instructions(self, job_id: str) -> str:
        resp = self._client.get(
            f"{self.api_url}/api/scans/{job_id}/agent-instructions.md",
            headers=self._headers(),
        )
        if resp.status_code in (401, 403):
            raise AuthError(self._error_message(resp, "unauthorized"))
        if not resp.is_success:
            raise ErabotAPIError(f"HTTP {resp.status_code}: {resp.text[:200]}")
        return resp.text

    @staticmethod
    def _error_message(resp: httpx.Response, default: str) -> str:
        try:
            body = resp.json()
        except Exception:
            return default
        detail = body.get("detail")
        if isinstance(detail, str):
            return detail
        if isinstance(detail, dict):
            return detail.get("message") or detail.get("error") or default
        return default
