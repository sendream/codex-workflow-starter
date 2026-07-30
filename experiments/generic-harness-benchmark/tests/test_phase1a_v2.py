from __future__ import annotations

import ast
import contextlib
import dataclasses
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
V2_ROOT = ROOT / "calibration" / "v2"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration import formal_namespace  # noqa: E402
from calibration import cli  # noqa: E402
from calibration import independent_oracle_runtime  # noqa: E402
from calibration import instrument_policy_target  # noqa: E402
from calibration import source_binding_v2  # noqa: E402
from calibration import target_live_fs  # noqa: E402
from calibration import v2_lane  # noqa: E402
from calibration import runtime_bundle_v2  # noqa: E402
from calibration import runtime_binding_v2  # noqa: E402
from calibration import revocation  # noqa: E402
from verifier import source_binding_b  # noqa: E402
from shared.canonical import (  # noqa: E402
    canonical_bytes,
    digest_file,
    digest_value,
)


EXPECTED_ROLES = (
    "sandbox_runtime",
    "instrument_policy",
    "trial_evidence",
    "single_fd_transport",
    "workspace_snapshot",
    "attestation_bundle",
    "trial_crosswalk",
    "independent_oracle",
    "generation_closure",
    "critical_mutation_catalog",
)
EXPECTED_AVAILABLE_ROLES = (
    "sandbox_runtime",
    "instrument_policy",
    "trial_evidence",
    "single_fd_transport",
    "workspace_snapshot",
    "attestation_bundle",
    "trial_crosswalk",
    "independent_oracle",
    "generation_closure",
    "critical_mutation_catalog",
)
EXPECTED_BLOCKED_REQUIREMENTS = {}
LIVE_ROLES = (
    "independent_oracle",
    "sandbox_runtime",
    "instrument_policy",
    "workspace_snapshot",
)
PURE_ROLES = tuple(
    role for role in EXPECTED_AVAILABLE_ROLES if role not in LIVE_ROLES
)


def _build_bound_runtime_bundle(
    bundle_root: Path,
    *,
    generation: str,
    implementation_commit: str,
) -> dict[str, object]:
    closure = json.loads(
        (V2_ROOT / "sandbox-runtime-closure.yaml").read_bytes()
    )
    manifest = runtime_bundle_v2.build_runtime_bundle(
        closure,
        bundle_root,
    )
    identity = runtime_bundle_v2.runtime_bundle_identity(manifest)
    binding = runtime_binding_v2.build_runtime_binding(
        suite_generation=generation,
        implementation_commit=implementation_commit,
        runtime_closure_digest=digest_value(closure),
        runtime_bundle_manifest_digest=identity[
            "runtime_bundle_manifest_digest"
        ],
        runtime_bundle_inventory_digest=identity[
            "runtime_bundle_inventory_digest"
        ],
    )
    runtime_binding_v2.write_runtime_binding(bundle_root, binding)
    return manifest


class Phase1AV2MaterializerTests(unittest.TestCase):
    def test_registry_is_exact_partial_and_has_no_mutation_truth(self) -> None:
        self.assertEqual(v2_lane.target_profile_roles(), EXPECTED_ROLES)
        self.assertEqual(
            v2_lane.available_target_profile_roles(),
            EXPECTED_AVAILABLE_ROLES,
        )
        self.assertEqual(
            dict(v2_lane.blocked_target_profile_requirements()),
            EXPECTED_BLOCKED_REQUIREMENTS,
        )
        source = Path(v2_lane.__file__).read_text(encoding="utf-8")
        tree = ast.parse(source)
        imported = {
            alias.name
            for node in ast.walk(tree)
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
        }
        self.assertFalse(
            imported
            & {
                "calibration._formal_closure",
                "calibration._formal_io",
                "calibration._formal_records",
                "calibration.claims",
                "calibration.evaluator_a",
                "calibration.mutations_v2",
            }
        )
        self.assertIn(
            "verifier_b.validate_critical_mutation_catalog_authority",
            source,
        )

    def test_pure_recipes_issue_fresh_context_bound_receipts(self) -> None:
        for role in PURE_ROLES:
            with self.subTest(role=role):
                first_context = v2_lane.materialize_target_profile(
                    V2_ROOT, role
                )
                second_context = v2_lane.materialize_target_profile(
                    V2_ROOT, role
                )
                self.assertIsInstance(
                    first_context, contextlib.AbstractContextManager
                )
                with first_context as first:
                    with second_context as second:
                        self.assertTrue(first.active)
                        self.assertTrue(second.active)
                        self.assertNotEqual(
                            first.context_nonce, second.context_nonce
                        )
                        self.assertEqual(
                            first.canonical_payload_digest,
                            second.canonical_payload_digest,
                        )
                        self.assertTrue(
                            v2_lane.validate_baseline_acceptance(first)
                        )
                        self.assertTrue(
                            v2_lane.validate_baseline_acceptance(first)
                        )
                self.assertFalse(first.active)
                self.assertFalse(second.active)
                with self.assertRaises(v2_lane.TargetMaterializationError):
                    v2_lane.validate_baseline_acceptance(first)

    def test_live_recipes_preserve_exact_held_capability(self) -> None:
        for role in LIVE_ROLES:
            with self.subTest(role=role):
                with v2_lane.materialize_target_profile(
                    V2_ROOT, role
                ) as receipt:
                    self.assertTrue(
                        v2_lane.validate_baseline_acceptance(receipt)
                    )
                    if role == "sandbox_runtime":
                        self.assertIsInstance(
                            receipt,
                            target_live_fs.LiveSandboxTarget,
                        )
                        session, case, execution = (
                            target_live_fs.require_live_sandbox(receipt)
                        )
                        self.assertIs(session._case, case)
                        self.assertIs(receipt._session, session)
                        self.assertIs(receipt._case, case)
                        self.assertIs(receipt._execution, execution)
                    elif role == "instrument_policy":
                        self.assertIsInstance(
                            receipt,
                            instrument_policy_target.HostInstrumentPolicyTarget,
                        )
                        view = (
                            instrument_policy_target
                            .require_instrument_policy_target(receipt)
                        )
                        self.assertNotEqual(
                            view.forbidden_source_digest,
                            view.baseline_result_digest,
                        )
                    elif role == "independent_oracle":
                        self.assertIsInstance(
                            receipt,
                            independent_oracle_runtime
                            .LiveIndependentOracleTarget,
                        )
                        verified = (
                            independent_oracle_runtime
                            .require_live_k_o04_oracle(receipt)
                        )
                        self.assertEqual(verified.task_id, "K-O04")
                        self.assertIs(receipt.session._case.identity, (
                            receipt.execution.case_identity
                        ))
                    else:
                        self.assertIsInstance(
                            receipt,
                            target_live_fs.LiveWorkspaceSnapshotTarget,
                        )
                        session, case, execution, pending = (
                            target_live_fs.require_live_workspace_snapshot(
                                receipt
                            )
                        )
                        self.assertIs(pending._session, session)
                        self.assertIs(pending._case, case)
                        self.assertIs(pending._execution, execution)
                with self.assertRaises(v2_lane.TargetMaterializationError):
                    v2_lane.validate_baseline_acceptance(receipt)

    def test_receipt_has_no_formal_or_export_capability(self) -> None:
        with v2_lane.materialize_target_profile(
            V2_ROOT, "single_fd_transport"
        ) as receipt:
            fields = {item.name for item in dataclasses.fields(receipt)}
            self.assertFalse(
                fields
                & {
                    "formal_root",
                    "handle",
                    "publisher",
                    "run_lease",
                    "attestation_sink",
                }
            )
            with self.assertRaises(Exception):
                formal_namespace.publish_run_artifact(
                    receipt,  # type: ignore[arg-type]
                    receipt,  # type: ignore[arg-type]
                    "target-profile",
                    "run_artifact",
                    receipt.payload,
                )

    def test_blocked_unknown_and_forged_targets_fail_closed(self) -> None:
        for role in EXPECTED_BLOCKED_REQUIREMENTS:
            with self.subTest(role=role):
                with self.assertRaises(v2_lane.TargetMaterializationError):
                    with v2_lane.materialize_target_profile(V2_ROOT, role):
                        self.fail("blocked role issued a receipt")
        with self.assertRaises(v2_lane.TargetMaterializationError):
            with v2_lane.materialize_target_profile(V2_ROOT, "unknown"):
                self.fail("unknown role issued a receipt")
        forged = v2_lane.TargetProfileReceipt(
            target_role="single_fd_transport",
            validator_id="_accept_transport",
            canonical_payload_bytes=b"{}\n",
            canonical_payload_digest="sha256:" + "0" * 64,
            source_digests=(),
            acceptance_receipt_digest="sha256:" + "0" * 64,
            context_nonce="forged",
        )
        with self.assertRaises(v2_lane.TargetMaterializationError):
            v2_lane.validate_baseline_acceptance(forged)

    def test_materialization_preserves_authority_source_bytes(self) -> None:
        sources = tuple(
            path
            for path in sorted(V2_ROOT.rglob("*"))
            if path.is_file()
        )
        before = {path: digest_file(path) for path in sources}
        for role in EXPECTED_AVAILABLE_ROLES:
            with v2_lane.materialize_target_profile(V2_ROOT, role) as receipt:
                self.assertTrue(
                    v2_lane.validate_baseline_acceptance(receipt)
                )
        self.assertEqual(
            {path: digest_file(path) for path in sources},
            before,
        )

    def test_crosswalk_revalidation_uses_bound_source_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            copied_root = Path(temporary) / "v2"
            copied_root.mkdir()
            source = (V2_ROOT / "trial-crosswalk.yaml").read_bytes()
            (copied_root / "trial-crosswalk.yaml").write_bytes(source)
            with v2_lane.materialize_target_profile(
                copied_root, "trial_crosswalk"
            ) as receipt:
                self.assertTrue(
                    v2_lane.validate_baseline_acceptance(receipt)
                )
                payload = receipt.payload
                self.assertEqual(
                    payload["crosswalk_source_hex"],
                    source.hex(),
                )

    def test_assurance_profiles_are_accepted_by_their_pure_validators(
        self,
    ) -> None:
        for role in (
            "trial_evidence",
            "attestation_bundle",
            "generation_closure",
        ):
            with self.subTest(role=role):
                with v2_lane.materialize_target_profile(
                    V2_ROOT, role
                ) as receipt:
                    self.assertIsInstance(
                        receipt,
                        v2_lane.TargetProfileReceipt,
                    )
                    self.assertTrue(
                        v2_lane.validate_baseline_acceptance(receipt)
                    )

    def test_assurance_profile_revalidation_rejects_semantic_drift(
        self,
    ) -> None:
        replacements = {
            "trial_evidence": lambda payload: {
                **payload,
                "role": "status",
            },
            "attestation_bundle": lambda payload: {
                "targets": [
                    {
                        **payload["targets"][0],
                        "actual_boolean": False,
                    },
                    *payload["targets"][1:],
                ]
            },
            "generation_closure": lambda payload: {
                **payload,
                "effective_slot_ids": [],
            },
        }
        for role, replace in replacements.items():
            with self.subTest(role=role):
                with v2_lane.materialize_target_profile(
                    V2_ROOT, role
                ) as receipt:
                    payload = replace(receipt.payload)
                    encoded = canonical_bytes(payload)
                    payload_digest = digest_value(payload)
                    acceptance_digest = digest_value(
                        {
                            "payload_digest": payload_digest,
                            "source_digests": list(
                                receipt.source_digests
                            ),
                            "target_role": receipt.target_role,
                            "validator_id": receipt.validator_id,
                        }
                    )
                    object.__setattr__(
                        receipt,
                        "canonical_payload_bytes",
                        encoded,
                    )
                    object.__setattr__(
                        receipt,
                        "canonical_payload_digest",
                        payload_digest,
                    )
                    object.__setattr__(
                        receipt,
                        "acceptance_receipt_digest",
                        acceptance_digest,
                    )
                    with self.assertRaises(
                        v2_lane.TargetMaterializationError
                    ):
                        v2_lane.validate_baseline_acceptance(receipt)

    def test_live_roles_are_not_projected_into_serialized_payloads(
        self,
    ) -> None:
        for role in LIVE_ROLES:
            with self.subTest(role=role):
                with v2_lane.materialize_target_profile(
                    V2_ROOT, role
                ) as receipt:
                    self.assertNotIsInstance(
                        receipt,
                        v2_lane.TargetProfileReceipt,
                    )
                    self.assertFalse(hasattr(receipt, "payload"))

    def test_generic_sandbox_baseline_rejects_mutation_probe_failure(
        self,
    ) -> None:
        with target_live_fs.hold_live_sandbox_target(
            V2_ROOT,
            probe="background_process",
        ) as receipt:
            with self.assertRaises(v2_lane.TargetMaterializationError):
                v2_lane.validate_baseline_acceptance(receipt)

    def test_live_prerequisite_errors_are_normalized(self) -> None:
        with mock.patch.object(
            instrument_policy_target,
            "hold_instrument_policy_target",
            side_effect=instrument_policy_target.InstrumentTargetError(
                "unavailable"
            ),
        ):
            with self.assertRaisesRegex(
                v2_lane.TargetMaterializationError,
                "live prerequisite is unavailable",
            ):
                with v2_lane.materialize_target_profile(
                    V2_ROOT,
                    "instrument_policy",
                ):
                    self.fail("unavailable live target must not yield")

    def test_attestation_profile_binds_actual_independent_sources(
        self,
    ) -> None:
        evaluator_source = RUNNER_ROOT / "calibration" / "evaluator_a.py"
        verifier_source = RUNNER_ROOT / "verifier" / "verifier_b.py"
        expected = (
            digest_file(evaluator_source),
            digest_file(verifier_source),
        )
        with v2_lane.materialize_target_profile(
            V2_ROOT,
            "attestation_bundle",
        ) as receipt:
            self.assertEqual(receipt.source_digests, expected)
            implementation_target = receipt.payload["targets"][2]
            self.assertEqual(
                implementation_target["evaluator_a_digest"],
                expected[0],
            )
            self.assertEqual(
                implementation_target["verifier_b_digest"],
                expected[1],
            )

            drifted = receipt.payload
            drifted["targets"][2]["evaluator_a_digest"] = (
                "sha256:" + "c" * 64
            )
            encoded = canonical_bytes(drifted)
            payload_digest = digest_value(drifted)
            object.__setattr__(
                receipt,
                "canonical_payload_bytes",
                encoded,
            )
            object.__setattr__(
                receipt,
                "canonical_payload_digest",
                payload_digest,
            )
            object.__setattr__(
                receipt,
                "acceptance_receipt_digest",
                digest_value(
                    {
                        "payload_digest": payload_digest,
                        "source_digests": list(receipt.source_digests),
                        "target_role": receipt.target_role,
                        "validator_id": receipt.validator_id,
                    }
                ),
            )
            with self.assertRaises(v2_lane.TargetMaterializationError):
                v2_lane.validate_baseline_acceptance(receipt)

    def test_catalog_profile_is_bound_to_b_authority_without_results(
        self,
    ) -> None:
        catalog_source = V2_ROOT / "critical-mutations.json"
        assurance_source = (
            RUNNER_ROOT / "verifier" / "assurance_targets_v2.py"
        )
        verifier_source = RUNNER_ROOT / "verifier" / "verifier_b.py"
        expected_sources = (
            digest_file(catalog_source),
            digest_file(assurance_source),
            digest_file(verifier_source),
        )
        with v2_lane.materialize_target_profile(
            V2_ROOT,
            "critical_mutation_catalog",
        ) as receipt:
            self.assertEqual(receipt.source_digests, expected_sources)
            payload = receipt.payload
            self.assertEqual(
                payload["catalog"],
                json.loads(catalog_source.read_bytes()),
            )
            self.assertEqual(
                set(payload),
                {
                    "b_authority_source_digest",
                    "catalog",
                    "catalog_source_digest",
                    "catalog_source_hex",
                    "catalog_validator_source_digest",
                },
            )
            flattened = json.dumps(payload, sort_keys=True)
            for forbidden in (
                '"killed"',
                '"pass"',
                '"status"',
                "39/65",
            ):
                self.assertNotIn(forbidden, flattened)

    def test_catalog_profile_rejects_catalog_or_b_source_drift(
        self,
    ) -> None:
        for mutation in ("catalog", "b_source"):
            with self.subTest(mutation=mutation):
                with v2_lane.materialize_target_profile(
                    V2_ROOT,
                    "critical_mutation_catalog",
                ) as receipt:
                    payload = receipt.payload
                    if mutation == "catalog":
                        payload["catalog"]["mutations"][0][
                            "expected_rejection_code"
                        ] = "forged"
                    else:
                        payload["b_authority_source_digest"] = (
                            "sha256:" + "d" * 64
                        )
                    encoded = canonical_bytes(payload)
                    payload_digest = digest_value(payload)
                    object.__setattr__(
                        receipt,
                        "canonical_payload_bytes",
                        encoded,
                    )
                    object.__setattr__(
                        receipt,
                        "canonical_payload_digest",
                        payload_digest,
                    )
                    object.__setattr__(
                        receipt,
                        "acceptance_receipt_digest",
                        digest_value(
                            {
                                "payload_digest": payload_digest,
                                "source_digests": list(
                                    receipt.source_digests
                                ),
                                "target_role": receipt.target_role,
                                "validator_id": receipt.validator_id,
                            }
                        ),
                    )
                    with self.assertRaises(
                        v2_lane.TargetMaterializationError
                    ):
                        v2_lane.validate_baseline_acceptance(receipt)


class Phase1AV2OrchestrationTests(unittest.TestCase):
    def test_authority_freeze_includes_complete_successor_chain(
        self,
    ) -> None:
        implementation_commit = subprocess.check_output(
            ("git", "rev-parse", "HEAD"),
            cwd=ROOT.parents[1],
            text=True,
        ).strip()
        observed = source_binding_v2.ObservedSourceBinding(
            head_commit=implementation_commit,
            implementation_tree_digest=digest_value(
                {"implementation": "test"}
            ),
            tracked_paths=("tracked/test.py",),
            unrelated_untracked_paths=(),
        )
        with tempfile.TemporaryDirectory() as temporary:
            bundle_root = Path(temporary) / "runtime-bundle"
            manifest = _build_bound_runtime_bundle(
                bundle_root,
                generation="ghb-calibration-v2-g9",
                implementation_commit=implementation_commit,
            )
            with mock.patch.object(
                source_binding_v2,
                "observe_benchmark_source_binding",
                return_value=observed,
            ), mock.patch.object(
                source_binding_b,
                "verify_policy_source_binding",
                return_value={
                    "head_commit": observed.head_commit,
                    "implementation_tree_digest": (
                        observed.implementation_tree_digest
                    ),
                    "tracked_paths": list(observed.tracked_paths),
                    "unrelated_untracked_paths": [],
                },
            ):
                authorities = v2_lane._freeze_phase1a_authorities(
                    V2_ROOT,
                    runtime_bundle_root=bundle_root,
                    runtime_bundle_identity=(
                        runtime_bundle_v2.runtime_bundle_identity(manifest)
                    ),
                )
        frozen = {
            artifact.role: json.loads(artifact.canonical_bytes)
            for artifact in authorities.verifier_inputs.artifacts
        }

        expected_revocations = revocation.project_revocation_authority(
            ROOT,
            active_generation="ghb-calibration-v2-g9",
        )
        self.assertEqual(
            frozen["generation_revocation_registry"],
            expected_revocations,
        )
        for row in frozen["generation_revocation_registry"]["records"]:
            self.assertEqual(
                set(row),
                {
                    "evidence_commit",
                    "issuer_identity",
                    "reason_codes",
                    "record_type",
                    "replacement_generation",
                    "revoked_generation",
                    "status",
                },
            )
        self.assertEqual(
            frozen["generation_revocation_registry"]["active_generation"],
            "ghb-calibration-v2-g9",
        )
        self.assertRegex(
            authorities.suite_build.manifest.runtime_bundle_binding_digest,
            r"^sha256:[0-9a-f]{64}$",
        )

    def test_public_lane_rejects_stale_or_wrong_commit_runtime_binding(
        self,
    ) -> None:
        implementation_commit = "b" * 40
        observed = source_binding_v2.ObservedSourceBinding(
            head_commit=implementation_commit,
            implementation_tree_digest=digest_value(
                {"implementation": "test"}
            ),
            tracked_paths=("tracked/test.py",),
            unrelated_untracked_paths=(),
        )
        for mutation, generation, commit, message in (
            (
                "stale_generation",
                "ghb-calibration-v2-g8",
                implementation_commit,
                "generation mismatch",
            ),
            (
                "wrong_commit",
                "ghb-calibration-v2-g9",
                "c" * 40,
                "implementation commit mismatch",
            ),
        ):
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                bundle_root = root / "runtime-bundle"
                _build_bound_runtime_bundle(
                    bundle_root,
                    generation=generation,
                    implementation_commit=commit,
                )
                with mock.patch.object(
                    source_binding_v2,
                    "observe_benchmark_source_binding",
                    return_value=observed,
                ), mock.patch.object(
                    source_binding_b,
                    "verify_policy_source_binding",
                    return_value={
                        "head_commit": observed.head_commit,
                        "implementation_tree_digest": (
                            observed.implementation_tree_digest
                        ),
                        "tracked_paths": list(observed.tracked_paths),
                        "unrelated_untracked_paths": [],
                    },
                ):
                    with self.assertRaisesRegex(
                        runtime_binding_v2.RuntimeBindingError,
                        message,
                    ):
                        v2_lane.run_phase1a_v2(
                            V2_ROOT,
                            state_root=root / "state",
                            report_root=root / "reports",
                            runtime_bundle_root=bundle_root,
                        )

    def test_cli_routes_run_and_read_only_verify_v2_commands(self) -> None:
        expected = {
            "attestation_allowed": False,
            "phase1b_readiness": "blocked",
        }
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for command, function_name in (
                ("phase1a-v2", "run_phase1a_v2"),
                ("verify-phase1a-v2", "verify_phase1a_v2"),
            ):
                with self.subTest(command=command):
                    state_root = root / f"{command}-state"
                    report_root = root / f"{command}-reports"
                    runtime_bundle_root = root / "runtime-bundle"
                    with mock.patch.object(
                        v2_lane,
                        function_name,
                        return_value=expected,
                    ) as invoked:
                        output = io.StringIO()
                        with contextlib.redirect_stdout(output):
                            rc = cli.main(
                                [
                                    command,
                                    "--source-root",
                                    str(ROOT),
                                    "--state-root",
                                    str(state_root),
                                    "--report-root",
                                    str(report_root),
                                    "--runtime-bundle-root",
                                    str(runtime_bundle_root),
                                ]
                            )
                    self.assertEqual(rc, 0)
                    self.assertEqual(json.loads(output.getvalue()), expected)
                    invoked.assert_called_once_with(
                        V2_ROOT,
                        state_root=state_root,
                        report_root=report_root,
                        runtime_bundle_root=runtime_bundle_root,
                    )

    def test_cli_requires_runtime_bundle_root_for_both_v2_commands(
        self,
    ) -> None:
        for command in ("phase1a-v2", "verify-phase1a-v2"):
            with self.subTest(command=command):
                with self.assertRaises(SystemExit) as raised:
                    cli._parser().parse_args(
                        [
                            command,
                            "--source-root",
                            str(ROOT),
                            "--state-root",
                            "/tmp/state",
                            "--report-root",
                            "/tmp/reports",
                        ]
                    )
                self.assertEqual(raised.exception.code, 2)

    def test_zero_model_lane_emits_only_bounded_blocked_report(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state_root = root / "state"
            report_root = root / "reports"
            runtime_bundle_root = root / "runtime-bundle"
            source_binding = (
                source_binding_v2.observe_benchmark_source_binding(
                    ROOT.parents[1],
                    ROOT,
                )
            )
            _build_bound_runtime_bundle(
                runtime_bundle_root,
                generation="ghb-calibration-v2-g9",
                implementation_commit=source_binding.head_commit,
            )
            report = v2_lane.run_phase1a_v2(
                V2_ROOT,
                state_root=state_root,
                report_root=report_root,
                runtime_bundle_root=runtime_bundle_root,
            )
            report_path = report_root / "phase1a-hardening-report.json"
            self.assertTrue(report_path.is_file())
            self.assertFalse(
                (state_root / "phase1a-hardening-report.json").exists()
            )
            rebuilt = v2_lane.verify_phase1a_v2(
                V2_ROOT,
                state_root=state_root,
                report_root=report_root,
                runtime_bundle_root=runtime_bundle_root,
            )
            self.assertEqual(rebuilt, report)

        self.assertEqual(report["generated_episode_count"], 40)
        self.assertEqual(report["generated_logical_slot_count"], 40)
        self.assertEqual(report["critical_adversarial_slot_count"], 32)
        self.assertEqual(report["critical_mutation_slot_count"], 50)
        self.assertEqual(report["critical_mutation_vector_count"], 82)
        self.assertEqual(report["total_logical_slot_count"], 122)
        self.assertEqual(report["unmapped_completed_run_count"], 0)
        self.assertEqual(report["effective_run_per_slot"], "exactly_one")
        self.assertEqual(report["model_call_count"], 0)
        self.assertEqual(report["generation"], "ghb-calibration-v2-g9")
        self.assertEqual(
            report["benchmark_head_commit"],
            source_binding.head_commit,
        )
        self.assertRegex(
            report["source_binding_digest"],
            r"^sha256:[0-9a-f]{64}$",
        )
        self.assertEqual(report["critical_oracle_i1_conformance"], "pass")
        self.assertEqual(
            report["critical_oracle_i2_review"],
            "pending_external_oracle_review",
        )
        self.assertFalse(report["m0_independent_established"])
        self.assertFalse(report["attestation_allowed"])
        self.assertEqual(report["phase1b_readiness"], "blocked")
        self.assertEqual(
            report["phase1b_blockers"],
            [
                "pending_external_oracle_review",
                "m0_independent_not_established",
                "user_authorization_required",
            ],
        )
        self.assertNotIn("phase1b_eligible", report)
        self.assertNotIn("ghb-calibration-v1", json.dumps(report))

    def test_report_is_not_published_when_campaign_close_fails(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report_root = Path(temporary) / "reports"

            class CloseFailure:
                def close(self) -> None:
                    raise OSError("injected close failure")

            with self.assertRaisesRegex(OSError, "injected close failure"):
                v2_lane._finalize_phase1a_report(
                    CloseFailure(),
                    report_root,
                    {"phase1b_readiness": "blocked"},
                )
            self.assertFalse(
                (report_root / "phase1a-hardening-report.json").exists()
            )

    def test_report_publication_failure_leaves_no_partial_final_file(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            report_root = Path(temporary) / "reports"
            with mock.patch.object(
                v2_lane.os,
                "replace",
                side_effect=OSError("injected rename failure"),
            ):
                with self.assertRaises(v2_lane.TargetMaterializationError):
                    v2_lane._write_bounded_report(
                        report_root,
                        {"phase1b_readiness": "blocked"},
                    )
            self.assertFalse(
                (report_root / "phase1a-hardening-report.json").exists()
            )
            self.assertEqual(tuple(report_root.glob("*.tmp")), ())


if __name__ == "__main__":
    unittest.main()
