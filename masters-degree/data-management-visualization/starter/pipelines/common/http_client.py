"""Polite HTTP client: one request at a time, fixed pause, retry with exponential backoff.

The User-Agent names the project type, never a person or e-mail address.
"""
from __future__ import annotations

import time

import requests

USER_AGENT = "epl-monitoring-coursework/1.0 (non-commercial student project; python-requests)"
RETRY_STATUS = {429, 500, 502, 503, 504}


class PoliteSession:
    def __init__(self, delay_s: float = 2.0, retries: int = 4, backoff_s: float = 5.0, timeout_s: float = 60.0):
        self.delay_s, self.retries, self.backoff_s, self.timeout_s = delay_s, retries, backoff_s, timeout_s
        self._s = requests.Session()
        self._s.headers["User-Agent"] = USER_AGENT
        self._last = 0.0

    def get(self, url: str) -> requests.Response:
        for attempt in range(self.retries + 1):
            wait = self.delay_s - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            r = self._s.get(url, timeout=self.timeout_s)
            self._last = time.monotonic()
            if r.status_code not in RETRY_STATUS:
                r.raise_for_status()
                return r
            time.sleep(self.backoff_s * 2 ** attempt)      # 5 s, 10 s, 20 s, 40 s
        r.raise_for_status()
        return r

    def close(self) -> None:
        self._s.close()
