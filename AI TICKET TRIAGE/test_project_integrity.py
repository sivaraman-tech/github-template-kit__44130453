import csv
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parent


class ProjectIntegrityTests(unittest.TestCase):
    def test_sample_dataset_has_required_schema_and_rows(self):
        dataset = ROOT / "data" / "support_tickets.csv"
        self.assertTrue(dataset.is_file(), "Sample CSV must be present in data/")
        with dataset.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            required = {
                "ticket_id",
                "customer_tier",
                "channel",
                "subject",
                "description",
                "created_at",
            }
            self.assertTrue(required.issubset(set(reader.fieldnames or [])))
            rows = list(reader)
        self.assertEqual(len(rows), 166)
        self.assertTrue(all(row["ticket_id"] for row in rows))

    def test_active_prompt_requires_machine_readable_safe_output(self):
        prompt_path = ROOT / "prompts" / "triage_prompt_v2.txt"
        prompt = prompt_path.read_text(encoding="utf-8")
        for required_text in (
            "untrusted data",
            '"category"',
            '"priority"',
            '"priority_reason"',
            '"reply"',
            "Billing, Technical, Account, Feature Request, Other",
            "P1",
            "P2",
            "P3",
            "P4",
            "Never promise",
            "one meaningful word",
        ):
            self.assertIn(required_text, prompt)

    def test_example_environment_file_contains_only_placeholder(self):
        env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
        self.assertIn("GROQ_API_KEY=your_groq_api_key_here", env_example)
        self.assertNotIn("gsk_", env_example)

    def test_project_readme_documents_cloud_secret_configuration(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("Streamlit Community Cloud", readme)
        self.assertIn("GROQ_API_KEY", readme)
        self.assertIn("Settings", readme)
        self.assertIn("Secrets", readme)


if __name__ == "__main__":
    unittest.main()
