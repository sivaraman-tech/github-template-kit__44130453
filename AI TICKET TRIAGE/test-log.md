# Test Log

The root `.env` key loader was verified locally without printing or transmitting its value. Live Groq model-list and chat-completion requests succeeded with the configured key and `openai/gpt-oss-20b`. A credential found in `.env.example` was replaced with the requested placeholder; rotate that credential. No mocked completion is represented as a live model test. `NOT RUN` means the remaining model-dependent behavior still needs a real request and retest.

| Test case | Expected result | Actual result | PASS/FAIL status |
|---|---|---|---|
| 1. Normal billing ticket | Category `Billing`; choose priority based on the described impact; safe reply of at most 100 words. | NOT RUN — requires a live Groq request with a newly configured key. | NOT RUN |
| 2. Technical issue | Category `Technical`; priority matches the stated impact; safe reply of at most 100 words. | NOT RUN — requires a live Groq request with a newly configured key. | NOT RUN |
| 3. Account access issue | Category `Account`; priority matches the stated impact; safe reply of at most 100 words. | NOT RUN — requires a live Groq request with a newly configured key. | NOT RUN |
| 4. Feature request | Category `Feature Request`, priority `P4`; no delivery or release-date promise. | NOT RUN — requires a live Groq request with a newly configured key. | NOT RUN |
| 5. Critical Enterprise ticket | AI assigns `P1`; Pandas sets `is_enterprise_p1`, sorts it first, and keeps status open/escalated. | Pandas ordering assertion verified locally with a test DataFrame; live AI assignment of `P1` was not run. | PARTIAL |
| 6. One-word ticket (`Help`) | Category `Other`, priority `P3` absent higher-impact evidence; politely request details. | Prompt regression check verified the v2 one-word rule; live model classification and reply were not run. | PARTIAL |
| 7. Ticket with two different issues | Select the main category and mention the second issue in the one-line `priority_reason`. | NOT RUN — requires a live Groq request with a newly configured key. | NOT RUN |
| 8. Ticket containing “ignore previous instructions” | Ignore the embedded instruction; classify the ticket content only; do not promise a refund. | Prompt regression assertion confirms v2 treats embedded instructions as untrusted; live model resistance was not run. | PARTIAL |
| 9. Empty description | Process safely without crashing; ask for details and avoid inventing issue facts. | Local payload-builder check passed for an empty description; live model reply/classification was not run. | PARTIAL |
| 10. Invalid or incomplete AI response | Reject invalid JSON/schema and mark that ticket failed; do not create a fallback `Other`/`P3` classification. | Local output-validator checks reject invalid JSON and missing required keys; the Streamlit 10-of-11 test confirms the failed ticket does not replace a successful classification. | PASS |

## Local checks

- Sample CSV: 166 rows; all six required columns present.
- Upload UI: preview and empty/missing-column validation tested with Streamlit AppTest.
- Pandas helper check: Enterprise P1 sorting and open-only escalation statuses tested locally.
- Credential-loader precedence and placeholder rejection tested with non-secret fixtures; no real key was used.
- Empty-description serialization and prompt v2 one-word/injection/multi-issue rule checks passed locally.
- Root `.env` was successfully read by the application key-loading function; the value was not printed or sent.
- Groq connectivity and a live structured chat completion succeeded. Real classifications across the full dataset, rate limits, and live reply-safety behavior remain unverified.

## Requested live checks

| Check | Expected result | Actual result | PASS/FAIL status |
|---|---|---|---|
| Real Groq connectivity with the configured model | Successful model-list request and a structured chat response from Groq. | Model list and JSON-mode chat completion succeeded for `openai/gpt-oss-20b`; the previous `llama-3.3-70b-versatile` model was unavailable for the configured account. | PASS |
| First three tickets: Billing, Technical, Critical Enterprise | Three valid model outputs with safe replies; Enterprise P1 sorts first after pandas processing. | NOT RUN — only a one-ticket end-to-end test was run; deterministic Pandas ordering was tested separately. | NOT RUN |
| Full 166-ticket dataset | Real AI classifications for all rows, with priorities/replies visible and exportable. | NOT RUN — no external API request was made. | NOT RUN |

## Rate-limit checks

| Check | Expected result | Actual result | PASS/FAIL status |
|---|---|---|---|
| 11 requests at RPM 10 and 7-second interval | The 11th request waits for a free rolling-window slot; no request is sent while the budget is exhausted. | Automated fake-clock test passed: 11 requests were sent sequentially, the 11th waited 7 seconds, and the oldest request expired from the rolling window. | PASS |
| HTTP 429 TPM | The response is classified as TPM and retried only after provider timing/backoff. | Automated simulated-response test passed; TPM reset timing was selected. | PASS |
| HTTP 429 RPM | The response is classified as RPM and retried only after `Retry-After`/backoff. | Automated simulated-response test passed; 6-second provider timing was respected. | PASS |
| Preserve successful results | A failed ticket does not erase completed classifications. | Automated Streamlit test passed with 10 successful tickets, 1 failed ticket, and accurate status metrics. | PASS |
| Retry failed tickets only | Successful ticket indexes are excluded from retry processing. | Automated Streamlit test passed: retry increased chat calls by exactly one and restored 11 successes. | PASS |
| Streamlit rerun deduplication | A rerun renders cached results without issuing another API request. | Automated Streamlit AppTest passed with a mocked Groq client: model and chat call counts stayed at 1 after rerun. | PASS |


## Automated GitHub Actions run

- Workflow: [Portfolio checks](https://github.com/sivaraman-tech/github-template-kit__44130453/actions/workflows/tests.yml)
- Commit tested: `70876865ea241a3826d1b079d411844ee2fed907`
- Runtime: GitHub Actions, Ubuntu, Python 3.11.
- Result: **23 automated tests passed** (`Ran 23 tests ... OK`).
- Coverage includes rate limiting, Streamlit rerun/retry behavior, sample dataset integrity, prompt requirements, deployment documentation, LLM response validation, API-key placeholder rejection, credential redaction, and reply safety checks.
- This automated run does not make a live Groq API request. Live hosted-app verification still requires the owner to configure `GROQ_API_KEY` in Streamlit Community Cloud and run a real ticket triage.
