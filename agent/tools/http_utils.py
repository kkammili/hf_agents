from __future__ import annotations

import os
from typing import Any

import requests


DEFAULT_USER_AGENT = os.getenv(
    "AGENT_HTTP_USER_AGENT",
    "hf-gaia-agent/1.0 (+https://huggingface.co/spaces; contact: local-dev)",
)


def default_headers(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Return baseline HTTP headers suitable for public APIs."""

    headers = {
        "User-Agent": DEFAULT_USER_AGENT,
        "Accept": "application/json,text/plain,*/*",
    }
    if extra:
        headers.update(extra)
    return headers


def request_json(
    method: str,
    url: str,
    *,
    timeout: int = 30,
    headers: dict[str, str] | None = None,
    **kwargs: Any,
) -> Any:
    """Issue an HTTP request with default headers and return parsed JSON."""

    response = requests.request(method, url, headers=default_headers(headers), timeout=timeout, **kwargs)
    response.raise_for_status()
    return response.json()
