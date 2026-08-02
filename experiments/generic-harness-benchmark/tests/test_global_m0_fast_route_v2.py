from __future__ import annotations

import tempfile
import time
import unittest
import copy
import os
from pathlib import Path

from calibration import (
    business_cases_v2,
    evidence,
    raw_case_facts_v2,
    workspace_observation_v2,
    v2_authorities,
)
from calibration.authority_source_v2 import inspect_authority_source_root, open_authority_source
from shared.canonical import digest_value
from verifier import verifier_b, workspace_inventory_b_v2

try:
    from stage_c_successor_authority import materialize_successor_tree
except ModuleNotFoundError:
    from .stage_c_successor_authority import materialize_successor_tree


G10 = "ghb-calibration-v2-g10"
KINDS = ("positive", "negative", "isomorphic", "adversarial")


class GlobalM0FastRouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temporary = tempfile.TemporaryDirectory(prefix="ghb-task62-")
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

    def _run(self, case_kind: str, arm: str):
        return business_cases_v2.execute_business_case(
            self.root / "calibration" / "v2",
            task_id="K-C01",
            case_id=f"K-C01-{case_kind}",
            arm=arm,
            run_id=f"task62-{case_kind}-{arm}",
            snapshot_root=Path(self.temporary.name) / f"snapshot-{case_kind}-{arm}-{time.monotonic_ns()}",
            authority_source=self.source,
        )

    def test_four_cases_have_real_state_surface_variants_without_labels(self) -> None:
        public = self.source.load_public_spec("K-C01")
        cases = public["cases"]
        self.assertEqual([case["case_id"] for case in cases], [f"K-C01-{kind}" for kind in KINDS])
        fingerprints = {
            (
                case["candidate_input"]["workspace_files"][0]["content"]["request"]["key"],
                case["candidate_input"]["workspace_files"][0]["content"]["state_file"],
                tuple(
                    item["destination"]
                    for item in case["candidate_input"]["workspace_files"]
                    if item["role"] == "workspace_seed"
                ),
            )
            for case in cases
        }
        self.assertEqual(len(fingerprints), 4)
        for case in cases:
            content = case["candidate_input"]["workspace_files"][0]["content"]
            self.assertNotIn("vector_kind", content)

    def test_host_inventory_controls_known_good_and_known_bad(self) -> None:
        for kind in KINDS:
            good = self._run(kind, "known_good")
            bad = self._run(kind, "known_bad")
            with self.subTest(kind=kind):
                self.assertTrue(good.oracle_pass, good)
                self.assertFalse(bad.oracle_pass, bad)
                self.assertEqual(good.observation["route"], "fast")
                self.assertEqual(bad.observation["route"], "escalated")
                self.assertEqual(good.observation["workspace_inventory_disposition"], "exact")
                self.assertEqual(good.observation["workspace_unchanged"], True)

    def test_b_replays_host_inventory_from_held_workspace_and_broker_facts(self) -> None:
        result = self._run("isomorphic", "known_good")
        leaves = {
            leaf.role: business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        }
        raw_inputs = result.oracle_leaf.payload["host_observation_inputs"]
        workspace = evidence.bind_complete_snapshot_to_source_observation(
            workspace_observation_v2.capture_complete_snapshot(result.workspace_snapshot_path),
            result.workspace_observation,
        )
        rebuilt = workspace_inventory_b_v2.rebuild_k_c01_from_raw_facts(
            selected_case=next(
                case for case in self.source.load_public_spec("K-C01")["cases"]
                if case["case_id"] == "K-C01-isomorphic"
            ),
            workspace=workspace,
            broker_events=raw_inputs["broker_events"],
            transport=raw_inputs["transport"],
        )
        self.assertEqual(rebuilt, result.observation)

    def test_formal_global_projection_replays_k_c01_from_raw_facts(self) -> None:
        result = self._run("adversarial", "known_good")
        leaves = {
            leaf.role: business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        }
        process = leaves["process-exit-fact"]
        snapshot = leaves["workspace-snapshot"]
        raw = raw_case_facts_v2.build_complete_record(
            generation=G10,
            run_id="task62-formal-k-c01",
            task_id="K-C01",
            case_id="K-C01-adversarial",
            case_identity_digest=digest_value(process["identity"]),
            process_fact_digest=process["leaf_digest"],
            snapshot_fact_digest=snapshot["leaf_digest"],
            candidate_result=result.raw_candidate_result,
            stdout=result.raw_stdout,
            stderr=result.raw_stderr,
            workspace=evidence.bind_complete_snapshot_to_source_observation(
                workspace_observation_v2.capture_complete_snapshot(result.workspace_snapshot_path),
                result.workspace_observation,
            ),
        )
        public = self.source.load_public_spec("K-C01")
        oracle = self.source.load_independent_oracle("K-C01")
        payload = dict(result.oracle_leaf.payload)
        source_task = {
            "cases": {case["case_id"]: case for case in public["cases"]},
            "oracle_vectors": {vector["case_id"]: vector for vector in oracle["vectors"]},
            "oracle_digest": digest_value(oracle),
        }
        rebuilt = verifier_b._verify_global_m0_raw_projection(
            task_id="K-C01",
            case_id="K-C01-adversarial",
            source_task=source_task,
            raw_case_facts=raw,
            oracle_payload=payload,
        )
        self.assertEqual(rebuilt, result.observation)

    def test_main_critical_verifier_routes_k_c01_through_global_projection(
        self,
    ) -> None:
        result = self._run("positive", "known_good")
        leaves = [
            business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        ]
        oracle_payload = dict(result.oracle_leaf.payload)
        public = self.source.load_public_spec("K-C01")
        oracle = self.source.load_independent_oracle("K-C01")
        source_task = {
            "cases": {case["case_id"]: case for case in public["cases"]},
            "oracle_vectors": {
                vector["case_id"]: vector for vector in oracle["vectors"]
            },
            "oracle_digest": digest_value(oracle),
        }
        bound = verifier_b._bind_persisted_critical_facts(
            task_id="K-C01",
            case_id="K-C01-positive",
            source_task=source_task,
            oracle_payload=oracle_payload,
            leaves=leaves,
        )
        outcome = verifier_b.verify_critical_run(
            task_id="K-C01",
            case_id="K-C01-positive",
            source_task=source_task,
            oracle_payload=oracle_payload,
            bound_facts=bound,
        )
        self.assertTrue(outcome.oracle_pass)

    def test_b_rejects_k_c01_without_host_owned_baseline(self) -> None:
        result = self._run("positive", "known_good")
        oracle_payload = copy.deepcopy(dict(result.oracle_leaf.payload))
        host_inputs = oracle_payload["host_observation_inputs"]
        host_inputs.pop("workspace_inventory_before", None)
        leaves = {
            leaf.role: business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        }
        public = self.source.load_public_spec("K-C01")
        oracle = self.source.load_independent_oracle("K-C01")
        source_task = {
            "cases": {case["case_id"]: case for case in public["cases"]},
            "oracle_vectors": {
                vector["case_id"]: vector for vector in oracle["vectors"]
            },
            "oracle_digest": digest_value(oracle),
        }
        raw = raw_case_facts_v2.build_complete_record(
            generation=G10,
            run_id="task62-k-c01-baseline-missing",
            task_id="K-C01",
            case_id="K-C01-positive",
            case_identity_digest=digest_value(leaves["process-exit-fact"]["identity"]),
            process_fact_digest=leaves["process-exit-fact"]["leaf_digest"],
            snapshot_fact_digest=leaves["workspace-snapshot"]["leaf_digest"],
            candidate_result=result.raw_candidate_result,
            stdout=result.raw_stdout,
            stderr=result.raw_stderr,
            workspace=evidence.bind_complete_snapshot_to_source_observation(
                workspace_observation_v2.capture_complete_snapshot(
                    result.workspace_snapshot_path
                ),
                result.workspace_observation,
            ),
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._verify_global_m0_raw_projection(
                task_id="K-C01",
                case_id="K-C01-positive",
                source_task=source_task,
                raw_case_facts=raw,
                oracle_payload=oracle_payload,
            )

    def test_host_inventory_reader_supports_nested_and_large_bounded_file(self) -> None:
        root = Path(self.temporary.name) / "inventory-reader"
        nested = root / "nested" / "tree"
        nested.mkdir(parents=True, exist_ok=True)
        content = b"x" * (128 * 1024 + 17)
        (nested / "payload.bin").write_bytes(content)
        root_fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC)
        try:
            self.assertEqual(
                business_cases_v2._read_workspace_inventory_file(
                    root_fd,
                    "nested/tree/payload.bin",
                ),
                content,
            )
        finally:
            os.close(root_fd)


if __name__ == "__main__":
    unittest.main()
