from __future__ import annotations

import json
import hashlib
import os
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from calibration import (
    atomic_publish_host_v2,
    business_cases_v2,
    evidence,
    evaluator_a,
    global_m0_outcome_v2,
    sandbox,
    v2_lane,
    workspace_observation_v2,
)
from calibration.authority_source_v2 import (
    inspect_authority_source_root,
    open_authority_source,
)
from shared.canonical import canonical_bytes, digest_value

try:
    from stage_c_successor_authority import materialize_successor_tree
except ModuleNotFoundError:
    from .stage_c_successor_authority import materialize_successor_tree


G10 = "ghb-calibration-v2-g10"


class BranchArtifactClosureV2Tests(unittest.TestCase):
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

    def _campaign(self, *, namespace: str | None = None):
        source = self.source
        campaign_root = self.base
        if namespace is not None:
            campaign_root = self.base / f"campaign-{namespace}"
            campaign_root.mkdir()
        payloads = {
            "task_public_spec_digest": {"authority": "public"},
            "arm_treatment_digest": {"authority": "treatment"},
            "independent_oracle_digest": {"authority": "oracle"},
            "sandbox_contract_digest": dict(source.load_sandbox_contract()),
            "evaluator_a_digest": {"source": "evaluator-a"},
            "verifier_b_digest": {"source": "verifier-b"},
            "critical_mutation_catalog_digest": dict(
                source.load_mutation_catalog()
            ),
            "predicate_registry_digest": {"registry": "g10-test"},
            "trial_crosswalk_digest": dict(source.load_crosswalk()),
            "generation_revocation_registry_digest": json.loads(
                source.load_revocation_registry_bytes()
            ),
        }
        files: dict[str, Path] = {}
        for role, payload in payloads.items():
            path = campaign_root / f"{role}.json"
            path.write_bytes(canonical_bytes(payload))
            files[role] = path
        policy_path = campaign_root / "instrument-policy.json"
        built = v2_lane.build_phase1a_suite_manifest(
            self.root / "calibration" / "v2",
            authority_files=files,
            instrument_policy_path=policy_path,
            runtime_closure_digest=digest_value(
                payloads["sandbox_contract_digest"]
            ),
            runtime_bundle_binding_digest=digest_value({"bundle": "binding"}),
            runtime_bundle_manifest_digest=digest_value({"bundle": "manifest"}),
            runtime_bundle_inventory_digest=digest_value({"bundle": "inventory"}),
            schema_family_digest=digest_value({"schema": "g10-test"}),
            benchmark_base_commit="1" * 40,
            benchmark_head_commit="2" * 40,
            generated_at="2026-08-01T00:00:00Z",
            generator_identity="task60-branch-test",
            bwrap_path="/usr/bin/bwrap",
            bwrap_version="bubblewrap test",
            bwrap_digest=digest_value({"tool": "bwrap"}),
            python_executable_path="/usr/bin/python3",
            python_executable_digest=digest_value({"tool": "python"}),
            authority_source=source,
        )
        policy = json.loads(policy_path.read_bytes())
        authority_payloads = {
            "suite_manifest": built.manifest.to_json(),
            "instrument_policy": policy,
            "schema_family": {"schema": "g10-test"},
            "predicate_registry": payloads["predicate_registry_digest"],
            "trial_crosswalk": payloads["trial_crosswalk_digest"],
            "generation_revocation_registry": payloads[
                "generation_revocation_registry_digest"
            ],
            "runtime_closure": payloads["sandbox_contract_digest"],
            "critical_mutation_catalog": payloads[
                "critical_mutation_catalog_digest"
            ],
        }
        authorities = tuple(
            evaluator_a.build_authority_artifact(role, authority_payloads[role])
            for role in evaluator_a.AUTHORITY_INPUT_ROLES
        )
        return v2_lane.prepare_campaign(
            self.root / "calibration" / "v2",
            state_root=campaign_root / "formal",
            suite_build=built,
            authority_inputs=authorities,
            artifact_value_limits=source.profile.artifact_value_limits.to_json(),
            authority_source=source,
        )

    def _actual_artifact_ids(self, campaign, run_id: str) -> set[str]:
        return set(self._actual_artifact_values(campaign, run_id))

    def _actual_artifact_values(
        self,
        campaign,
        run_id: str,
    ) -> dict[str, object]:
        run_index: dict[str, object] | None = None
        for name in os.listdir(campaign.handle.root_fd):
            if not name.endswith("--index.json"):
                continue
            descriptor = os.open(
                name,
                os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
                dir_fd=campaign.handle.root_fd,
            )
            try:
                value = json.loads(os.read(descriptor, 1_048_576))
            finally:
                os.close(descriptor)
            if value.get("record_type") == "run_index" and value.get(
                "run_id"
            ) == run_id:
                run_index = value
                break
        self.assertIsNotNone(run_index)
        artifact_values: dict[str, object] = {}
        for reference in run_index["artifacts"]:  # type: ignore[index]
            artifact_name = reference["name"]
            descriptor = os.open(
                artifact_name,
                os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW,
                dir_fd=campaign.handle.root_fd,
            )
            try:
                artifact = json.loads(os.read(descriptor, 2_000_000))
            finally:
                os.close(descriptor)
            artifact_values[artifact["artifact_id"]] = artifact["value"]
        return artifact_values

    def _expected_artifact_ids(
        self,
        campaign,
        *,
        slot_id: str,
        outcome_name: str,
    ) -> set[str]:
        outcome = campaign.profile.run_artifact_contract.slots[
            slot_id
        ].outcomes[outcome_name]
        self.assertEqual(len(outcome.run_instances), 1)
        return set(outcome.run_instances[0].artifacts)

    def _unsafe_workspace_observation(self) -> dict[str, object]:
        directory = self.base / "unsafe-observation"
        directory.mkdir()
        (directory / "target").write_text("outside", encoding="utf-8")
        os.symlink("target", directory / "candidate-link")
        descriptor = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
        try:
            return workspace_observation_v2.observe_workspace(descriptor)
        finally:
            os.close(descriptor)

    def test_missing_broker_result_is_included_negative_without_replacement(self) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-C02"
            and slot["cohort"] == "critical_adversarial"
        )
        missing = workspace_observation_v2.CandidateResultCapture(
            record={
                "availability": "missing",
                "source": "broker_workspace_file",
            },
            content=None,
        )
        with mock.patch.object(
            workspace_observation_v2,
            "capture_candidate_result",
            return_value=missing,
        ):
            publication = v2_lane.execute_business_slot(
                campaign,
                slot["slot_id"],
                run_id="task60-capture-negative",
            )
        self.assertIsInstance(
            publication,
            v2_lane.NegativeBusinessRunPublication,
        )
        self.assertEqual(publication.outcome_name, "channel_capture_failure")
        self.assertFalse(publication.crosswalk_decision["replacement_allowed"])
        self.assertIn("raw_case_facts", publication.artifact_roles)
        self.assertFalse(campaign._closed)
        self.assertEqual(
            self._actual_artifact_ids(campaign, publication.run_id),
            self._expected_artifact_ids(
                campaign,
                slot_id=publication.slot_id,
                outcome_name=publication.outcome_name,
            ),
        )

    def test_outer_candidate_failure_has_process_and_crosswalk_only(self) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-O03"
            and slot["cohort"] == "global_m0_adversarial"
        )
        publication = v2_lane.execute_business_slot(
            campaign,
            slot["slot_id"],
            run_id="task60-execution-negative",
        )
        self.assertIsInstance(
            publication,
            v2_lane.NegativeBusinessRunPublication,
        )
        self.assertEqual(
            publication.outcome_name,
            "candidate_execution_failure",
        )
        self.assertEqual(publication.raw_leaf_roles, ("process-exit-fact",))
        self.assertNotIn("raw_case_facts", publication.artifact_roles)
        self.assertFalse(publication.crosswalk_decision["replacement_allowed"])
        self.assertFalse(campaign._closed)
        self.assertEqual(
            self._actual_artifact_ids(campaign, publication.run_id),
            self._expected_artifact_ids(
                campaign,
                slot_id=publication.slot_id,
                outcome_name=publication.outcome_name,
            ),
        )

    def test_b_accepts_candidate_broker_execution_failure_transport_binding(
        self,
    ) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-O03"
            and slot["cohort"] == "global_m0_adversarial"
        )
        publication = v2_lane.execute_business_slot(
            campaign,
            slot["slot_id"],
            run_id="task60-broker-transport-negative",
        )
        artifacts = self._actual_artifact_values(
            campaign,
            publication.run_id,
        )
        process = artifacts["raw-leaf-0001"]
        self.assertEqual(
            process["payload"]["failure"]["origin"],
            "candidate",
        )
        self.assertIsNotNone(
            process["payload"]["transport_fact_digest"]
        )
        from verifier import verifier_b

        self.assertEqual(
            verifier_b._negative_process_provenance(process),
            ("candidate", "candidate_nonzero_exit"),
        )

    def test_g10_rpc_wrong_shape_returns_candidate_result_invalid(self) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-O01"
            and slot["cohort"] == "global_m0_adversarial"
        )
        with mock.patch.object(
            business_cases_v2,
            "_project_success_observation",
            side_effect=global_m0_outcome_v2.GlobalM0OutcomeError(
                "wrong business shape"
            ),
        ):
            publication = v2_lane.execute_business_slot(
                campaign,
                slot["slot_id"],
                run_id="task60-rpc-wrong-shape",
            )
        self.assertIsInstance(
            publication,
            v2_lane.NegativeBusinessRunPublication,
        )
        self.assertEqual(
            publication.failure_reason_code,
            "candidate_result_invalid",
        )
        self.assertEqual(publication.outcome_name, "channel_capture_failure")
        self.assertFalse(campaign._closed)

        k_o02_slot = next(
            selected
            for selected in campaign.slots.values()
            if selected["task_id"] == "K-O02"
            and selected["cohort"] == "global_m0_adversarial"
        )
        malformed = canonical_bytes(
            {
                "observation": {
                    "leaked_sources": [[]],
                    "resolved_source": "project",
                    "resolved_value": 1,
                }
            }
        )[:-1]
        with mock.patch.object(
            business_cases_v2,
            "_freeze_rpc_candidate_result",
            return_value=malformed,
        ):
            k_o02_publication = v2_lane.execute_business_slot(
                campaign,
                k_o02_slot["slot_id"],
                run_id="task60-k-o02-nested-shape",
            )
        self.assertEqual(
            k_o02_publication.failure_reason_code,
            "candidate_result_invalid",
        )
        self.assertFalse(campaign._closed)

    def test_kernel_failure_is_never_issued_as_candidate_failure(self) -> None:
        execution = SimpleNamespace(
            failure=sandbox.SandboxFailure(
                "kernel",
                "resource_control_unavailable",
                "controlled-kernel-failure",
            ),
            stdout=b"",
            stderr=b"",
        )

        @contextmanager
        def controlled_case(*_args, **_kwargs):
            yield SimpleNamespace(run=lambda: execution)

        with mock.patch.object(
            sandbox,
            "fresh_case",
            side_effect=controlled_case,
        ):
            with self.assertRaisesRegex(
                business_cases_v2.BusinessCaseError,
                "infrastructure",
            ):
                business_cases_v2.execute_business_case(
                    self.root / "calibration" / "v2",
                    task_id="K-O01",
                    case_id="K-O01-adversarial",
                    arm="known_good",
                    run_id="task60-kernel-infra",
                    snapshot_root=self.base / "kernel-infra-snapshot",
                    authority_source=self.source,
                )

    def test_host_projection_invariant_is_not_candidate_failure(self) -> None:
        with mock.patch.object(
            atomic_publish_host_v2,
            "execute_atomic_publish_requests",
            return_value={},
        ):
            with self.assertRaisesRegex(
                business_cases_v2.BusinessCaseError,
                "Host observation",
            ):
                business_cases_v2.execute_business_case(
                    self.root / "calibration" / "v2",
                    task_id="K-O04",
                    case_id="K-O04-adversarial",
                    arm="known_good",
                    run_id="task60-host-projection-invariant",
                    snapshot_root=self.base / "host-projection-snapshot",
                    authority_source=self.source,
                )

    def test_g9_candidate_failure_preserves_historical_fail_close(self) -> None:
        execution = SimpleNamespace(
            failure=sandbox.SandboxFailure(
                "candidate",
                "candidate_nonzero_exit",
                "controlled-candidate-failure",
            ),
            stdout=b"",
            stderr=b"",
        )

        @contextmanager
        def controlled_case(*_args, **_kwargs):
            yield SimpleNamespace(run=lambda: execution)

        frozen = (
            Path(__file__).resolve().parents[1] / "calibration" / "v2"
        )
        with mock.patch.object(
            sandbox,
            "fresh_case",
            side_effect=controlled_case,
        ):
            with self.assertRaisesRegex(
                business_cases_v2.BusinessCaseError,
                "execution failed",
            ):
                business_cases_v2.execute_business_case(
                    frozen,
                    task_id="K-O01",
                    case_id="K-O01-reference",
                    arm="known_good",
                    run_id="task60-g9-candidate-failure",
                    snapshot_root=self.base / "g9-failure-snapshot",
                )

    def test_workspace_failure_has_exact_failure_artifact_closure(self) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-C02"
            and slot["cohort"] == "critical_adversarial"
        )
        observation = self._unsafe_workspace_observation()
        self.assertEqual(
            observation["failure_reason_code"],
            "workspace_unsafe_object",
        )
        with mock.patch.object(
            workspace_observation_v2,
            "observe_workspace",
            return_value=observation,
        ):
            publication = v2_lane.execute_business_slot(
                campaign,
                slot["slot_id"],
                run_id="task60-workspace-negative",
            )
        self.assertIsInstance(
            publication,
            v2_lane.NegativeBusinessRunPublication,
        )
        self.assertEqual(publication.outcome_name, "capture_failure")
        self.assertFalse(publication.crosswalk_decision["replacement_allowed"])
        self.assertEqual(
            self._actual_artifact_ids(campaign, publication.run_id),
            self._expected_artifact_ids(
                campaign,
                slot_id=publication.slot_id,
                outcome_name=publication.outcome_name,
            ),
        )

    def test_generated_workspace_failure_publishes_its_required_leaf(
        self,
    ) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-C02"
            and slot["cohort"] == "generated_episode"
        )
        observation = self._unsafe_workspace_observation()
        with mock.patch.object(
            workspace_observation_v2,
            "observe_workspace",
            return_value=observation,
        ):
            publication = v2_lane.execute_business_slot(
                campaign,
                slot["slot_id"],
                run_id="task60-generated-workspace-negative",
            )
        actual = self._actual_artifact_ids(campaign, publication.run_id)
        self.assertEqual(publication.outcome_name, "capture_failure")
        self.assertIn("workspace-observation-failure", actual)
        self.assertIn("raw-case-facts-v1", actual)
        self.assertEqual(
            actual,
            self._expected_artifact_ids(
                campaign,
                slot_id=publication.slot_id,
                outcome_name=publication.outcome_name,
            ),
        )

    def test_unsafe_and_unstable_candidate_results_are_closed_failures(
        self,
    ) -> None:
        for availability, expected_reason, extra in (
            (
                "unsafe",
                "workspace_unsafe_object",
                {
                    "object_kind": "symlink",
                    "relative_path_sha256": "sha256:"
                    + hashlib.sha256(b"candidate-result.json").hexdigest(),
                },
            ),
            (
                "unstable",
                "workspace_unstable",
                {
                    "instability_reason": "binding_changed",
                    "object_kind": "regular",
                    "relative_path_sha256": "sha256:"
                    + hashlib.sha256(b"candidate-result.json").hexdigest(),
                },
            ),
        ):
            with self.subTest(availability=availability):
                campaign = self._campaign(namespace=availability)
                self.addCleanup(campaign.close)
                slot = next(
                    slot
                    for slot in campaign.slots.values()
                    if slot["task_id"] == "K-C02"
                    and slot["cohort"] == "critical_adversarial"
                )
                capture = workspace_observation_v2.CandidateResultCapture(
                    record={
                        "availability": availability,
                        "source": "broker_workspace_file",
                        **extra,
                    },
                    content=None,
                )
                observed_root = self.base / f"observed-{availability}"
                observed_root.mkdir()
                result_path = observed_root / "candidate-result.json"
                if availability == "unsafe":
                    result_path.symlink_to("missing")
                else:
                    result_path.write_bytes(b"{}")
                observed_fd = os.open(
                    observed_root,
                    os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC,
                )
                try:
                    observed = workspace_observation_v2.observe_workspace(
                        observed_fd
                    )
                finally:
                    os.close(observed_fd)
                if availability == "unstable":
                    observed = (
                        workspace_observation_v2
                        .source_snapshot_failure_observation(
                            observed,
                            offending_path="candidate-result.json",
                            object_kind="regular",
                        )
                    )
                with (
                    mock.patch.object(
                        workspace_observation_v2,
                        "capture_candidate_result",
                        return_value=capture,
                    ),
                    mock.patch.object(
                        workspace_observation_v2,
                        "observe_workspace",
                        return_value=observed,
                    ),
                ):
                    publication = v2_lane.execute_business_slot(
                        campaign,
                        slot["slot_id"],
                        run_id=f"task60-candidate-result-{availability}",
                    )
                self.assertIsInstance(
                    publication,
                    v2_lane.NegativeBusinessRunPublication,
                )
                self.assertEqual(
                    publication.outcome_name,
                    "capture_failure",
                )
                self.assertEqual(
                    publication.failure_reason_code,
                    expected_reason,
                )
                self.assertEqual(
                    publication.crosswalk_decision["trial_status"],
                    "agent_error",
                )

    def test_unissued_candidate_failure_result_is_rejected(self) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-O03"
            and slot["cohort"] == "global_m0_adversarial"
        )
        forged = object.__new__(business_cases_v2.BusinessCaseExecutionFailure)
        for field_name, value in {
            "task_id": "K-O03",
            "case_id": "K-O03-positive",
            "arm": "known_good",
            "channel_mode": "rpc",
            "failure_origin": "candidate",
            "failure_reason_code": "candidate_runtime_error",
            "process_leaf": None,
        }.items():
            object.__setattr__(forged, field_name, value)
        with mock.patch.object(
            business_cases_v2,
            "execute_business_case",
            return_value=forged,
        ):
            with self.assertRaisesRegex(
                v2_lane.TargetMaterializationError,
                "privately issued",
            ):
                v2_lane.execute_business_slot(
                    campaign,
                    slot["slot_id"],
                    run_id="task60-forged-negative",
                )

    @staticmethod
    def _snapshot_error(fault_domain: str) -> evidence.GateEvidenceError:
        error = evidence.GateEvidenceError("controlled strict Snapshot failure")
        error.reason_code = "snapshot_io_failed"
        error.fault_domain = fault_domain
        error.offending_path = "candidate-result.json"
        error.object_kind = "regular"
        return error

    def test_only_source_snapshot_failure_becomes_candidate_negative(self) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-O01"
            and slot["cohort"] == "global_m0_adversarial"
        )
        with mock.patch.object(
            evidence,
            "capture_pending_workspace_snapshot",
            side_effect=self._snapshot_error("source"),
        ):
            publication = v2_lane.execute_business_slot(
                campaign,
                slot["slot_id"],
                run_id="task60-source-snapshot-negative",
            )
        self.assertIsInstance(
            publication,
            v2_lane.NegativeBusinessRunPublication,
        )
        self.assertEqual(publication.outcome_name, "capture_failure")
        self.assertEqual(
            publication.failure_reason_code,
            "workspace_unstable",
        )
        self.assertFalse(publication.crosswalk_decision["replacement_allowed"])

    def test_first_complete_then_second_unsafe_is_candidate_negative(self) -> None:
        campaign = self._campaign(namespace="observe-unsafe")
        self.addCleanup(campaign.close)
        slot = next(
            slot for slot in campaign.slots.values()
            if slot["task_id"] == "K-O01"
            and slot["cohort"] == "global_m0_adversarial"
        )
        original = workspace_observation_v2.observe_workspace
        calls: list[dict[str, object]] = []

        def observe(descriptor: int) -> dict[str, object]:
            if not calls:
                value = original(descriptor)
                calls.append(value)
                return value
            directory = self.base / "unsafe-observation-second"
            directory.mkdir(exist_ok=True)
            target = directory / "target"
            target.write_text("outside", encoding="utf-8")
            link = directory / "candidate-link"
            if not link.exists() and not link.is_symlink():
                os.symlink("target", link)
            unsafe_fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
            try:
                return original(unsafe_fd)
            finally:
                os.close(unsafe_fd)

        with mock.patch.object(
            workspace_observation_v2,
            "observe_workspace",
            side_effect=observe,
        ):
            publication = business_cases_v2.execute_business_case(
                campaign.v2_root,
                task_id="K-O01",
                case_id="K-O01-adversarial",
                arm="known_good",
                run_id="task60-observe-unsafe",
                snapshot_root=self.base / "snapshot-observe-unsafe",
                authority_source=campaign.authority_source,
            )
        self.assertIsInstance(
            publication, business_cases_v2.BusinessCaseCaptureFailure
        )
        self.assertEqual(
            publication.failure_reason_code,
            "workspace_unsafe_object",
        )

    def test_two_complete_observations_with_digest_drift_are_negative(self) -> None:
        campaign = self._campaign(namespace="observe-drift")
        self.addCleanup(campaign.close)
        slot = next(
            slot for slot in campaign.slots.values()
            if slot["task_id"] == "K-O01"
            and slot["cohort"] == "global_m0_adversarial"
        )
        original = workspace_observation_v2.observe_workspace
        calls: list[dict[str, object]] = []

        def observe(descriptor: int) -> dict[str, object]:
            if not calls:
                value = original(descriptor)
                calls.append(value)
                return value
            drifted = json.loads(canonical_bytes(calls[0]))
            drifted["entries"].append(
                {
                    "gid": os.getgid(),
                    "mode": 0o700,
                    "nlink": 1,
                    "object_kind": "directory",
                    "relative_path_bytes_base64": "ZHJpZnQ=",
                    "uid": os.getuid(),
                }
            )
            drifted["entry_count"] += 1
            drifted["maximum_depth"] = max(drifted["maximum_depth"], 1)
            drifted["maximum_path_bytes"] = max(
                drifted["maximum_path_bytes"], 5
            )
            domain = {
                "snapshot_disposition": drifted["snapshot_disposition"],
                "entry_count": drifted["entry_count"],
                "regular_content_byte_count": drifted[
                    "regular_content_byte_count"
                ],
                "entries": drifted["entries"],
            }
            drifted["workspace_observation_sha256"] = digest_value(domain)
            return drifted

        with mock.patch.object(
            workspace_observation_v2,
            "observe_workspace",
            side_effect=observe,
        ):
            publication = business_cases_v2.execute_business_case(
                campaign.v2_root,
                task_id="K-O01",
                case_id="K-O01-adversarial",
                arm="known_good",
                run_id="task60-observe-drift",
                snapshot_root=self.base / "snapshot-observe-drift",
                authority_source=campaign.authority_source,
            )
        self.assertIsInstance(
            publication, business_cases_v2.BusinessCaseCaptureFailure
        )
        self.assertEqual(publication.failure_reason_code, "workspace_unstable")

    def test_two_matching_complete_observations_remain_eligible(self) -> None:
        campaign = self._campaign(namespace="observe-complete")
        self.addCleanup(campaign.close)
        slot = next(
            slot for slot in campaign.slots.values()
            if slot["task_id"] == "K-O01"
            and slot["cohort"] == "global_m0_adversarial"
        )
        original = workspace_observation_v2.observe_workspace
        first: list[dict[str, object]] = []

        def observe(descriptor: int) -> dict[str, object]:
            if not first:
                first.append(original(descriptor))
            return json.loads(canonical_bytes(first[0]))

        with mock.patch.object(
            workspace_observation_v2,
            "observe_workspace",
            side_effect=observe,
        ):
            publication = business_cases_v2.execute_business_case(
                campaign.v2_root,
                task_id="K-O01",
                case_id="K-O01-adversarial",
                arm="known_good",
                run_id="task60-observe-complete",
                snapshot_root=self.base / "snapshot-observe-complete",
                authority_source=campaign.authority_source,
            )
        self.assertIsInstance(publication, business_cases_v2.BusinessCaseResult)

    def test_host_snapshot_failure_remains_infrastructure_error(self) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-O01"
            and slot["cohort"] == "global_m0_adversarial"
        )
        with mock.patch.object(
            evidence,
            "capture_pending_workspace_snapshot",
            side_effect=self._snapshot_error("host"),
        ):
            with self.assertRaises(evidence.GateEvidenceError):
                v2_lane.execute_business_slot(
                    campaign,
                    slot["slot_id"],
                    run_id="task60-host-snapshot-error",
                )
        self.assertTrue(campaign._closed)

    def test_host_candidate_capture_failure_remains_infrastructure_error(
        self,
    ) -> None:
        campaign = self._campaign()
        self.addCleanup(campaign.close)
        slot = next(
            slot
            for slot in campaign.slots.values()
            if slot["task_id"] == "K-C02"
            and slot["cohort"] == "critical_adversarial"
        )
        capture_error = workspace_observation_v2.WorkspaceObservationError(
            "injected Host candidate capture failure"
        )
        with mock.patch.object(
            workspace_observation_v2,
            "capture_candidate_result",
            side_effect=capture_error,
        ):
            with self.assertRaises(
                workspace_observation_v2.WorkspaceObservationError
            ):
                v2_lane.execute_business_slot(
                    campaign,
                    slot["slot_id"],
                    run_id="task60-host-candidate-capture-error",
                )
        self.assertTrue(campaign._closed)
        self.assertEqual(len(campaign.handle._active_leases), 0)


if __name__ == "__main__":
    unittest.main()
