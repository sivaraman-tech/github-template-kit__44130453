# AI-Assisted Coding Evidence

## Task
Build a Python validation step for an AI-generated support-ticket classification. The application expects a predictable JSON object before it displays a model result.

## Example implementation

The following is a focused, standalone example of the validation pattern used in the project:

```python
import json

EXPECTED_KEYS = {"category", "priority", "priority_reason", "reply"}
VALID_CATEGORIES = {"Billing", "Technical", "Account", "Feature Request", "Other"}
VALID_PRIORITIES = {"P1", "P2", "P3", "P4"}

def validate_model_output(content: str | None):
    if not isinstance(content, str):
        return None

    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        return None

    if not isinstance(result, dict) or set(result) != EXPECTED_KEYS:
        return None
    if not all(isinstance(result[key], str) for key in EXPECTED_KEYS):
        return None
    if result["category"] not in VALID_CATEGORIES:
        return None
    if result["priority"] not in VALID_PRIORITIES:
        return None
    if not result["priority_reason"].strip() or not result["reply"].strip():
        return None

    return result
```

## Bug identified and fixed

**Bug scenario:** An early, permissive approach could attempt to use the model response as if it were always valid JSON with all expected fields. A malformed response, missing key, or unexpected category could then cause a runtime error or display an invalid classification.

**Fix:** Parse JSON inside a guarded block, check the exact key set, validate value types and allowed labels, and return `None` for invalid output. The calling application can mark the ticket as failed and allow a retry instead of silently inventing a classification.

## Regression tests

```python
def test_valid_response():
    payload = json.dumps({
        "category": "Technical",
        "priority": "P2",
        "priority_reason": "The login service is unavailable.",
        "reply": "Thank you for reporting this. We will review the issue."
    })
    assert validate_model_output(payload) is not None

def test_invalid_json():
    assert validate_model_output("{not json}") is None

def test_missing_key():
    payload = json.dumps({
        "category": "Technical",
        "priority": "P2",
        "reply": "We will review this."
    })
    assert validate_model_output(payload) is None

def test_unknown_category():
    payload = json.dumps({
        "category": "Unclassified",
        "priority": "P2",
        "priority_reason": "Issue reported.",
        "reply": "We will review this."
    })
    assert validate_model_output(payload) is None
```

## AI assistance and verification
AI can be used to propose validation logic, edge cases, and test cases. I remain responsible for reviewing the code, checking that the schema matches the application's actual prompt, running the tests, and confirming the behavior. The repository includes the complete application and its test files; this page is a minimal teaching example, not a claim that the snippet alone represents the entire application.
