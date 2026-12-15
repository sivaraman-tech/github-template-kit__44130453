from __future__ import annotations

import re
import threading
import time
from collections import deque
from dataclasses import dataclass
from typing import Callable, TypeVar


T = TypeVar("T")


def create_triage_state(
    signature: tuple[object, ...],
    ticket_count: int,
) -> dict[str, object]:
    return {
        "signature": signature,
        "rows": [
            {
                "ticket_index": index,
                "status": "pending",
                "result": None,
                "error": None,
            }
            for index in range(ticket_count)
        ],
    }


def unfinished_indexes(state: dict[str, object]) -> list[int]:
    rows = state["rows"]
    return [
        row["ticket_index"]
        for row in rows
        if row["status"] in {"failed", "pending"}
    ]


def successful_results(state: dict[str, object]) -> list[dict[str, object]]:
    rows = state["rows"]
    return [row["result"] for row in rows if row["status"] == "success"]


def rows_by_status(
    state: dict[str, object],
    status: str,
) -> list[dict[str, object]]:
    rows = state["rows"]
    return [row for row in rows if row["status"] == status]


@dataclass(frozen=True)
class RateLimitDetails:
    kind: str
    retry_after_seconds: float
    limit_requests: int | None
    remaining_requests: int | None
    limit_tokens: int | None
    remaining_tokens: int | None


class RollingRequestLimiter:
    def __init__(
        self,
        rpm_limit: int,
        request_interval_seconds: float,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        if rpm_limit < 1:
            raise ValueError("rpm_limit must be at least 1")
        if request_interval_seconds < 0:
            raise ValueError("request_interval_seconds cannot be negative")
        self.rpm_limit = rpm_limit
        self.request_interval_seconds = request_interval_seconds
        self._clock = clock
        self._sleep = sleep
        self._request_times: deque[float] = deque()
        self._lock = threading.Lock()

    def wait_for_slot(self) -> None:
        with self._lock:
            while True:
                now = self._clock()
                cutoff = now - 60.0
                while self._request_times and self._request_times[0] <= cutoff:
                    self._request_times.popleft()

                wait_seconds = 0.0
                if len(self._request_times) >= self.rpm_limit:
                    wait_seconds = max(
                        wait_seconds,
                        self._request_times[0] + 60.0 - now,
                    )
                if self._request_times:
                    wait_seconds = max(
                        wait_seconds,
                        self._request_times[-1]
                        + self.request_interval_seconds
                        - now,
                    )

                if wait_seconds <= 0:
                    self._request_times.append(now)
                    return
                self._sleep(wait_seconds)

    def execute(self, request: Callable[[], T]) -> T:
        self.wait_for_slot()
        return request()

    @property
    def request_count(self) -> int:
        with self._lock:
            now = self._clock()
            cutoff = now - 60.0
            while self._request_times and self._request_times[0] <= cutoff:
                self._request_times.popleft()
            return len(self._request_times)


def parse_duration_seconds(value: object) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return max(float(value), 0.0)

    text = str(value).strip().lower()
    if not text:
        return None
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return float(text)

    total = 0.0
    matched = False
    for amount, unit in re.findall(
        r"(\d+(?:\.\d+)?)\s*(ms|s|m|h)",
        text,
    ):
        matched = True
        multiplier = {"ms": 0.001, "s": 1.0, "m": 60.0, "h": 3600.0}[unit]
        total += float(amount) * multiplier
    return total if matched else None


def _header(headers: object, name: str) -> object | None:
    if headers is None:
        return None
    getter = getattr(headers, "get", None)
    if getter is None:
        return None
    return getter(name)


def _int_header(headers: object, name: str) -> int | None:
    value = _header(headers, name)
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def classify_rate_limit(error: BaseException) -> RateLimitDetails:
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", None)
    body = getattr(error, "body", None)
    message = ""
    if isinstance(body, dict):
        error_body = body.get("error")
        if isinstance(error_body, dict):
            message = str(error_body.get("message") or "")
    if not message:
        message = str(error)
    normalized_message = message.casefold()

    limit_requests = _int_header(headers, "x-ratelimit-limit-requests")
    remaining_requests = _int_header(headers, "x-ratelimit-remaining-requests")
    limit_tokens = _int_header(headers, "x-ratelimit-limit-tokens")
    remaining_tokens = _int_header(headers, "x-ratelimit-remaining-tokens")

    retry_after = parse_duration_seconds(_header(headers, "retry-after"))
    if retry_after is None:
        retry_after = parse_duration_seconds(_header(headers, "retry-after-ms"))
        if retry_after is not None:
            retry_after /= 1000.0

    token_reset = parse_duration_seconds(
        _header(headers, "x-ratelimit-reset-tokens")
    )
    request_reset = parse_duration_seconds(
        _header(headers, "x-ratelimit-reset-requests")
    )

    if (
        "tokens per minute" in normalized_message
        or "tpm" in normalized_message
        or "token" in normalized_message
        or remaining_tokens == 0
    ):
        kind = "TPM"
        retry_after = max(
            retry_after or 0.0,
            token_reset or 0.0,
        )
    elif (
        "requests per minute" in normalized_message
        or "rpm" in normalized_message
        or "request" in normalized_message
        or remaining_requests == 0
    ):
        kind = "RPM"
        retry_after = max(
            retry_after or 0.0,
            request_reset or 0.0,
        )
    else:
        kind = "UNKNOWN"
        retry_after = max(
            retry_after or 0.0,
            request_reset or 0.0,
            token_reset or 0.0,
        )

    return RateLimitDetails(
        kind=kind,
        retry_after_seconds=retry_after or 0.0,
        limit_requests=limit_requests,
        remaining_requests=remaining_requests,
        limit_tokens=limit_tokens,
        remaining_tokens=remaining_tokens,
    )


def bounded_retry_delay(details: RateLimitDetails, retry_number: int) -> float:
    bounded_backoff = min(30.0, 2.0 ** max(retry_number, 1))
    return max(1.0, bounded_backoff, details.retry_after_seconds)
