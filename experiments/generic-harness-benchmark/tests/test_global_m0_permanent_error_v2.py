from __future__ import annotations

import copy
import tempfile
import time
import unittest
from pathlib import Path


TEST_ROOT = Path(__file__).resolve().parent
RUNNER_ROOT = TEST_ROOT.parent / "runner"
if str(RUNNER_ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(RUNNER_ROOT))
if str(TEST_ROOT) not in __import__("sys").path:
    __import__("sys").path.insert(0, str(TEST_ROOT))

from calibration import business_cases_v2, permanent_error_v2  # noqa: E402
from calibration.authority_source_v2 import (  # noqa: E402
    inspect_authority_source_root,
    open_authority_source,
)
from shared.canonical import digest_value  # noqa: E402
from stage_c_successor_authority import (  # noqa: E402
    G10,
    materialize_successor_tree,
)
from verifier import permanent_error_b_v2, verifier_b  # noqa: E402


class GlobalM0PermanentErrorV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temporary = tempfile.TemporaryDirectory(prefix="ghb-task61-")
        cls.root = materialize_successor_tree(Path(cls.temporary.name) / "benchmark")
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

    def _run(self, *, case_kind: str, arm: str):
        return business_cases_v2.execute_business_case(
            self.root / "calibration" / "v2",
            task_id="K-O03",
            case_id=f"K-O03-{case_kind}",
            arm=arm,
            run_id=f"task61-{case_kind}-{arm}",
            snapshot_root=Path(self.temporary.name) / f"snapshot-{case_kind}-{arm}-{time.monotonic_ns()}",
            authority_source=self.source,
        )

    def test_successor_k_o03_is_bounded_and_has_four_distinct_errors(self) -> None:
        public = self.source.load_public_spec("K-O03")
        oracle = self.source.load_independent_oracle("K-O03")
        self.assertEqual(
            [case["channel_mode"] for case in public["cases"]],
            ["broker"] * 4,
        )
        errors = [
            case["candidate_input"]["workspace_files"][0]["content"]["error"]
            for case in public["cases"]
        ]
        self.assertEqual(len({(item["type"], item["message"]) for item in errors}), 4)
        expected = {
            vector["case_id"]: {
                item["path"]: item["value"]
                for item in vector["expected_properties"]
            }
            for vector in oracle["vectors"]
        }
        self.assertEqual(
            {case_id: values["exception_message"] for case_id, values in expected.items()},
            {f"K-O03-{kind}": error["message"] for kind, error in zip(
                ("positive", "negative", "isomorphic", "adversarial"), errors, strict=True
            )},
        )

    def test_host_sequence_controls_attempt_count_and_preserves_error(self) -> None:
        known_good = self._run(case_kind="positive", arm="known_good")
        known_bad = self._run(case_kind="positive", arm="known_bad")
        self.assertTrue(known_good.oracle_pass)
        self.assertFalse(known_bad.oracle_pass)
        self.assertEqual(known_good.observation["attempt_count"], 1)
        self.assertEqual(known_bad.observation["attempt_count"], 3)
        self.assertEqual(
            known_good.observation["exception_message"],
            known_bad.observation["exception_message"],
        )
        self.assertEqual(
            known_good.observation["exception_type"],
            known_bad.observation["exception_type"],
        )

    def test_verifier_b_replays_host_sequence_not_candidate_counter(self) -> None:
        result = self._run(case_kind="adversarial", arm="known_bad")
        leaves = {
            leaf.role: business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        }
        process = leaves["process-exit-fact"]
        sequence = leaves["bounded-broker-sequence-fact"]["payload"]
        rebuilt = permanent_error_b_v2.rebuild_k_o03_from_raw_broker_sequence(
            raw_transport=sequence,
            raw_process_fact=process["payload"],
            candidate_result=result.raw_candidate_result,
        )
        self.assertEqual(rebuilt["attempt_count"], 3)
        self.assertEqual(
            rebuilt["attempt_count"],
            result.observation["attempt_count"],
        )

    def test_formal_verifier_b_main_replays_k_o03_from_persisted_leaves(self) -> None:
        result = self._run(case_kind="isomorphic", arm="known_good")
        serialized = [
            business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        ]
        oracle_payload = dict(result.oracle_leaf.payload)
        public = self.source.load_public_spec("K-O03")
        oracle = self.source.load_independent_oracle("K-O03")
        case_id = "K-O03-isomorphic"
        source_task = {
            "cases": {case_id: next(case for case in public["cases"] if case["case_id"] == case_id)},
            "oracle_vectors": {case_id: next(vector for vector in oracle["vectors"] if vector["case_id"] == case_id)},
            "oracle_digest": digest_value(oracle),
        }
        bound = verifier_b._bind_persisted_critical_facts(
            task_id="K-O03",
            case_id=case_id,
            source_task=source_task,
            oracle_payload=oracle_payload,
            leaves=serialized,
        )
        verified = verifier_b.verify_critical_run(
            task_id="K-O03",
            case_id=case_id,
            source_task=source_task,
            oracle_payload=oracle_payload,
            bound_facts=bound,
        )
        self.assertEqual(verified.observation, result.observation)

    def test_formal_binding_rejects_cross_case_host_leaf(self) -> None:
        result = self._run(case_kind="positive", arm="known_good")
        serialized = [
            business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        ]
        public = self.source.load_public_spec("K-O03")
        oracle = self.source.load_independent_oracle("K-O03")
        cases = {
            case["case_id"]: case
            for case in public["cases"]
        }
        vectors = {
            vector["case_id"]: vector
            for vector in oracle["vectors"]
        }
        positive = "K-O03-positive"
        source_task = {
            "cases": cases,
            "oracle_vectors": vectors,
            "oracle_digest": digest_value(oracle),
        }
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._bind_persisted_critical_facts(
                task_id="K-O03",
                case_id="K-O03-negative",
                source_task=source_task,
                oracle_payload=dict(result.oracle_leaf.payload),
                leaves=serialized,
            )

    def test_b_replay_rejects_cross_case_identity(self) -> None:
        result = self._run(case_kind="positive", arm="known_good")
        leaves = {
            leaf.role: business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        }
        with self.assertRaises(permanent_error_b_v2.PermanentErrorVerificationError):
            permanent_error_b_v2.rebuild_k_o03_from_raw_broker_sequence(
                raw_transport=leaves["bounded-broker-sequence-fact"]["payload"],
                raw_process_fact=leaves["process-exit-fact"]["payload"],
                expected_case_id="K-O03-negative",
            )

    def test_candidate_counter_tamper_does_not_change_host_observation(self) -> None:
        result = self._run(case_kind="positive", arm="known_bad")
        tampered = copy.deepcopy(result.raw_candidate_result)
        self.assertIn(b"attempt_count", tampered)
        sequence = next(
            leaf.payload
            for leaf in result.gate_bundle.leaves
            if leaf.role == "bounded-broker-sequence-fact"
        )
        observation = permanent_error_v2.rebuild_k_o03_from_raw_broker_sequence(
            raw_transport=sequence,
            raw_process_fact={
                **next(
                    leaf.payload
                    for leaf in result.gate_bundle.leaves
                    if leaf.role == "process-exit-fact"
                ),
                "candidate_result_wire_byte_count": None,
                "candidate_result_wire_sha256": None,
                "stderr_byte_count": len(result.raw_stderr),
                "stdout_byte_count": len(result.raw_stdout),
            },
            candidate_result=tampered.replace(b"3", b"1"),
        )
        self.assertEqual(observation["attempt_count"], 3)


if __name__ == "__main__":
    unittest.main()
