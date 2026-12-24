import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from groq import RateLimitError
from streamlit.testing.v1 import AppTest

from groq_rate_limiting import (
    RollingRequestLimiter,
    bounded_retry_delay,
    classify_rate_limit,
    create_triage_state,
    rows_by_status,
    successful_results,
    unfinished_indexes,
)


class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


class FakeRateLimitError(Exception):
    def __init__(
        self,
        message: str,
        headers: dict[str, str],
    ) -> None:
        super().__init__(message)
        self.response = SimpleNamespace(headers=headers)
        self.body = {"error": {"message": message}}


class RollingRequestLimiterTests(unittest.TestCase):
    def test_eleventh_request_waits_for_rolling_window_slot(self) -> None:
        clock = FakeClock()
        sleeps: list[float] = []

        def record_sleep(seconds: float) -> None:
            sleeps.append(seconds)
            clock.sleep(seconds)

        limiter = RollingRequestLimiter(
            rpm_limit=10,
            request_interval_seconds=7.0,
            clock=clock,
            sleep=record_sleep,
        )
        for _ in range(11):
            limiter.execute(lambda: None)

        self.assertEqual(limiter.request_count, 9)
        self.assertEqual(len(sleeps), 10)
        self.assertEqual(clock.now, 70.0)

    def test_tpm_429_uses_provider_reset(self) -> None:
        error = FakeRateLimitError(
            "Rate limit reached for tokens per minute",
            {
                "x-ratelimit-limit-tokens": "8000",
                "x-ratelimit-remaining-tokens": "0",
                "x-ratelimit-reset-tokens": "6s",
            },
        )

        details = classify_rate_limit(error)

        self.assertEqual(details.kind, "TPM")
        self.assertEqual(details.limit_tokens, 8000)
        self.assertEqual(details.retry_after_seconds, 6.0)

    def test_rpm_429_uses_retry_after(self) -> None:
        error = FakeRateLimitError(
            "Rate limit reached for requests per minute",
            {
                "retry-after": "6",
                "x-ratelimit-limit-requests": "10",
                "x-ratelimit-remaining-requests": "0",
                "x-ratelimit-reset-requests": "4s",
            },
        )

        details = classify_rate_limit(error)

        self.assertEqual(details.kind, "RPM")
        self.assertEqual(details.limit_requests, 10)
        self.assertEqual(details.retry_after_seconds, 6.0)

    def test_retry_delay_respects_provider_and_backoff_cap(self) -> None:
        provider_delay = classify_rate_limit(
            FakeRateLimitError(
                "requests per minute limit exceeded",
                {"retry-after": "6"},
            )
        )
        large_backoff = classify_rate_limit(
            FakeRateLimitError(
                "requests per minute limit exceeded",
                {},
            )
        )

        self.assertEqual(bounded_retry_delay(provider_delay, 1), 6.0)
        self.assertEqual(bounded_retry_delay(large_backoff, 100), 30.0)


class TriageStateTests(unittest.TestCase):
    def test_successful_results_survive_failed_ticket(self) -> None:
        state = create_triage_state(("signature",), 2)
        state["rows"][0]["status"] = "success"
        state["rows"][0]["result"] = {"ticket_id": "1"}
        state["rows"][1]["status"] = "failed"
        state["rows"][1]["error"] = "rate limit"

        self.assertEqual(successful_results(state), [{"ticket_id": "1"}])
        self.assertEqual(unfinished_indexes(state), [1])
        self.assertEqual(rows_by_status(state, "failed")[0]["error"], "rate limit")

    def test_retry_indexes_exclude_successful_tickets(self) -> None:
        state = create_triage_state(("signature",), 3)
        state["rows"][0]["status"] = "success"
        state["rows"][1]["status"] = "failed"
        state["rows"][2]["status"] = "pending"

        self.assertEqual(unfinished_indexes(state), [1, 2])


class StreamlitRerunTests(unittest.TestCase):
    def test_rerun_does_not_repeat_api_requests(self) -> None:
        calls = {"models": 0, "chat": 0}

        class FakeGroq:
            def __init__(self, **_kwargs) -> None:
                self.models = SimpleNamespace(
                    list=lambda: (
                        calls.__setitem__("models", calls["models"] + 1)
                        or SimpleNamespace(data=[SimpleNamespace(id="openai/gpt-oss-20b")])
                    )
                )
                self.chat = SimpleNamespace(
                    completions=SimpleNamespace(
                        create=lambda **_kwargs: (
                            calls.__setitem__("chat", calls["chat"] + 1)
                            or SimpleNamespace(
                                choices=[
                                    SimpleNamespace(
                                        message=SimpleNamespace(
                                            content=(
                                                '{"category":"Technical",'
                                                '"priority":"P3",'
                                                '"priority_reason":"Minor issue",'
                                                '"reply":"We will review it."}'
                                            )
                                        )
                                    )
                                ]
                            )
                        )
                    )
                )

        with patch("groq.Groq", FakeGroq), patch.dict(
            "os.environ",
            {
                "GROQ_API_KEY": "test-key-not-a-real-secret",
                "GROQ_REQUEST_INTERVAL_SECONDS": "0",
                "GROQ_RPM_LIMIT": "12",
                "GROQ_MAX_RETRIES": "3",
            },
        ):
            app = AppTest.from_file("app.py", default_timeout=60).run()
            app.file_uploader[0].set_value(
                [
                    (
                        "ticket.csv",
                        (
                            "ticket_id,customer_tier,channel,subject,"
                            "description,created_at\n"
                            "1,Pro,Email,Issue,Connection fails,"
                            "2026-12-15T10:00:00Z\n"
                        ).encode("utf-8"),
                        "text/csv",
                    )
                ]
            ).run()
            app.button[0].click().run()
            calls_after_run = dict(calls)
            app.run()

        self.assertEqual(calls_after_run, {"models": 1, "chat": 1})
        self.assertEqual(calls, calls_after_run)
        self.assertEqual(len(app.exception), 0)

    def test_ten_successes_one_failure_and_failed_ticket_retry(self) -> None:
        calls = {"models": 0, "chat": 0}
        fail_once = True

        class FakeGroq:
            def __init__(self, **_kwargs) -> None:
                self.models = SimpleNamespace(
                    list=lambda: (
                        calls.__setitem__("models", calls["models"] + 1)
                        or SimpleNamespace(data=[SimpleNamespace(id="openai/gpt-oss-20b")])
                    )
                )
                self.chat = SimpleNamespace(
                    completions=SimpleNamespace(create=self.create_chat)
                )

            def create_chat(self, **_kwargs):
                nonlocal fail_once
                calls["chat"] += 1
                if fail_once and calls["chat"] == 11:
                    fail_once = False
                    response = httpx.Response(
                        429,
                        headers={
                            "retry-after": "0",
                            "x-ratelimit-limit-requests": "10",
                            "x-ratelimit-remaining-requests": "0",
                            "x-ratelimit-reset-requests": "0s",
                        },
                        request=httpx.Request(
                            "POST",
                            "https://api.groq.com/openai/v1/chat/completions",
                        ),
                    )
                    raise RateLimitError(
                        "requests per minute limit exceeded",
                        response=response,
                        body={
                            "error": {
                                "message": "requests per minute limit exceeded"
                            }
                        },
                    )
                return SimpleNamespace(
                    choices=[
                        SimpleNamespace(
                            message=SimpleNamespace(
                                content=(
                                    '{"category":"Technical",'
                                    '"priority":"P3",'
                                    '"priority_reason":"Minor issue",'
                                    '"reply":"We will review it."}'
                                )
                            )
                        )
                    ]
                )

        rows = [
            (
                f"{index},Pro,Email,Issue,Connection fails,"
                "2026-12-15T10:00:00Z"
            )
            for index in range(1, 12)
        ]
        csv_text = (
            "ticket_id,customer_tier,channel,subject,description,created_at\n"
            + "\n".join(rows)
            + "\n"
        )

        with patch("groq.Groq", FakeGroq), patch.dict(
            "os.environ",
            {
                "GROQ_API_KEY": "test-key-not-a-real-secret",
                "GROQ_REQUEST_INTERVAL_SECONDS": "0",
                "GROQ_RPM_LIMIT": "100",
                "GROQ_MAX_RETRIES": "0",
            },
        ):
            app = AppTest.from_file("app.py", default_timeout=60).run()
            app.file_uploader[0].set_value(
                [("tickets.csv", csv_text.encode("utf-8"), "text/csv")]
            ).run()
            app.button[0].click().run()

            metric_values = {
                metric.label: metric.value for metric in app.metric
            }
            self.assertEqual(metric_values["Successfully triaged"], "10")
            self.assertEqual(metric_values["Failed"], "1")
            self.assertEqual(metric_values["Pending"], "0")
            self.assertEqual(calls["chat"], 11)

            retry_button = next(
                button
                for button in app.button
                if button.label == "Retry Failed Tickets"
            )
            retry_button.click().run()

        metric_values = {
            metric.label: metric.value for metric in app.metric
        }
        self.assertEqual(metric_values["Successfully triaged"], "11")
        self.assertEqual(metric_values["Failed"], "0")
        self.assertEqual(metric_values["Pending"], "0")
        self.assertEqual(calls["chat"], 12)
        self.assertEqual(len(app.exception), 0)


if __name__ == "__main__":
    unittest.main()
