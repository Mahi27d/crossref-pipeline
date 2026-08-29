import os
import time
from typing import Iterator, Tuple

import httpx

BASE_URL = "https://api.crossref.org/v1/works"


class CrossrefClient:
    def __init__(self, token: str, mailto: str = "", rows: int = 1000):
        self.token = token.strip()
        self.mailto = mailto.strip()
        self.rows = max(1, min(int(rows), 1000))
        self.timeout = float(os.getenv("CROSSREF_TIMEOUT", "60"))
        self.max_retries = int(os.getenv("CROSSREF_MAX_RETRIES", "5"))

    def _headers(self):
        token = self.token
        if token.lower().startswith("bearer "):
            auth = token
        else:
            auth = f"Bearer {token}"
        return {
            "Crossref-Plus-API-Token": auth,
            "User-Agent": f"CrossrefStreamlitPipeline/1.0 (mailto:{self.mailto})",
            "Accept": "application/json",
        }

    def _get(self, params):
        with httpx.Client(timeout=self.timeout, headers=self._headers()) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    response = client.get(BASE_URL, params=params)
                    if response.status_code in (429, 500, 502, 503, 504):
                        if attempt >= self.max_retries:
                            response.raise_for_status()
                        retry_after = response.headers.get("Retry-After")
                        delay = float(retry_after) if retry_after and retry_after.isdigit() else min(60, 2 ** attempt)
                        time.sleep(delay)
                        continue
                    response.raise_for_status()
                    return response.json()
                except (httpx.TimeoutException, httpx.NetworkError):
                    if attempt >= self.max_retries:
                        raise
                    time.sleep(min(60, 2 ** attempt))
        raise RuntimeError("Crossref request failed")

    def iter_works(self, start_date, end_date, work_type) -> Iterator[Tuple[int, list, int, str]]:
        cursor = "*"
        page = 0
        total = 0
        while True:
            page += 1
            params = {
                "filter": f"from-created-date:{start_date},until-created-date:{end_date},type:{work_type}",
                "rows": self.rows,
                "cursor": cursor,
            }
            if self.mailto:
                params["mailto"] = self.mailto
            payload = self._get(params)
            message = payload.get("message", {})
            items = message.get("items", [])
            total = int(message.get("total-results", 0))
            next_cursor = message.get("next-cursor")
            yield page, items, total, next_cursor
            if not items or len(items) < self.rows or not next_cursor or next_cursor == cursor:
                break
            cursor = next_cursor
