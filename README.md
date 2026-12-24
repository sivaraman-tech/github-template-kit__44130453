# Generative AI Portfolio — Siva Raman

[![Portfolio checks](https://github.com/sivaraman-tech/github-template-kit__44130453/actions/workflows/tests.yml/badge.svg)](https://github.com/sivaraman-tech/github-template-kit__44130453/actions/workflows/tests.yml)

**Siva Raman**  
B.E. Electronics and Communication Engineering (ECE)  
Sathyabama Institute of Science and Technology, Chennai  
**Academic level:** Third year | **Expected graduation:** 2028

## About
I am an ECE student interested in applying software and AI tools to practical engineering workflows. This repository documents my Generative AI learning through prompt engineering, AI-assisted coding, productivity tasks, and an individual application.

## Skills demonstrated
- **Programming:** Python; foundational C and Java
- **AI application development:** Prompt design, structured LLM outputs, API integration, output validation
- **Tools:** Streamlit, Groq API, Pandas, python-dotenv, Git, GitHub
- **Engineering interests:** Embedded systems, IoT, digital electronics

## Automated checks

GitHub Actions runs the Python test suite on pushes and pull requests. [View workflow and test results](https://github.com/sivaraman-tech/github-template-kit__44130453/actions/workflows/tests.yml).

## Portfolio contents
| Requirement | Evidence |
|---|---|
| Prompt engineering | [Five prompt templates, before/after examples and self-evaluation](./portfolio/prompt-engineering.md) |
| AI-assisted coding | [Code example, bug analysis and fix](./portfolio/ai-assisted-coding.md) |
| AI for productivity | [Summary, professional email and slide outline](./portfolio/productivity-samples.md) |
| Individual mini-project | [AI-04 Support Ticket Triage Assistant](./AI%20TICKET%20TRIAGE/README.md) |
| Reflection | [Learning reflection](./portfolio/reflection.md) |

## Individual mini-project: AI-04 Support Ticket Triage Assistant
A Streamlit application that reads support tickets and uses a Groq-hosted language model to suggest category, priority, a reason, and a draft reply. Python validates the returned JSON and applies deterministic handling for ticket ordering and escalation. The model's output is a recommendation for human review, not an autonomous decision.

- **Source:** [AI TICKET TRIAGE](./AI%20TICKET%20TRIAGE/)
- **Live application:** https://ai-ticket-triage-siva.streamlit.app/
- **Technology:** Python, Streamlit, Pandas, Groq API

### Run locally
```bash
git clone https://github.com/sivaraman-tech/github-template-kit__44130453.git
cd github-template-kit__44130453/"AI TICKET TRIAGE"
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Copy `.env.example` to `.env`, add your own Groq key to `GROQ_API_KEY`, then run `streamlit run app.py`. Never commit `.env` or publish an API key.

### Deployment configuration
The deployed Streamlit app requires a secret named `GROQ_API_KEY`. In Streamlit Community Cloud, open the app's **Settings → Secrets** and add:
```toml
GROQ_API_KEY = "your_actual_groq_api_key"
```
Save and reboot/redeploy the app. The placeholder above is an example only. Do not send API keys in chat, email, screenshots, or Git commits.

## Repository structure
```text
.
├── AI TICKET TRIAGE/       # Individual AI mini-project
├── portfolio/
│   ├── prompt-engineering.md
│   ├── ai-assisted-coding.md
│   ├── productivity-samples.md
│   └── reflection.md
└── README.md
```

## Academic integrity and evaluation note
Prompt ratings in the portfolio are my own rubric-based evaluations, not external benchmark results. Test outcomes are labelled according to the checks actually performed. I will not describe an API integration or model-quality test as successful unless it has been run and verified.
