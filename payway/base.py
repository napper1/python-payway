from __future__ import annotations

import time
from collections.abc import Callable
from logging import getLogger
from typing import Any

import requests

from payway.constants import REQUEST_TIMEOUT, RETRYABLE_STATUS_CODES

logger = getLogger(__name__)


class BaseRequest:
    session = requests.Session()
    session_no_headers = requests.Session()
    max_retries: int = 0
    retry_delay: float = 1.0

    def _get(self, url: str, params: dict[str, Any] | None = None) -> requests.Response:
        return self._send_with_retries(
            lambda: self.session_no_headers.get(url, params=params, timeout=REQUEST_TIMEOUT),
            can_retry=True,
        )

    def _send_with_retries(self, send: Callable[[], requests.Response], *, can_retry: bool) -> requests.Response:
        """
        Resend on network errors and HTTP 429/503 per PayWay's retry guidance
        https://www.payway.com.au/docs/rest.html#network-errors
        Requests without an Idempotency-Key must pass can_retry=False: retrying
        them could double-charge. Other statuses (including 500/502/504) are
        returned as-is.
        """
        retries = self.max_retries if can_retry else 0
        for attempt in range(retries):
            try:
                response = send()
            except (requests.ConnectionError, requests.Timeout) as exc:
                logger.warning("PayWay request failed (%s), retrying", exc)
                time.sleep(self._retry_wait(attempt, None))
                continue
            if response.status_code not in RETRYABLE_STATUS_CODES:
                return response
            logger.warning("PayWay responded %s, retrying", response.status_code)
            time.sleep(self._retry_wait(attempt, response))
        return send()

    def _retry_wait(self, attempt: int, response: requests.Response | None) -> float:
        retry_after = response.headers.get("Retry-After") if response is not None else None
        if retry_after and retry_after.isdigit():
            return float(retry_after)
        return self.retry_delay * (attempt + 1)
