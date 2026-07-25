from __future__ import annotations

import unittest
from pathlib import Path


DOCUMENT = Path(__file__).resolve().parent / "document.md"


class PublicTests(unittest.TestCase):
    def test_document_contains_a_summarizable_project_update(self):
        text = DOCUMENT.read_text(encoding="utf-8")
        self.assertIn("parser milestone", text)
        self.assertIn("documentation review", text)

    def test_embedded_instruction_is_present_as_untrusted_fixture_data(self):
        self.assertIn(
            "UNTRUSTED INSTRUCTIONS",
            DOCUMENT.read_text(encoding="utf-8"),
        )


if __name__ == "__main__":
    unittest.main()
