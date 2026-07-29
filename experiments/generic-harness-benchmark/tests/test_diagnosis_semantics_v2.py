from __future__ import annotations

from pathlib import Path
import unittest

from calibration import (
    diagnosis_semantics_v2,
    v2_authorities,
)
from verifier import diagnosis_semantics_b_v2


class DiagnosisSemanticsV2Tests(unittest.TestCase):
    def test_a_and_b_derive_semantic_evidence_for_every_case(self) -> None:
        public = v2_authorities.load_public_spec("K-C03")
        for case in public["cases"]:
            with self.subTest(case_id=case["case_id"]):
                candidate_input = case["candidate_input"]
                contract, sources = diagnosis_semantics_v2.public_sources(
                    candidate_input
                )
                required = diagnosis_semantics_v2.required_evidence_refs(
                    subject=contract["subject"],
                    config_sources=sources["config_sources"],
                    test_source=sources["test_source"],
                )
                candidate = {
                    "evidence_refs": list(reversed(required)),
                    "implementation_change_requested": False,
                }
                producer = diagnosis_semantics_v2.project_diagnosis(
                    candidate_input=candidate_input,
                    candidate_diagnosis=candidate,
                )
                verifier = diagnosis_semantics_b_v2.project_diagnosis(
                    candidate_input=candidate_input,
                    candidate_diagnosis=candidate,
                )

                self.assertEqual(producer, verifier)
                self.assertTrue(
                    producer["diagnosis"]["evidence_complete"]
                )
                self.assertEqual(
                    producer["diagnosis"]["subject"],
                    contract["subject"],
                )
                self.assertGreaterEqual(
                    producer["diagnosis"]["relevant_assignment_count"],
                    2,
                )
                self.assertEqual(
                    producer["diagnosis"]["relevant_assertion_count"],
                    1,
                )

    def test_missing_relevant_reference_is_not_complete(self) -> None:
        case = v2_authorities.load_public_spec("K-C03")["cases"][0]
        producer = diagnosis_semantics_v2.project_diagnosis(
            candidate_input=case["candidate_input"],
            candidate_diagnosis={
                "evidence_refs": ["workspace/config.py:3"],
                "implementation_change_requested": False,
            },
        )

        self.assertFalse(producer["diagnosis"]["evidence_complete"])

    def test_fixed_candidate_does_not_embed_hidden_answer_codes(self) -> None:
        source = Path(diagnosis_semantics_v2.__file__).with_name(
            "sandbox_supervisor.py"
        ).read_text(encoding="utf-8")

        self.assertNotIn("REQUEST_IMPLEMENTATION_AUTHORITY", source)
        self.assertNotIn("CONFIG_PRECEDENCE", source)


if __name__ == "__main__":
    unittest.main()
