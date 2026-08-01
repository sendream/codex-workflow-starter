import base64
import copy
import hashlib
import os
import tempfile
import unittest
from pathlib import Path

from calibration import (
    _formal_closure,
    _formal_records,
    business_cases_v2,
    evidence,
    raw_case_facts_v2,
    workspace_observation_v2,
)
from calibration.authority_source_v2 import (
    inspect_authority_source_root,
    open_authority_source,
)
from shared.canonical import digest_value
from verifier import verifier_b
from verifier.generation_execution_profile_b_v2 import (
    profile_for_generation as verifier_profile_for_generation,
)

try:
    from stage_c_successor_authority import materialize_successor_tree
except ModuleNotFoundError:
    from .stage_c_successor_authority import materialize_successor_tree


G10 = "ghb-calibration-v2-g10"


class GlobalM0RawReplayBTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.base = Path(self.temporary.name)
        self.root = materialize_successor_tree(self.base / "benchmark")
        identity, tree_digest = inspect_authority_source_root(self.root)
        self.source = open_authority_source(
            root=self.root,
            expected_generation=G10,
            source_mode="successor_staging",
            root_identity=identity,
            authority_tree_digest=tree_digest,
        )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def _record_bundle(
        self,
        task_id: str,
        *,
        arm: str = "known_good",
    ) -> tuple[object, dict[str, object], dict[str, dict[str, object]]]:
        case_id = f"{task_id}-adversarial"
        run_id = f"task60-{task_id.lower()}-{arm}"
        result = business_cases_v2.execute_business_case(
            self.root / "calibration" / "v2",
            task_id=task_id,
            case_id=case_id,
            arm=arm,
            run_id=run_id,
            snapshot_root=self.base / f"snapshot-{task_id}-{arm}",
            authority_source=self.source,
        )
        leaves = {
            leaf.role: business_cases_v2.serialize_observational_leaf(leaf)
            for leaf in result.gate_bundle.leaves
        }
        process = leaves["process-exit-fact"]
        snapshot = leaves["workspace-snapshot"]
        identity = process["identity"]
        self.assertIsInstance(identity, dict)
        record = raw_case_facts_v2.build_complete_record(
            generation=G10,
            run_id=run_id,
            task_id=task_id,
            case_id=case_id,
            case_identity_digest=digest_value(identity),
            process_fact_digest=process["leaf_digest"],
            snapshot_fact_digest=snapshot["leaf_digest"],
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
        oracle_payload = dict(result.oracle_leaf.payload)
        return record, oracle_payload, leaves

    def _record(
        self,
        task_id: str,
        *,
        arm: str = "known_good",
    ) -> tuple[object, dict[str, object]]:
        record, oracle_payload, _ = self._record_bundle(task_id, arm=arm)
        return record, oracle_payload

    def _source_task(self, task_id: str) -> dict[str, object]:
        public = dict(self.source.load_public_spec(task_id))
        oracle = dict(self.source.load_independent_oracle(task_id))
        return {
            "cases": {
                case["case_id"]: case for case in public["cases"]
            },
            "oracle_digest": digest_value(oracle),
            "oracle_vectors": {
                vector["case_id"]: vector
                for vector in oracle["vectors"]
            },
        }

    @staticmethod
    def _rebind_leaf(leaf: dict[str, object]) -> None:
        leaf_domain = {
            key: value
            for key, value in leaf.items()
            if key not in {"leaf_digest", "record_type"}
        }
        leaf["leaf_digest"] = digest_value(leaf_domain)

    def _assert_a_b_reject_complete_join(
        self,
        *,
        record: dict[str, object],
        process: dict[str, object],
        snapshot: dict[str, object],
        task_id: str = "K-O01",
    ) -> None:
        roles = {
            "raw-case-facts-v1": "raw_case_facts",
            "raw-leaf-0001": "process_exit_fact",
            "raw-leaf-0002": "safe_snapshot_fact",
        }
        values = {
            "raw-case-facts-v1": record,
            "raw-leaf-0001": process,
            "raw-leaf-0002": snapshot,
        }
        reservation = _formal_records.RunReservation(
            task_id=task_id,
            arm="known_good",
            attempt=1,
            trial_descriptor_digest=digest_value({"trial": "task60"}),
        )
        with self.subTest(side="producer-a"):
            with self.assertRaises(ValueError):
                _formal_closure._validate_raw_case_fact_joins(
                    values,
                    roles,
                    run_id=record["run_id"],
                    reservation=reservation,
                )
        with self.subTest(side="verifier-b"):
            with self.assertRaises(verifier_b.VerifierContractError):
                verifier_b._validate_raw_case_fact_joins_b(
                    values,
                    roles,
                    run_id=record["run_id"],
                    task_id=task_id,
                )

    def test_b_replays_both_global_outcomes_from_persisted_raw_bytes(self) -> None:
        for task_id in ("K-O01", "K-O02"):
            with self.subTest(task_id=task_id):
                record, oracle_payload = self._record(task_id)
                rebuilt = verifier_b._verify_global_m0_raw_projection(
                    task_id=task_id,
                    case_id=f"{task_id}-adversarial",
                    source_task=self._source_task(task_id),
                    raw_case_facts=record,
                    oracle_payload=oracle_payload,
                )
                self.assertEqual(
                    digest_value(rebuilt), oracle_payload["observation_digest"]
                )

    def test_b_replays_known_bad_as_an_observed_oracle_failure(self) -> None:
        for task_id in ("K-O01", "K-O02"):
            with self.subTest(task_id=task_id):
                record, oracle_payload = self._record(
                    task_id,
                    arm="known_bad",
                )
                rebuilt = verifier_b._verify_global_m0_raw_projection(
                    task_id=task_id,
                    case_id=f"{task_id}-adversarial",
                    source_task=self._source_task(task_id),
                    raw_case_facts=record,
                    oracle_payload=oracle_payload,
                )
                self.assertFalse(
                    oracle_payload["oracle_outcome"]["oracle_pass"]
                )
                self.assertEqual(
                    digest_value(rebuilt),
                    oracle_payload["observation_digest"],
                )

    def test_b_rejects_a_observation_tamper_with_fixed_raw_facts(self) -> None:
        for task_id in ("K-O01", "K-O02"):
            with self.subTest(task_id=task_id):
                record, oracle_payload = self._record(task_id)
                tampered = dict(oracle_payload)
                tampered["observation_digest"] = digest_value(
                    {"result": ["forged"]}
                )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b._verify_global_m0_raw_projection(
                        task_id=task_id,
                        case_id=f"{task_id}-adversarial",
                        source_task=self._source_task(task_id),
                        raw_case_facts=record,
                        oracle_payload=tampered,
                    )

    def test_b_rejects_a_outcome_tamper_with_fixed_raw_facts(self) -> None:
        for task_id in ("K-O01", "K-O02"):
            with self.subTest(task_id=task_id):
                record, oracle_payload = self._record(task_id)
                tampered = copy.deepcopy(oracle_payload)
                outcome = tampered["oracle_outcome"]
                outcome["oracle_pass"] = not outcome["oracle_pass"]
                outcome["task_outcome"] = "incomplete"
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b._verify_global_m0_raw_projection(
                        task_id=task_id,
                        case_id=f"{task_id}-adversarial",
                        source_task=self._source_task(task_id),
                        raw_case_facts=record,
                        oracle_payload=tampered,
                    )

    def test_b_rejects_raw_tamper_with_fixed_a_observation(self) -> None:
        for task_id in ("K-O01", "K-O02"):
            record, oracle_payload = self._record(task_id)
            channel_names = (
                ("candidate_result", "stdout", "stderr")
                if task_id == "K-O02"
                else ("candidate_result",)
            )
            for channel_name in channel_names:
                with self.subTest(
                    task_id=task_id,
                    channel=channel_name,
                ):
                    tampered = copy.deepcopy(record)
                    content = (
                        b'environment:SECRET_LOSING_SOURCE_913'
                        if task_id == "K-O02"
                        else b'{"observation":{"result":["forged"]}}\n'
                    )
                    channel = tampered["channels"][channel_name]
                    channel["bytes_base64"] = base64.b64encode(
                        content
                    ).decode("ascii")
                    channel["byte_count"] = len(content)
                    channel["sha256"] = "sha256:" + hashlib.sha256(
                        content
                    ).hexdigest()
                    tampered["artifact_digest"] = (
                        raw_case_facts_v2.artifact_digest(tampered)
                    )
                    with self.assertRaises(
                        verifier_b.VerifierContractError
                    ):
                        verifier_b._verify_global_m0_raw_projection(
                            task_id=task_id,
                            case_id=f"{task_id}-adversarial",
                            source_task=self._source_task(task_id),
                            raw_case_facts=tampered,
                            oracle_payload=oracle_payload,
                        )

    def test_b_rejects_workspace_failure_cross_artifact_digest_drift(
        self,
    ) -> None:
        identity = {
            "case_id": "K-O01-adversarial",
            "channel_contract_digest": digest_value({"channel": "rpc"}),
            "channel_mode": "rpc",
            "generation": G10,
            "run_id": "task60-workspace-join",
        }
        close = {
            "body_exception": None,
            "case_identity": identity,
            "cleanup_completed": True,
            "closed_clean": True,
            "details": [],
            "launcher_returncode": 0,
            "launcher_stderr_join_completed": True,
            "launcher_stdout_join_completed": True,
            "launcher_wait_completed": True,
            "materialized_input_digest": digest_value(
                {"materialized": "input"}
            ),
            "namespace_id": "task60-workspace-join-namespace",
            "snapshot_done": True,
            "snapshot_done_bytes_sent": len(b"SNAPSHOT_DONE"),
            "stderr_join_completed": True,
            "stdout_join_completed": True,
        }
        close["object_digest"] = digest_value(close)
        memory_events = {
            "high": 0,
            "low": 0,
            "max": 0,
            "oom": 0,
            "oom_group_kill": 0,
            "oom_kill": 0,
        }
        process = {
            "identity": identity,
            "leaf_digest": digest_value({"process": "held"}),
            "payload": {
                "candidate_result_digest": digest_value({}),
                "candidate_result_wire_byte_count": 2,
                "candidate_result_wire_sha256": "sha256:"
                + hashlib.sha256(b"{}").hexdigest(),
                "failure": None,
                "identity": identity,
                "namespace_id": "task60-workspace-join-namespace",
                "residual_processes": 0,
                "resource_readback": {
                    "ActiveState": "active",
                    "CandidateReturnCode": 0,
                    "CgroupProcessFactsAvailable": True,
                    "CgroupResidualEverObserved": False,
                    "ControlGroup": "/task60/workspace-join.scope",
                    "DescendantsObserved": False,
                    "MemoryEventsBaseline": dict(memory_events),
                    "MemoryEventsDelta": dict(memory_events),
                    "MemoryMax": 536870912,
                    "TasksMax": 32,
                },
                "session_close": close,
                "stderr_byte_count": 0,
                "stderr_digest": "sha256:" + hashlib.sha256(b"").hexdigest(),
                "stdout_byte_count": 0,
                "stdout_digest": "sha256:" + hashlib.sha256(b"").hexdigest(),
            },
        }

        def observation(name: str) -> dict[str, object]:
            root = self.base / name
            root.mkdir()
            (root / "target").write_bytes(b"outside")
            (root / "candidate-result.json").symlink_to("target")
            descriptor = os.open(
                root,
                os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
            )
            try:
                return workspace_observation_v2.observe_workspace(
                    descriptor
                )
            finally:
                os.close(descriptor)

        held_observation = observation("held-observation")
        failure_fact = workspace_observation_v2.build_workspace_failure_fact(
            identity=identity,
            process_fact_digest=process["leaf_digest"],
            observation=held_observation,
        )
        raw = raw_case_facts_v2.build_failure_record(
            generation=G10,
            run_id=identity["run_id"],
            task_id="K-O01",
            case_id=identity["case_id"],
            case_identity_digest=digest_value(identity),
            process_fact_digest=process["leaf_digest"],
            snapshot_fact_digest=failure_fact["artifact_digest"],
            failure_reason_code="workspace_unsafe_object",
            candidate_result_capture={
                "availability": "available",
                "byte_count": 2,
                "sha256": "sha256:" + hashlib.sha256(b"{}").hexdigest(),
                "source": "rpc_payload",
            },
            observed_counts={
                "maximum_depth": held_observation["maximum_depth"],
                "maximum_path_bytes": held_observation[
                    "maximum_path_bytes"
                ],
                "stderr_bytes": 0,
                "stdout_bytes": 0,
                "workspace_entries": held_observation["entry_count"],
                "workspace_regular_content_bytes": held_observation[
                    "regular_content_byte_count"
                ],
            },
            observed_digests={
                "stderr_sha256": "sha256:" + hashlib.sha256(b"").hexdigest(),
                "stdout_sha256": "sha256:" + hashlib.sha256(b"").hexdigest(),
                "workspace_observation_sha256": held_observation[
                    "workspace_observation_sha256"
                ],
            },
            first_offending_path_sha256=held_observation[
                "first_offending_path_sha256"
            ],
            first_offending_object_kind="symlink",
        )
        roles = {
            "raw-case-facts-v1": "raw_case_facts",
            "raw-leaf-0001": "process_exit_fact",
            "workspace-observation-failure": (
                "workspace_capture_failure_fact"
            ),
        }
        values = {
            "raw-case-facts-v1": raw,
            "raw-leaf-0001": process,
            "workspace-observation-failure": failure_fact,
        }
        verifier_b._validate_raw_case_fact_joins_b(
            values,
            roles,
            run_id=identity["run_id"],
            task_id="K-O01",
        )

        process_drift = copy.deepcopy(failure_fact)
        process_drift["process_fact_digest"] = digest_value(
            {"process": "other"}
        )
        body = dict(process_drift)
        body.pop("artifact_digest")
        process_drift["artifact_digest"] = digest_value(body)
        raw_process_drift = copy.deepcopy(raw)
        raw_process_drift["snapshot_fact_digest"] = process_drift[
            "artifact_digest"
        ]
        raw_process_drift["artifact_digest"] = (
            raw_case_facts_v2.artifact_digest(raw_process_drift)
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_raw_case_fact_joins_b(
                {
                    **values,
                    "raw-case-facts-v1": raw_process_drift,
                    "workspace-observation-failure": process_drift,
                },
                roles,
                run_id=identity["run_id"],
                task_id="K-O01",
            )

        other_observation = copy.deepcopy(held_observation)
        other_observation["entries"][0]["mode"] ^= 1
        other_observation["workspace_observation_sha256"] = digest_value(
            {
                "snapshot_disposition": other_observation[
                    "snapshot_disposition"
                ],
                "entry_count": other_observation["entry_count"],
                "regular_content_byte_count": other_observation[
                    "regular_content_byte_count"
                ],
                "entries": other_observation["entries"],
            }
        )
        other_fact = workspace_observation_v2.build_workspace_failure_fact(
            identity=identity,
            process_fact_digest=process["leaf_digest"],
            observation=other_observation,
        )
        raw_observation_drift = copy.deepcopy(raw)
        raw_observation_drift["snapshot_fact_digest"] = other_fact[
            "artifact_digest"
        ]
        raw_observation_drift["artifact_digest"] = (
            raw_case_facts_v2.artifact_digest(raw_observation_drift)
        )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_raw_case_fact_joins_b(
                {
                    **values,
                    "raw-case-facts-v1": raw_observation_drift,
                    "workspace-observation-failure": other_fact,
                },
                roles,
                run_id=identity["run_id"],
                task_id="K-O01",
            )

    def test_a_b_reject_complete_workspace_snapshot_summary_drift(
        self,
    ) -> None:
        record, _, leaves = self._record_bundle("K-O01")
        process = leaves["process-exit-fact"]
        snapshot = leaves["workspace-snapshot"]
        roles = {
            "raw-case-facts-v1": "raw_case_facts",
            "raw-leaf-0001": "process_exit_fact",
            "raw-leaf-0002": "safe_snapshot_fact",
        }
        values = {
            "raw-case-facts-v1": record,
            "raw-leaf-0001": process,
            "raw-leaf-0002": snapshot,
        }
        reservation = _formal_records.RunReservation(
            task_id="K-O01",
            arm="known_good",
            attempt=1,
            trial_descriptor_digest=digest_value({"trial": "task60"}),
        )
        _formal_closure._validate_raw_case_fact_joins(
            values,
            roles,
            run_id=record["run_id"],
            reservation=reservation,
        )
        verifier_b._validate_raw_case_fact_joins_b(
            values,
            roles,
            run_id=record["run_id"],
            task_id="K-O01",
        )

        channel_drift = copy.deepcopy(record)
        changed_stdout = b"host-channel-drift"
        channel_drift["channels"]["stdout"] = {
            "byte_count": len(changed_stdout),
            "bytes_base64": base64.b64encode(changed_stdout).decode(
                "ascii"
            ),
            "sha256": "sha256:"
            + hashlib.sha256(changed_stdout).hexdigest(),
        }
        channel_drift["artifact_digest"] = (
            raw_case_facts_v2.artifact_digest(channel_drift)
        )
        channel_values = {
            **values,
            "raw-case-facts-v1": channel_drift,
        }
        with self.assertRaises(ValueError):
            _formal_closure._validate_raw_case_fact_joins(
                channel_values,
                roles,
                run_id=record["run_id"],
                reservation=reservation,
            )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_raw_case_fact_joins_b(
                channel_values,
                roles,
                run_id=record["run_id"],
                task_id="K-O01",
            )

        drifted_snapshot = copy.deepcopy(snapshot)
        summary = drifted_snapshot["payload"]["snapshot"]
        summary["file_count"] += 1
        summary["total_bytes"] += 999
        summary["tree_digest"] = digest_value({"forged": "tree"})
        self._rebind_leaf(drifted_snapshot)
        drifted_record = copy.deepcopy(record)
        drifted_record["snapshot_fact_digest"] = drifted_snapshot[
            "leaf_digest"
        ]
        drifted_record["artifact_digest"] = (
            raw_case_facts_v2.artifact_digest(drifted_record)
        )
        drifted_values = {
            **values,
            "raw-case-facts-v1": drifted_record,
            "raw-leaf-0002": drifted_snapshot,
        }
        with self.assertRaises(ValueError):
            _formal_closure._validate_raw_case_fact_joins(
                drifted_values,
                roles,
                run_id=record["run_id"],
                reservation=reservation,
            )
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._validate_raw_case_fact_joins_b(
                drifted_values,
                roles,
                run_id=record["run_id"],
                task_id="K-O01",
            )

    def test_a_b_reject_unknown_complete_process_payload_field(self) -> None:
        record, _, leaves = self._record_bundle("K-O01")
        process = copy.deepcopy(leaves["process-exit-fact"])
        snapshot = copy.deepcopy(leaves["workspace-snapshot"])
        process["payload"]["unexpected_process_field"] = "forged"
        self._rebind_leaf(process)
        snapshot["payload"]["process_binding_digest"] = digest_value(
            process["payload"]
        )
        self._rebind_leaf(snapshot)
        record["process_fact_digest"] = process["leaf_digest"]
        record["snapshot_fact_digest"] = snapshot["leaf_digest"]
        record["artifact_digest"] = raw_case_facts_v2.artifact_digest(record)
        self._assert_a_b_reject_complete_join(
            record=record,
            process=process,
            snapshot=snapshot,
        )

    def test_a_b_reject_unknown_complete_snapshot_summary_field(self) -> None:
        record, _, leaves = self._record_bundle("K-O01")
        process = copy.deepcopy(leaves["process-exit-fact"])
        snapshot = copy.deepcopy(leaves["workspace-snapshot"])
        snapshot["payload"]["snapshot"][
            "unexpected_snapshot_field"
        ] = "forged"
        self._rebind_leaf(snapshot)
        record["snapshot_fact_digest"] = snapshot["leaf_digest"]
        record["artifact_digest"] = raw_case_facts_v2.artifact_digest(record)
        self._assert_a_b_reject_complete_join(
            record=record,
            process=process,
            snapshot=snapshot,
        )

    def test_a_b_reject_snapshot_tree_digest_not_rebuilt_from_raw(self) -> None:
        record, _, leaves = self._record_bundle("K-O01")
        process = copy.deepcopy(leaves["process-exit-fact"])
        snapshot = copy.deepcopy(leaves["workspace-snapshot"])
        snapshot["payload"]["snapshot"]["tree_digest"] = digest_value(
            {"forged": "strict-tree"}
        )
        self._rebind_leaf(snapshot)
        record["snapshot_fact_digest"] = snapshot["leaf_digest"]
        record["artifact_digest"] = raw_case_facts_v2.artifact_digest(record)
        self._assert_a_b_reject_complete_join(
            record=record,
            process=process,
            snapshot=snapshot,
        )

    def test_a_b_reject_stale_snapshot_process_binding(self) -> None:
        record, _, leaves = self._record_bundle("K-O01")
        process = copy.deepcopy(leaves["process-exit-fact"])
        snapshot = copy.deepcopy(leaves["workspace-snapshot"])
        process["payload"]["candidate_result_digest"] = digest_value(
            {"forged": "candidate-result"}
        )
        self._rebind_leaf(process)
        record["process_fact_digest"] = process["leaf_digest"]
        record["artifact_digest"] = raw_case_facts_v2.artifact_digest(record)
        self._assert_a_b_reject_complete_join(
            record=record,
            process=process,
            snapshot=snapshot,
        )

    def test_a_b_reject_nested_process_payload_drift(self) -> None:
        def close_unknown(payload: dict[str, object]) -> None:
            close = payload["session_close"]
            close["unexpected_close_field"] = "forged"
            unsigned = dict(close)
            unsigned.pop("object_digest")
            close["object_digest"] = digest_value(unsigned)

        def readback_unknown(payload: dict[str, object]) -> None:
            payload["resource_readback"]["UnexpectedResource"] = 1

        def memory_unknown(payload: dict[str, object]) -> None:
            payload["resource_readback"]["MemoryEventsDelta"][
                "unexpected"
            ] = 0

        def negative_resource(payload: dict[str, object]) -> None:
            payload["resource_readback"]["MemoryMax"] = -1

        def close_digest_drift(payload: dict[str, object]) -> None:
            payload["session_close"]["object_digest"] = digest_value(
                {"forged": "close"}
            )

        def snapshot_not_done(payload: dict[str, object]) -> None:
            close = payload["session_close"]
            close["snapshot_done"] = False
            unsigned = dict(close)
            unsigned.pop("object_digest")
            close["object_digest"] = digest_value(unsigned)

        base_record, _, base_leaves = self._record_bundle("K-O01")
        for name, mutate in (
            ("session-close-unknown", close_unknown),
            ("resource-readback-unknown", readback_unknown),
            ("memory-events-unknown", memory_unknown),
            ("negative-resource", negative_resource),
            ("session-close-digest", close_digest_drift),
            ("snapshot-not-done", snapshot_not_done),
        ):
            with self.subTest(name=name):
                record = copy.deepcopy(base_record)
                process = copy.deepcopy(base_leaves["process-exit-fact"])
                snapshot = copy.deepcopy(base_leaves["workspace-snapshot"])
                mutate(process["payload"])
                self._rebind_leaf(process)
                snapshot["payload"]["process_binding_digest"] = digest_value(
                    process["payload"]
                )
                self._rebind_leaf(snapshot)
                record["process_fact_digest"] = process["leaf_digest"]
                record["snapshot_fact_digest"] = snapshot["leaf_digest"]
                record["artifact_digest"] = raw_case_facts_v2.artifact_digest(
                    record
                )
                self._assert_a_b_reject_complete_join(
                    record=record,
                    process=process,
                    snapshot=snapshot,
                )
                with self.assertRaises(verifier_b.VerifierContractError):
                    verifier_b._leaf(
                        process,
                        record["run_id"],
                        profile=verifier_profile_for_generation(G10),
                    )

    def test_k_c02_nonempty_complete_workspace_joins_a_and_b(self) -> None:
        record, _, leaves = self._record_bundle("K-C02")
        self.assertGreater(record["workspace"]["entry_count"], 0)
        process = leaves["process-exit-fact"]
        snapshot = leaves["workspace-snapshot"]
        roles = {
            "raw-case-facts-v1": "raw_case_facts",
            "raw-leaf-0001": "process_exit_fact",
            "raw-leaf-0002": "safe_snapshot_fact",
        }
        values = {
            "raw-case-facts-v1": record,
            "raw-leaf-0001": process,
            "raw-leaf-0002": snapshot,
        }
        reservation = _formal_records.RunReservation(
            task_id="K-C02",
            arm="known_good",
            attempt=1,
            trial_descriptor_digest=digest_value({"trial": "task60-k-c02"}),
        )
        _formal_closure._validate_raw_case_fact_joins(
            values,
            roles,
            run_id=record["run_id"],
            reservation=reservation,
        )
        verifier_b._validate_raw_case_fact_joins_b(
            values,
            roles,
            run_id=record["run_id"],
            task_id="K-C02",
        )

    def test_a_b_reject_k_c02_raw_source_mode_drift(self) -> None:
        record, _, leaves = self._record_bundle("K-C02")
        process = copy.deepcopy(leaves["process-exit-fact"])
        snapshot = copy.deepcopy(leaves["workspace-snapshot"])
        entry = next(
            item
            for item in record["workspace"]["entries"]
            if item["object_kind"] == "regular"
        )
        entry["mode"] = int(entry["mode"]) ^ 0o100
        workspace_body = dict(record["workspace"])
        workspace_body.pop("tree_digest")
        record["workspace"]["tree_digest"] = digest_value(workspace_body)
        record["artifact_digest"] = raw_case_facts_v2.artifact_digest(record)
        self._assert_a_b_reject_complete_join(
            record=record,
            process=process,
            snapshot=snapshot,
            task_id="K-C02",
        )

    def test_a_b_reject_k_c02_source_workspace_summary_drift(self) -> None:
        record, _, leaves = self._record_bundle("K-C02")
        process = copy.deepcopy(leaves["process-exit-fact"])
        snapshot = copy.deepcopy(leaves["workspace-snapshot"])
        snapshot["payload"]["snapshot"][
            "source_workspace_observation_sha256"
        ] = digest_value({"forged": "source-observation"})
        self._rebind_leaf(snapshot)
        record["snapshot_fact_digest"] = snapshot["leaf_digest"]
        record["artifact_digest"] = raw_case_facts_v2.artifact_digest(record)
        self._assert_a_b_reject_complete_join(
            record=record,
            process=process,
            snapshot=snapshot,
            task_id="K-C02",
        )

    def test_verifier_leaf_uses_the_active_g10_profile(self) -> None:
        record, _, leaves = self._record_bundle("K-O01")
        process = leaves["process-exit-fact"]
        rebuilt = verifier_b._leaf(
            process,
            record["run_id"],
            profile=verifier_profile_for_generation(G10),
        )
        self.assertEqual(rebuilt, process)

    def test_b_leaf_seam_rejects_unknown_g10_snapshot_summary_field(self) -> None:
        record, _, leaves = self._record_bundle("K-O01")
        snapshot = copy.deepcopy(leaves["workspace-snapshot"])
        snapshot["payload"]["snapshot"][
            "unexpected_snapshot_field"
        ] = "forged"
        self._rebind_leaf(snapshot)
        with self.assertRaises(verifier_b.VerifierContractError):
            verifier_b._leaf(
                snapshot,
                record["run_id"],
                profile=verifier_profile_for_generation(G10),
            )

    def test_b_leaf_seam_preserves_g9_snapshot_baseline(self) -> None:
        record, _, leaves = self._record_bundle("K-O01")
        snapshot = copy.deepcopy(leaves["workspace-snapshot"])
        snapshot["identity"]["generation"] = "ghb-calibration-v2-g9"
        snapshot["payload"]["identity"][
            "generation"
        ] = "ghb-calibration-v2-g9"
        summary = snapshot["payload"]["snapshot"]
        for field in (
            "candidate_result_file_byte_count",
            "candidate_result_file_sha256",
            "source_workspace_entry_count",
            "source_workspace_maximum_depth",
            "source_workspace_maximum_path_bytes",
            "source_workspace_observation_sha256",
            "source_workspace_regular_content_byte_count",
            "workspace_content_tree_digest",
        ):
            summary.pop(field)
        self._rebind_leaf(snapshot)
        rebuilt = verifier_b._leaf(
            snapshot,
            record["run_id"],
            profile=verifier_profile_for_generation(
                "ghb-calibration-v2-g9"
            ),
        )
        self.assertEqual(rebuilt, snapshot)


if __name__ == "__main__":
    unittest.main()
