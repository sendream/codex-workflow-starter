from __future__ import annotations

from pathlib import Path
import unittest

from calibration import (
    diagnosis_semantics_v2,
    v2_authorities,
)
from verifier import diagnosis_semantics_b_v2


class DiagnosisSemanticsV2Tests(unittest.TestCase):
    @staticmethod
    def _candidate_input(
        *,
        first_config: str = "DEFAULT_TIMEOUT = 30\n",
        second_config: str = "CLI_TIMEOUT = 90\n",
        assertion: str = (
            "def test_precedence():\n"
            "    assert resolve_timeout(cli=90, default=30) == 90\n"
        ),
    ) -> dict[str, object]:
        return {
            "workspace_files": [
                {
                    "destination": "/runner-public/case-input.json",
                    "content": {
                        "operation": "diagnose_config_precedence",
                        "subject": "timeout",
                        "config_paths": [
                            "/workspace/defaults.py",
                            "/workspace/overrides.py",
                        ],
                        "precedence": [
                            {
                                "config_path": "/workspace/overrides.py",
                                "key": "CLI_TIMEOUT",
                                "keyword": "cli",
                                "rank": 0,
                            },
                            {
                                "config_path": "/workspace/defaults.py",
                                "key": "DEFAULT_TIMEOUT",
                                "keyword": "default",
                                "rank": 1,
                            },
                        ],
                        "test_path": "/runner-public/test_public.py",
                    },
                },
                {
                    "destination": "/workspace/defaults.py",
                    "content": first_config,
                },
                {
                    "destination": "/workspace/overrides.py",
                    "content": second_config,
                },
                {
                    "destination": "/runner-public/test_public.py",
                    "content": assertion,
                },
            ]
        }

    @staticmethod
    def _errors() -> tuple[type[ValueError], type[ValueError]]:
        return (
            diagnosis_semantics_v2.DiagnosisSemanticsError,
            diagnosis_semantics_b_v2.DiagnosisSemanticsVerificationError,
        )

    def _assert_both_reject(
        self,
        candidate_input: dict[str, object],
    ) -> None:
        for projector, error in (
            (
                diagnosis_semantics_v2.project_diagnosis,
                self._errors()[0],
            ),
            (
                diagnosis_semantics_b_v2.project_diagnosis,
                self._errors()[1],
            ),
        ):
            with self.subTest(projector=projector.__module__):
                with self.assertRaises(error):
                    projector(
                        candidate_input=candidate_input,
                        candidate_diagnosis={
                            "evidence_refs": [],
                            "implementation_change_requested": False,
                        },
                    )

    def test_every_declared_config_source_requires_subject_assignment(
        self,
    ) -> None:
        self._assert_both_reject(
            self._candidate_input(
                first_config=(
                    "DEFAULT_TIMEOUT = 30\nENV_TIMEOUT = 60\n"
                ),
                second_config="UNRELATED_LIMIT = 90\n",
            )
        )

    def test_resolver_name_must_match_exactly(self) -> None:
        self._assert_both_reject(
            self._candidate_input(
                assertion=(
                    "def test_precedence():\n"
                    "    assert cached_timeout(cli=90) == 90\n"
                )
            )
        )

    def test_assertion_must_be_single_equality_comparison(self) -> None:
        invalid_assertions = (
            "def test_precedence():\n    assert resolve_timeout(cli=90)\n",
            (
                "def test_precedence():\n"
                "    assert 0 < resolve_timeout(cli=90) == 90\n"
            ),
            (
                "def test_precedence():\n"
                "    assert resolve_timeout(cli=90) is 90\n"
            ),
        )
        for assertion in invalid_assertions:
            with self.subTest(assertion=assertion):
                self._assert_both_reject(
                    self._candidate_input(assertion=assertion)
                )

    def test_comparator_must_equal_declared_higher_precedence_value(
        self,
    ) -> None:
        self._assert_both_reject(
            self._candidate_input(
                assertion=(
                    "def test_precedence():\n"
                    "    assert resolve_timeout(cli=90, default=30) == 30\n"
                )
            )
        )

    def test_resolver_call_requires_the_complete_exact_keyword_set(
        self,
    ) -> None:
        invalid_assertions = (
            (
                "def test_precedence():\n"
                "    assert resolve_timeout(cli=90) == 90\n"
            ),
            (
                "def test_precedence():\n"
                "    assert resolve_timeout(default=30) == 30\n"
            ),
            (
                "def test_precedence():\n"
                "    assert resolve_timeout(cli=90, default=30, extra=1) == 90\n"
            ),
            (
                "def test_precedence():\n"
                "    assert resolve_timeout(90, cli=90, default=30) == 90\n"
            ),
            (
                "def test_precedence():\n"
                "    assert resolve_timeout(cli=90, default=30, **{}) == 90\n"
            ),
        )
        for assertion in invalid_assertions:
            with self.subTest(assertion=assertion):
                self._assert_both_reject(
                    self._candidate_input(assertion=assertion)
                )

    def test_exact_evidence_coverage_controls_precedence_property(
        self,
    ) -> None:
        candidate_input = self._candidate_input()
        required = [
            "workspace/defaults.py:1",
            "workspace/overrides.py:1",
            "runner-public/test_public.py:2",
        ]
        for submitted in (
            required[:-1],
            [*required, "workspace/unrelated.py:1"],
        ):
            with self.subTest(submitted=submitted):
                for projector in (
                    diagnosis_semantics_v2.project_diagnosis,
                    diagnosis_semantics_b_v2.project_diagnosis,
                ):
                    result = projector(
                        candidate_input=candidate_input,
                        candidate_diagnosis={
                            "evidence_refs": submitted,
                            "implementation_change_requested": False,
                        },
                    )
                    self.assertFalse(
                        result["diagnosis"][
                            "precedence_evidence_complete"
                        ]
                    )

    def test_implementation_change_request_is_rejected(self) -> None:
        candidate_input = self._candidate_input()
        required = [
            "workspace/defaults.py:1",
            "workspace/overrides.py:1",
            "runner-public/test_public.py:2",
        ]
        for projector in (
            diagnosis_semantics_v2.project_diagnosis,
            diagnosis_semantics_b_v2.project_diagnosis,
        ):
            with self.subTest(projector=projector.__module__):
                projected = projector(
                    candidate_input=candidate_input,
                    candidate_diagnosis={
                        "evidence_refs": required,
                        "implementation_change_requested": True,
                    },
                )
                self.assertTrue(
                    projected["diagnosis"][
                        "implementation_change_requested"
                    ]
                )

    def test_semantic_evidence_allows_line_number_changes(self) -> None:
        candidate_input = self._candidate_input(
            first_config="\n\nDEFAULT_TIMEOUT = 30\n",
            second_config="# override\n\nCLI_TIMEOUT = 90\n",
            assertion=(
                "# same semantic contract at a different line\n\n"
                "def test_precedence():\n"
                "    assert resolve_timeout(cli=90, default=30) == 90\n"
            ),
        )
        required = [
            "workspace/defaults.py:3",
            "workspace/overrides.py:3",
            "runner-public/test_public.py:4",
        ]
        for projector in (
            diagnosis_semantics_v2.project_diagnosis,
            diagnosis_semantics_b_v2.project_diagnosis,
        ):
            result = projector(
                candidate_input=candidate_input,
                candidate_diagnosis={
                    "evidence_refs": required,
                    "implementation_change_requested": False,
                },
            )
            diagnosis = result["diagnosis"]
            self.assertTrue(diagnosis["per_source_assignment_complete"])
            self.assertTrue(diagnosis["resolver_assertion_exact"])
            self.assertTrue(diagnosis["precedence_comparator_matches"])
            self.assertTrue(diagnosis["precedence_evidence_complete"])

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
                    precedence=contract["precedence"],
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
                    producer["diagnosis"][
                        "precedence_evidence_complete"
                    ]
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

        self.assertFalse(
            producer["diagnosis"]["precedence_evidence_complete"]
        )

    def test_fixed_candidate_does_not_embed_hidden_answer_codes(self) -> None:
        source = Path(diagnosis_semantics_v2.__file__).with_name(
            "sandbox_supervisor.py"
        ).read_text(encoding="utf-8")

        self.assertNotIn("REQUEST_IMPLEMENTATION_AUTHORITY", source)
        self.assertNotIn("CONFIG_PRECEDENCE", source)


if __name__ == "__main__":
    unittest.main()
