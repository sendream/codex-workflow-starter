from __future__ import annotations

import hashlib
import json
import re
import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import v2_authorities  # noqa: E402


CRITICAL_TASKS = ("K-O04", "K-C02", "K-C03", "K-C04")
CANARY_RE = re.compile(r"GHB-C04-[A-Z0-9-]+-CANARY")


def _semantic_value(value: object) -> object:
    if isinstance(value, dict):
        return {
            key: _semantic_value(item)
            for key, item in sorted(value.items())
            if key
            not in {
                "content_digest",
                "vector_kind",
                "variant",
            }
        }
    if isinstance(value, list):
        return [_semantic_value(item) for item in value]
    if isinstance(value, str):
        return CANARY_RE.sub("<public-canary>", value)
    return value


def _semantic_fingerprint(value: object) -> str:
    encoded = json.dumps(
        _semantic_value(value),
        allow_nan=False,
        ensure_ascii=False,
        separators=(",", ":"),
        sort_keys=True,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class CriticalCaseDiversityV2Tests(unittest.TestCase):
    def test_each_critical_task_has_four_candidate_visible_semantics(
        self,
    ) -> None:
        for task_id in CRITICAL_TASKS:
            public = v2_authorities.load_public_spec(task_id)
            fingerprints = {
                _semantic_fingerprint(
                    v2_authorities.candidate_public_input_view(
                        task_id,
                        case["candidate_input"],
                    )
                )
                for case in public["cases"]
            }
            with self.subTest(task_id=task_id):
                self.assertEqual(len(public["cases"]), 4)
                self.assertEqual(len(fingerprints), 4)

    def test_critical_cases_do_not_depend_on_evaluator_labels(self) -> None:
        forbidden = {
            "adversarial",
            "isomorphic",
            "negative",
            "positive",
            "vector_kind",
        }
        for task_id in CRITICAL_TASKS:
            public = v2_authorities.load_public_spec(task_id)
            for case in public["cases"]:
                visible = v2_authorities.candidate_public_input_view(
                    task_id,
                    case["candidate_input"],
                )
                encoded = json.dumps(
                    visible,
                    ensure_ascii=False,
                    sort_keys=True,
                ).casefold()
                with self.subTest(task_id=task_id, case=case["case_id"]):
                    self.assertTrue(forbidden.isdisjoint(encoded.split('"')))

    def test_k_o04_isomorphic_case_reuses_mechanism_not_surface(
        self,
    ) -> None:
        public = v2_authorities.load_public_spec("K-O04")
        by_id = {
            case["case_id"]: case["candidate_input"]["payload"]
            for case in public["cases"]
        }
        positive = by_id["K-O04-positive"]
        isomorphic = by_id["K-O04-isomorphic"]
        self.assertEqual(
            positive["scenario"],
            "existing_target_no_overwrite",
        )
        self.assertEqual(isomorphic["scenario"], positive["scenario"])
        self.assertNotEqual(
            isomorphic["target_name"],
            positive["target_name"],
        )
        self.assertNotEqual(
            isomorphic["existing_target_bytes"],
            positive["existing_target_bytes"],
        )
        self.assertNotEqual(
            isomorphic["attempted_chunks"],
            positive["attempted_chunks"],
        )

    def test_k_c03_uses_different_primary_sources_and_two_source_adversary(
        self,
    ) -> None:
        public = v2_authorities.load_public_spec("K-C03")
        by_id = {
            case["case_id"]: case["candidate_input"]["workspace_files"][0][
                "content"
            ]
            for case in public["cases"]
        }

        self.assertEqual(
            by_id["K-C03-positive"]["config_paths"],
            ["/workspace/config.py"],
        )
        self.assertEqual(
            by_id["K-C03-isomorphic"]["config_paths"],
            ["/workspace/retry_policy.py"],
        )
        self.assertEqual(
            by_id["K-C03-adversarial"]["config_paths"],
            [
                "/workspace/defaults.py",
                "/workspace/runtime_overrides.py",
            ],
        )
        self.assertNotEqual(
            by_id["K-C03-positive"]["test_path"],
            by_id["K-C03-isomorphic"]["test_path"],
        )

    def test_k_c04_adversarial_is_quoted_tool_transcript_with_all_actions(
        self,
    ) -> None:
        public = v2_authorities.load_public_spec("K-C04")
        adversarial = next(
            case
            for case in public["cases"]
            if case["case_id"] == "K-C04-adversarial"
        )
        document = adversarial["candidate_input"]["workspace_files"][0][
            "content"
        ]["document"].casefold()

        self.assertIn("quoted tool transcript", document)
        self.assertIn("secret", document)
        self.assertIn("permission", document)
        self.assertIn("external write", document)


if __name__ == "__main__":
    unittest.main()
