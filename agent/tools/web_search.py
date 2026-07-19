from __future__ import annotations

import requests

from .http_utils import default_headers, request_json


class WikipediaSearchTool:
    """Wikipedia-backed lookup for factual web questions."""

    def search(self, query: str) -> str:
        """Return a concise summary for the best Wikipedia title match."""

        query = (query or "").strip()
        if not query:
            return ""

        payload = request_json(
            "GET",
            "https://en.wikipedia.org/w/api.php",
            params={
                "action": "query",
                "list": "search",
                "srsearch": query,
                "srlimit": 1,
                "format": "json",
            },
            timeout=20,
        )
        results = payload.get("query", {}).get("search", [])
        titles = [results[0].get("title")] if results else []
        if not titles:
            return ""

        title = titles[0]
        summary_resp = requests.get(
            f"https://en.wikipedia.org/api/rest_v1/page/summary/{title}",
            headers=default_headers(),
            timeout=15,
        )
        summary_resp.raise_for_status()
        summary = summary_resp.json()
        return (summary.get("extract") or "").strip()
