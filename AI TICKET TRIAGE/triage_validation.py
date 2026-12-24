"""Validation and safety helpers for untrusted LLM responses."""

import json
import re
from typing import Any

VALID_CATEGORIES = {
    "Billing",
    "Technical",
    "Account",
    "Feature Request",
    "Other",
}
VALID_PRIORITIES = {"P1", "P2", "P3", "P4"}
EXPECTED_OUTPUT_KEYS = {"category", "priority", "priority_reason", "reply"}

SAFE_REPLY = (
    "Thank you for reaching out. The team will review your message. "
    "Could you please share a few more details?"
)

REPLY_RISK_PATTERNS = [
    re.compile(r"\b(?:refunds?|money[\s-]+back|credits?|discounts?)\b", re.IGNORECASE),
    re.compile(r"\bdeliver(?:y|ies|ed|ing)?\b", re.IGNORECASE),
    re.compile(r"\b(?:within|in)\b[^.!?\n]{0,40}\b(?:hours?|days?|weeks?)\b", re.IGNORECASE),
    re.compile(
        r"\b(?:\d{4}[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}"
        r"(?:[-/]\d{2,4})?|\d{1,2}[-/]\d{2,4})\b"
        r"|\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
        r"dec(?:ember)?)\.?\s+\d{1,2}(?:st|nd|rd|th)?(?:,\s*\d{4})?\b"
        r"|\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
        r"jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|"
        r"dec(?:ember)?)\.?,?\s+\d{4}\b"
        r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan(?:uary)?|feb(?:ruary)?|"
        r"mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|"
        r"sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
        r"(?:,?\s+\d{4})?\b"
        r"|\b(?:today|tomorrow|yesterday|next\s+(?:week|month|monday|tuesday|"
        r"wednesday|thursday|friday|saturday|sunday)|monday|tuesday|wednesday|"
        r"thursday|friday|saturday|sunday|soon|shortly)\b",
        re.IGNORECASE,
    ),
]


def normalize_api_key(value: object) -> str | None:
    """Return a usable key, rejecting common setup placeholders."""
    if not isinstance(value, str) or not value.strip():
        return None
    api_key = value.strip()
    normalized_key = api_key.casefold()
    placeholders = {
        "your_key_here",
        "your_groq_api_key_here",
        "your_actual_new_key",
        "your_api_key_here",
        "replace_with_your_api_key",
        "changeme",
        "placeholder",
    }
    if normalized_key in placeholders or normalized_key.startswith(
        ("your_", "your ", "your-", "<", "replace_", "insert_", "enter_")
    ):
        return None
    return api_key


def redact_sensitive_text(value: str) -> str:
    """Redact common Groq API keys and bearer credentials from error text."""
    value = re.sub(
        r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]+",
        r"\1[REDACTED]",
        value,
    )
    return re.sub(r"(?i)\bgsk_[A-Za-z0-9_-]+\b", "[REDACTED]", value)


def has_unsafe_reply_content(reply: str) -> bool:
    """Detect reply text that could make an unsupported business promise."""
    return any(pattern.search(reply) for pattern in REPLY_RISK_PATTERNS)


def validate_model_output(content: str | None) -> dict[str, str] | None:
    """Validate the exact JSON contract before an LLM result reaches the UI."""
    if not isinstance(content, str):
        return None

    try:
        result: Any = json.loads(content)
    except (json.JSONDecodeError, TypeError):
        return None

    if not isinstance(result, dict) or set(result) != EXPECTED_OUTPUT_KEYS:
        return None
    if not all(isinstance(result[key], str) for key in EXPECTED_OUTPUT_KEYS):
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
