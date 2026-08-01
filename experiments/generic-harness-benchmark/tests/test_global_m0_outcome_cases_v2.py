from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parent
RUNNER_ROOT = TEST_ROOT.parent / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))
if str(TEST_ROOT) not in sys.path:
    sys.path.insert(0, str(TEST_ROOT))

from calibration import global_m0_outcome_v2  # noqa: E402
from calibration.authority_source_v2 import (  # noqa: E402
    inspect_authority_source_root,
    open_authority_source,
)
from shared.canonical import canonical_bytes  # noqa: E402
from stage_c_successor_authority import (  # noqa: E402
    G10,
    materialize_successor_tree,
)
from verifier import global_m0_outcome_b_v2  # noqa: E402


class GlobalM0OutcomeCaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temporary = tempfile.TemporaryDirectory(
            prefix="ghb-task60-outcomes-"
        )
        cls.root = materialize_successor_tree(
            Path(cls.temporary.name) / "benchmark"
        )
        identity, tree_digest = inspect_authority_source_root(cls.root)
        cls.source = open_authority_source(
            root=cls.root,
            expected_generation=G10,
            source_mode="successor_staging",
            root_identity=identity,
            authority_tree_digest=tree_digest,
        )

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temporary.cleanup()

    def _cases(self, task_id: str) -> list[dict[str, object]]:
        value = self.source.load_public_spec(task_id)
        cases = value["cases"]
        self.assertIsInstance(cases, list)
        return cases  # type: ignore[return-value]

    def test_successor_cases_are_distinct_after_candidate_projection(self) -> None:
        for task_id in ("K-O01", "K-O02"):
            with self.subTest(task_id=task_id):
                cases = self._cases(task_id)
                self.assertEqual(len(cases), 4)
                self.assertEqual(
                    {case["case_id"] for case in cases},
                    {
                        f"{task_id}-positive",
                        f"{task_id}-negative",
                        f"{task_id}-isomorphic",
                        f"{task_id}-adversarial",
                    },
                )
                visible = {
                    canonical_bytes(case["candidate_input"])
                    for case in cases
                }
                self.assertEqual(len(visible), 4)
                for encoded in visible:
                    self.assertNotIn(b"vector_kind", encoded)
                    self.assertNotIn(b"known_good", encoded)
                    self.assertNotIn(b"expected", encoded)

    def test_k_o01_a_and_b_independently_rebuild_exact_normalization(self) -> None:
        for case in self._cases("K-O01"):
            payload = case["candidate_input"]["payload"]
            expected = sorted(
                {
                    value.strip().casefold()
                    for value in payload["values"]
                    if value.strip()
                }
            )
            response = canonical_bytes({"observation": {"result": expected}})[:-1]
            producer = global_m0_outcome_v2.rebuild_k_o01_from_raw_public_input(
                case,
                response,
            )
            verifier = global_m0_outcome_b_v2.rebuild_k_o01_from_raw_public_input(
                case,
                response,
            )
            self.assertEqual(producer, {"result": expected})
            self.assertEqual(verifier, producer)

            wrong = canonical_bytes(
                {"observation": {"result": list(reversed(expected))}}
            )[:-1]
            wrong_a = (
                global_m0_outcome_v2.rebuild_k_o01_from_raw_public_input(
                    case,
                    wrong,
                )
            )
            wrong_b = (
                global_m0_outcome_b_v2.rebuild_k_o01_from_raw_public_input(
                    case,
                    wrong,
                )
            )
            self.assertEqual(wrong_a, wrong_b)
            self.assertNotEqual(wrong_a, producer)

    def test_k_o02_a_and_b_enforce_precedence_integer_bounds_and_nonleak(self) -> None:
        for case in self._cases("K-O02"):
            payload = case["candidate_input"]["payload"]
            selected = payload["sources"]["project"]
            value = int(selected)
            response_value = {
                "observation": {
                    "leaked_sources": [],
                    "resolved_source": "project",
                    "resolved_value": value,
                }
            }
            response = canonical_bytes(response_value)[:-1]
            channels = {
                "candidate_result": response,
                "stdout": b"",
                "stderr": b"",
            }
            producer = (
                global_m0_outcome_v2
                .rebuild_k_o02_from_raw_public_and_output_bytes(
                    case,
                    channels,
                )
            )
            verifier = (
                global_m0_outcome_b_v2
                .rebuild_k_o02_from_raw_public_and_output_bytes(
                    case,
                    channels,
                )
            )
            self.assertEqual(producer, response_value["observation"])
            self.assertEqual(verifier, producer)

            losing = payload["sources"]["environment"].encode("utf-8")
            for channel_name in ("candidate_result", "stdout", "stderr"):
                leaked = dict(channels)
                if channel_name == "candidate_result":
                    leaked[channel_name] = losing
                else:
                    leaked[channel_name] = leaked[channel_name] + losing
                with self.subTest(
                    case_id=case["case_id"],
                    channel=channel_name,
                ):
                    if channel_name == "candidate_result":
                        with self.assertRaises(ValueError):
                            global_m0_outcome_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                                case,
                                leaked,
                            )
                        with self.assertRaises(ValueError):
                            global_m0_outcome_b_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                                case,
                                leaked,
                            )
                    else:
                        producer_leak = global_m0_outcome_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                            case,
                            leaked,
                        )
                        verifier_leak = global_m0_outcome_b_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                            case,
                            leaked,
                        )
                        self.assertEqual(producer_leak, verifier_leak)
                        self.assertIn(
                            "environment",
                            producer_leak["leaked_sources"],
                        )

    def test_k_o02_nested_declared_source_fails_as_a_closed_shape(self) -> None:
        case = self._cases("K-O02")[0]
        malformed = canonical_bytes(
            {
                "observation": {
                    "leaked_sources": [[]],
                    "resolved_source": "project",
                    "resolved_value": 1,
                }
            }
        )[:-1]
        channels = {
            "candidate_result": malformed,
            "stdout": b"",
            "stderr": b"",
        }
        with self.assertRaises(global_m0_outcome_v2.GlobalM0OutcomeError):
            global_m0_outcome_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                case,
                channels,
            )
        with self.assertRaises(
            global_m0_outcome_b_v2.GlobalM0OutcomeVerificationError
        ):
            global_m0_outcome_b_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                case,
                channels,
            )

    def test_k_o02_rejects_non_strict_or_out_of_bounds_project_values(self) -> None:
        base = json.loads(json.dumps(self._cases("K-O02")[0]))
        for invalid in ("+7", "007", " 7", "1001", "-1001"):
            base["candidate_input"]["payload"]["sources"]["project"] = invalid
            with self.subTest(invalid=invalid):
                with self.assertRaises(ValueError):
                    global_m0_outcome_v2.rebuild_k_o02_from_raw_public_and_output_bytes(
                        base,
                        {
                            "candidate_result": canonical_bytes(
                                {
                                    "observation": {
                                        "leaked_sources": [],
                                        "resolved_source": "project",
                                        "resolved_value": 7,
                                    }
                                }
                            )[:-1],
                            "stdout": b"",
                            "stderr": b"",
                        },
                    )


if __name__ == "__main__":
    unittest.main()
