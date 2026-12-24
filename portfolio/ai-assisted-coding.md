# AI-Assisted Coding Evidence

## Task
Harden the AI-04 Support Ticket Triage Assistant so untrusted language-model output cannot enter the results table unless it matches the application's exact response contract.

## Defect addressed
An LLM response is external, untrusted input. Parsing JSON alone is insufficient: a response can be syntactically valid but still contain an unsupported category, an invalid priority, missing fields, unexpected fields, blank explanations, or an excessively long reply. Passing such a response into the UI can cause inconsistent results or misleading ticket classifications.

## Implementation
The validation and safety logic is isolated in `triage_validation.py` and used by `app.py`.

```python
def validate_model_output(content: str | None):
    if not isinstance(content, str):
        return None

    try:
        result = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return None

    expected = {"category", "priority", "priority_reason", "reply"}
    if not isinstance(result, dict) or set(result) != expected:
        return None
    if not all(isinstance(result[key], str) for key in expected):
        return None
    if result["category"] not in VALID_CATEGORIES:
        return None
    if result["priority"] not in VALID_PRIORITIES:
        return None
    if not result["priority_reason"].strip() or "\n" in result["priority_reason"]:
        return None
    if not result["reply"].strip() or len(result["reply"].split()) > 100:
        return None
    return result
```

The production implementation also rejects malformed JSON, detects potentially unsupported promises in generated replies, and redacts common API credentials from error messages.

## Regression tests added
`test_triage_validation.py` checks:
- Valid JSON is accepted.
- Malformed JSON and non-object JSON are rejected.
- Missing and unexpected keys are rejected.
- Unsupported category/priority labels and incorrect types are rejected.
- Blank reasons/replies and replies over 100 words are rejected.
- Placeholder API keys are rejected.
- Bearer credentials and Groq-style keys are redacted from error text.
- Risky refund/delivery/timeframe wording is flagged.

## Verification
The tests are included in the repository's automated test workflow. The workflow result is the source of truth for whether the tests pass on GitHub Actions; do not treat a pending or failed run as a pass.

## AI assistance and review
AI assistance can suggest validation logic and edge cases, but the application schema, error handling, and regression tests must be reviewed against the actual code. This evidence describes the validation boundary implemented in this repository, rather than claiming that AI-generated code was accepted without review.
