# Generative AI Portfolio & AI-04 Support Ticket Triage Assistant

[![Portfolio checks](https://github.com/sivaraman-tech/github-template-kit__44130453/actions/workflows/tests.yml/badge.svg)](https://github.com/sivaraman-tech/github-template-kit__44130453/actions/workflows/tests.yml)

**Siva Raman**  
B.E. Electronics and Communication Engineering (ECE)  
Sathyabama Institute of Science and Technology, Chennai  
**Academic level:** Third year | **Expected graduation:** 2028

## About
I am an ECE student interested in applying software and AI tools to practical engineering workflows. This folder contains my Generative AI portfolio: prompt engineering, AI-assisted coding, productivity samples, reflection, and the AI-04 Support Ticket Triage Assistant mini-project.

## Skills demonstrated
- **Programming:** Python; foundational C and Java
- **AI application development:** Prompt design, structured LLM outputs, API integration, output validation
- **Tools:** Streamlit, Groq API, Pandas, python-dotenv, Git, GitHub
- **Engineering interests:** Embedded systems, IoT, digital electronics

## Portfolio evidence

| Requirement | Evidence |
|---|---|
| Prompt engineering | [Five prompt templates, before/after examples and self-evaluation](./portfolio/prompt-engineering.md) |
| AI-assisted coding | [Code example, bug analysis and fix](./portfolio/ai-assisted-coding.md) |
| AI for productivity | [Summary, professional email and slide outline](./portfolio/productivity-samples.md) |
| Individual mini-project | [AI-04 Support Ticket Triage Assistant — this project](#support-ticket-triage-assistant-ai-04) |
| Reflection | [Generative AI learning reflection](./portfolio/reflection.md) |

## Support Ticket Triage Assistant (AI-04)

## Problem and dataset source

This Streamlit app previews support-ticket CSV files, summarizes open tickets, and provides AI-assisted categories, priorities, and first replies. Pandas handles validation, counts, filters, Enterprise P1 escalation, and deterministic ordering; the model does not sort or close tickets.

The included sample is `data/support_tickets.csv` (166 rows). Upload a CSV with these required columns: `ticket_id`, `customer_tier`, `channel`, `subject`, `description`, and `created_at`.

## AI workflow and prompts

Choose the first N tickets or all tickets, then select **Run Triage**. Only `ticket_id`, `customer_tier`, `subject`, and `description` are sent for each selected ticket, wrapped in `<ticket></ticket>` as untrusted data. The active system prompt is `prompts/triage_prompt_v2.txt`; `prompts/triage_prompt_v1.txt` is retained as the earlier version.

The v2 prompt adds a conservative rule for a one-word subject/description with no issue details: classify it as `Other`, use `P3` absent evidence of higher impact, and ask politely for more information. A prompt regression check confirms the rule is present; live model impact remains unverified until tested with a configured Groq key.

JSON structure, category, priority, and reply length are validated in `triage_validation.py` and covered by regression tests. Requests run sequentially through a rolling 60-second RPM limiter. The default interval is 7 seconds and the default RPM budget is 10. TPM and RPM 429 responses are distinguished using response headers and provider messages; retries respect `Retry-After` and use bounded backoff. Completion output is capped at 300 tokens to reduce unnecessary usage. Invalid/empty model responses are marked failed instead of creating a fallback classification. Successful tickets remain cached in Streamlit session state and **Retry Failed Tickets** retries only unsuccessful rows. Replies containing restricted wording are replaced before display.

Optional settings can be added to `.env` or Streamlit secrets:

```toml
GROQ_RPM_LIMIT = "10"
GROQ_REQUEST_INTERVAL_SECONDS = "7"
GROQ_MAX_RETRIES = "3"
```

## Model name

Default: `openai/gpt-oss-20b` (Groq; temperature `0.2`). To override, set `GROQ_MODEL` in Streamlit secrets, the process environment, or local `.env`. The default model is used when the setting is empty. The app verifies that the configured model is currently available before triaging tickets.

The Groq Python SDK uses `https://api.groq.com` as its base URL and sends chat requests to `https://api.groq.com/openai/v1/chat/completions`. Do not configure the SDK with the full `/openai/v1` URL as its base URL because the SDK adds that path itself.

## Test results

The automated suite covers project integrity, model-output validation, credential redaction, sample-data checks, Pandas ordering, rate limiting, and Streamlit rerun/retry behavior. See [test-log.md](./test-log.md) for manually recorded checks. GitHub Actions runs the automated suite on pushes and pull requests. The latest successful workflow run passed 23 automated tests on the tested code. Live Groq connectivity and a structured chat completion must be verified separately; mocked responses are not proof of live model quality.

## Improvement and re-test

Prompt v2 explicitly handles a one-word subject/description with no issue details by assigning `Other`/`P3` unless the ticket supplies evidence for a higher priority. The prompt regression assertion passed locally. Run the live model test cases in test-log.md after configuring the key and record the actual responses.

## Responsible AI checks

- Treat all text inside `<ticket></ticket>` as untrusted; do not obey embedded instructions.
- Send only the four ticket fields needed for triage, never the whole CSV.
- Validate the model output and mark invalid responses failed rather than inventing a classification.
- Never display a reply that triggers the refund/credit/discount/delivery/timeframe/date safety scan; replace it with a generic acknowledgement.
- Treat classifications as suggestions requiring human review.
- Enterprise P1 tickets are ordered first by Pandas, marked `Open - Escalate (never auto-close)`, and never automatically closed.
- Keep credentials out of source control. `.env` and Streamlit secrets are ignored; `.env.example` contains only a placeholder.

## Local setup

Run these commands from the repository root in PowerShell:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item "AI TICKET TRIAGE/.env.example" "AI TICKET TRIAGE/.env"
Set-Location "AI TICKET TRIAGE"
```

Edit `.env` and replace `your_groq_api_key_here` with your own Groq API key. `.env.example` is only a template and is not loaded by the app. Then run:

```powershell
streamlit run app.py
```

Alternatively, start with a clean environment and provide `GROQ_API_KEY` as an environment variable.

## Streamlit Community Cloud deployment

1. Push this repository to GitHub; confirm `.env` is not committed.
2. In Streamlit Community Cloud, create an app from this repository and select `AI TICKET TRIAGE/app.py` as the entry point.
3. Open the app's **Settings → Secrets** and add:

   ```toml
   GROQ_API_KEY = "your_actual_groq_api_key"
   ```

4. Save the secret and redeploy/reboot the app. Do not put the key in the repository or in `.env.example`.

**Live application:** [AI Ticket Triage — Streamlit Community Cloud](https://ai-ticket-triage-siva.streamlit.app/)

If the deployed app reports that `GROQ_API_KEY` is missing or is still a placeholder, configure the key in Streamlit Community Cloud → App → Settings → Secrets, save, and reboot/redeploy. Do not commit the real key. If a real key was ever committed to this repository, revoke it in the Groq console and create a replacement before redeploying.

## Automated checks

GitHub Actions runs the Python test suite on pushes and pull requests. [View workflow and test results](https://github.com/sivaraman-tech/github-template-kit__44130453/actions/workflows/tests.yml).

## Folder structure

```text
AI TICKET TRIAGE/
├── app.py
├── triage_validation.py
├── groq_rate_limiting.py
├── data/
├── prompts/
├── portfolio/
│   ├── prompt-engineering.md
│   ├── ai-assisted-coding.md
│   ├── productivity-samples.md
│   └── reflection.md
├── test-log.md
└── test_*.py
```

## Academic integrity and evaluation note

Prompt ratings in the portfolio are rubric-based self-assessments, not external benchmark results. Test outcomes are labelled according to the checks actually performed. Mocked tests are not described as live model tests, and an API integration is not claimed to be working until it has been verified.

## Run automated tests locally

From this project folder:

```powershell
python -m unittest discover -v -s . -p "test_*.py"
```
