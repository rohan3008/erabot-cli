"""Tests for ErabotAPIClient (httpx.MockTransport)."""
import httpx
import pytest

from erabot.client import ErabotAPIClient, AuthError, ErabotAPIError


def _client(handler, api_key="sk-test"):
    return ErabotAPIClient(
        api_url="https://api.test.example",
        api_key=api_key,
        httpx_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_submit_paste_scan_hits_submit_endpoint():
    captured = {}

    def handler(req):
        captured["url"] = str(req.url)
        captured["auth"] = req.headers.get("Authorization")
        return httpx.Response(200, json={"job_id": "abc-123", "status": "queued"})

    job = _client(handler).submit_paste_scan(code="print('hi')")
    assert job["job_id"] == "abc-123"
    assert captured["url"].endswith("/api/scans/submit")
    assert captured["auth"] == "Bearer sk-test"


def test_401_raises_auth_error():
    def handler(req):
        return httpx.Response(401, json={"detail": "unauthorized"})

    with pytest.raises(AuthError, match="unauthorized"):
        _client(handler).submit_paste_scan(code="print('hi')")


def test_500_raises_generic_api_error():
    def handler(req):
        return httpx.Response(500, text="boom")

    with pytest.raises(ErabotAPIError, match="HTTP 500"):
        _client(handler).submit_paste_scan(code="x")


def test_no_api_key_raises_auth_error_at_first_call():
    client = ErabotAPIClient(
        api_url="https://api.test.example",
        api_key=None,
        httpx_client=httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))),
    )
    with pytest.raises(AuthError, match="ERABOT_API_KEY not set"):
        client.submit_paste_scan(code="x")


def test_poll_returns_complete_status():
    state = {"calls": 0}

    def handler(req):
        state["calls"] += 1
        if state["calls"] < 2:
            return httpx.Response(200, json={"status": "running"})
        return httpx.Response(200, json={"status": "complete", "job_id": "j1", "findings": []})

    result = _client(handler).poll_scan("j1", max_seconds=5, interval_seconds=0.05)
    assert result["status"] == "complete"


def test_download_agent_instructions_returns_text():
    def handler(req):
        return httpx.Response(200, text="# Agent Instructions\n- do thing")

    md = _client(handler).download_agent_instructions("j1")
    assert "Agent Instructions" in md
