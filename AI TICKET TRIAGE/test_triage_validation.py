import json
import unittest

from triage_validation import (
    has_unsafe_reply_content,
    normalize_api_key,
    redact_sensitive_text,
    validate_model_output,
)


class ModelOutputValidationTests(unittest.TestCase):
    def valid_payload(self, **overrides):
        result = {
            "category": "Technical",
            "priority": "P2",
            "priority_reason": "The primary feature is unavailable.",
            "reply": "Thank you for reporting this. The team will review it.",
        }
        result.update(overrides)
        return json.dumps(result)

    def test_accepts_valid_structured_response(self):
        result = validate_model_output(self.valid_payload())
        self.assertEqual(result["category"], "Technical")
        self.assertEqual(result["priority"], "P2")

    def test_rejects_malformed_json(self):
        self.assertIsNone(validate_model_output("{not-json"))

    def test_rejects_non_object_json(self):
        self.assertIsNone(validate_model_output('["Billing", "P1"]'))

    def test_rejects_missing_or_extra_keys(self):
        self.assertIsNone(validate_model_output('{"category":"Billing"}'))
        self.assertIsNone(
            validate_model_output(
                self.valid_payload(unexpected="not allowed")
            )
        )

    def test_rejects_unsupported_labels_and_wrong_types(self):
        self.assertIsNone(
            validate_model_output(self.valid_payload(category="Unknown"))
        )
        self.assertIsNone(
            validate_model_output(self.valid_payload(priority="Urgent"))
        )
        self.assertIsNone(
            validate_model_output(self.valid_payload(priority=1))
        )

    def test_rejects_blank_reason_reply_and_overlong_reply(self):
        self.assertIsNone(
            validate_model_output(self.valid_payload(priority_reason="  "))
        )
        self.assertIsNone(
            validate_model_output(self.valid_payload(reply=" "))
        )
        self.assertIsNone(
            validate_model_output(
                self.valid_payload(reply="word " * 101)
            )
        )

    def test_rejects_non_string_input(self):
        self.assertIsNone(validate_model_output(None))

    def test_rejects_placeholder_api_keys(self):
        for value in ("", "your_groq_api_key_here", "replace_with_key", None):
            self.assertIsNone(normalize_api_key(value))

    def test_trims_realistic_key_input_without_logging_it(self):
        self.assertEqual(normalize_api_key("  example-key-value  "), "example-key-value")

    def test_redacts_api_credentials_from_errors(self):
        text = redact_sensitive_text(
            "Authorization: Bearer abc.def and gsk_1234567890"
        )
        self.assertNotIn("abc.def", text)
        self.assertNotIn("gsk_1234567890", text)
        self.assertIn("[REDACTED]", text)

    def test_flags_unsupported_business_promises(self):
        self.assertTrue(has_unsafe_reply_content("We will issue a refund."))
        self.assertTrue(has_unsafe_reply_content("We will deliver it tomorrow."))
        self.assertFalse(has_unsafe_reply_content("The team will review your report."))


if __name__ == "__main__":
    unittest.main()
