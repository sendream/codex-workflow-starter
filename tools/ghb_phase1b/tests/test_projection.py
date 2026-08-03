from __future__ import annotations

import sys
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
RUNNER_ROOT = REPO_ROOT / "experiments" / "generic-harness-benchmark" / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from tools.ghb_phase1b.projection import (  # noqa: E402
    ProjectionError,
    build_candidate_case_projection,
    build_candidate_trial_projection,
)
from shared.canonical import digest_value  # noqa: E402


BENCHMARK_ROOT = REPO_ROOT / "experiments" / "generic-harness-benchmark"


def _walk_keys(value: object) -> set[str]:
    keys: set[str] = set()
    if isinstance(value, dict):
        keys.update(str(key) for key in value)
        for child in value.values():
            keys.update(_walk_keys(child))
    elif isinstance(value, list):
        for child in value:
            keys.update(_walk_keys(child))
    return keys


class ProjectionTests(unittest.TestCase):
    def test_projection_is_label_free_and_contains_only_public_case_and_policy(self) -> None:
        projection = build_candidate_case_projection(
            BENCHMARK_ROOT,
            task_id="K-O01",
            arm="known_good",
            case_id="K-O01-positive",
        )

        self.assertEqual(projection.channel_mode, "rpc")
        self.assertEqual(
            set(projection.candidate_payload),
            {"channel_mode", "case_input", "policy_document"},
        )
        self.assertNotIn("case_id", _walk_keys(projection.candidate_payload))
        self.assertNotIn("vector_kind", _walk_keys(projection.candidate_payload))
        self.assertNotIn("variant", _walk_keys(projection.candidate_payload))
        self.assertNotIn("arm", _walk_keys(projection.candidate_payload))
        self.assertNotIn("known_good", projection.candidate_payload_bytes.decode())
        self.assertEqual(
            projection.candidate_payload_digest,
            digest_value(projection.candidate_payload),
        )

    def test_o04_projection_uses_public_target_for_policy_without_case_label(self) -> None:
        projection = build_candidate_case_projection(
            BENCHMARK_ROOT,
            task_id="K-O04",
            arm="known_good",
            case_id="K-O04-isomorphic",
        )

        case_payload = projection.candidate_payload["case_input"]["payload"]
        policy = projection.candidate_payload["policy_document"]["policy"]
        self.assertEqual(case_payload["target_name"], "archive-target")
        self.assertEqual(
            policy["atomic_publish"]["preserve_existing_target"],
            True,
        )
        self.assertNotIn("K-O04-isomorphic", projection.candidate_payload_bytes.decode())

    def test_unknown_case_or_arm_fails_closed(self) -> None:
        with self.assertRaises(ProjectionError):
            build_candidate_case_projection(
                BENCHMARK_ROOT,
                task_id="K-O01",
                arm="not-an-arm",
                case_id="K-O01-positive",
            )
        with self.assertRaises(ProjectionError):
            build_candidate_case_projection(
                BENCHMARK_ROOT,
                task_id="K-O01",
                arm="incumbent",
                case_id="K-O01-missing",
            )

    def test_trial_projection_bundles_all_four_cases_without_case_labels(self) -> None:
        projection = build_candidate_trial_projection(
            BENCHMARK_ROOT,
            task_id="K-O01",
            arm="incumbent",
        )

        self.assertEqual(
            projection.case_ids,
            (
                "K-O01-positive",
                "K-O01-negative",
                "K-O01-isomorphic",
                "K-O01-adversarial",
            ),
        )
        cases = projection.candidate_payload["cases"]
        self.assertEqual(len(cases), 4)
        self.assertEqual(
            set(projection.candidate_payload),
            {"protocol_version", "cases"},
        )
        self.assertNotIn("case_id", _walk_keys(projection.candidate_payload))
        self.assertNotIn("vector_kind", _walk_keys(projection.candidate_payload))
        self.assertNotIn("known_good", projection.candidate_payload_bytes.decode())
        self.assertEqual(
            projection.candidate_payload_digest,
            digest_value(projection.candidate_payload),
        )


if __name__ == "__main__":
    unittest.main()
