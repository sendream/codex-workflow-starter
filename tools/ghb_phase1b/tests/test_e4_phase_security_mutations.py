from __future__ import annotations

import copy
import importlib
import os
import tempfile
import unittest
from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable
from unittest import mock

from tools.ghb_phase1b import (
    authorization,
    coordinator,
    execution_ledger,
    live_boundary,
    materials,
)
from tools.ghb_phase1b.authorization import dormant_e4_packet_self_digest
from tools.ghb_phase1b.decision_contract import decision_contract_self_digest
from tools.ghb_phase1b.egress_receipt import (
    EGRESS_RECEIPT_V3_RECORD_TYPE,
    EgressAttemptBindingV3,
    EgressReceiptError,
    egress_receipt_self_digest,
    validate_egress_receipt_v3,
)
from tools.ghb_phase1b.live_boundary import (
    LiveBoundaryError,
    authorize_live_run,
    validate_dormant_e4_boundary,
)
from tools.ghb_phase1b.manifest import dormant_e4_manifest_self_digest
from tools.ghb_phase1b.operator_risk_acceptance import (
    operator_risk_acceptance_self_digest,
)
from tools.ghb_phase1b.tests.test_authorization_packet import (
    DORMANT_E4_VERIFICATION_TIME,
    _canonical_digest,
    _dormant_packet_case,
)
from tools.ghb_phase1b.tests.test_egress_receipt_v3 import _counters, _limits as receipt_limits
from tools.ghb_phase1b.tests.test_readiness_manifest import (
    _manifest as historical_readiness_manifest,
)
from tools.ghb_phase1b.tests.test_route_readiness import (
    _historical_e3_readiness,
)
from tools.ghb_phase1b.tests.test_formal_hard_deny import (
    coordinator_manifest,
    formal_packet,
    formal_permit,
)
from tools.ghb_phase1b.external_execution_lock import ExternalExecutionLockError
from tools.ghb_phase1b.trial_evidence import (
    TrialEvidenceError,
    allocate_trial_evidence_root,
)


E3 = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
E4 = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"


class _BehaviorString(str):
    def __new__(cls, value: str):
        result = super().__new__(cls, value)
        result.callback_count = 0
        return result

    def __eq__(self, other: object) -> bool:
        self.callback_count += 1
        return super().__eq__(other)

    def __ne__(self, other: object) -> bool:
        self.callback_count += 1
        return super().__ne__(other)

    def __hash__(self) -> int:
        self.callback_count += 1
        return super().__hash__()


def _resign_packet(packet: dict[str, object]) -> str:
    packet["authorization_scope_digest"] = authorization.dormant_e4_authorization_scope_digest(
        packet
    )
    packet["self_digest"] = dormant_e4_packet_self_digest(packet)
    return str(packet["authorization_scope_digest"])


def _resign_manifest(manifest: dict[str, object]) -> None:
    manifest["self_digest"] = dormant_e4_manifest_self_digest(manifest)


def _receipt_binding() -> EgressAttemptBindingV3:
    return EgressAttemptBindingV3(
        experiment_generation=E4,
        authorization_id="screen-authorization",
        authorization_scope_digest="sha256:" + "a" * 64,
        single_use_nonce_digest="sha256:" + "b" * 64,
        boundary_digest="sha256:" + "c" * 64,
        auth_route_contract_digest="sha256:" + "d" * 64,
        authorization_phase="screen",
        trial_id_digest="sha256:" + "e" * 64,
        call_index=1,
        schedule_digest="sha256:" + "f" * 64,
        ledger_attempt_ordinal=7,
        evidence_root_digest="sha256:" + "1" * 64,
    )


def _receipt(binding: EgressAttemptBindingV3) -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": EGRESS_RECEIPT_V3_RECORD_TYPE,
        "schema_version": 3,
        "guard_id": "stage-d-chatgpt-egress-guard-v2",
        "guard_instance_id": "sha256:" + "2" * 64,
        "experiment_generation": binding.experiment_generation,
        "authorization_id": binding.authorization_id,
        "authorization_scope_digest": binding.authorization_scope_digest,
        "single_use_nonce_digest": binding.single_use_nonce_digest,
        "boundary_digest": binding.boundary_digest,
        "auth_route_contract_digest": binding.auth_route_contract_digest,
        "authorization_phase": binding.authorization_phase,
        "trial_id_digest": binding.trial_id_digest,
        "call_index": binding.call_index,
        "schedule_digest": binding.schedule_digest,
        "ledger_attempt_ordinal": binding.ledger_attempt_ordinal,
        "evidence_root_digest": binding.evidence_root_digest,
        "policy_digest": "sha256:" + "3" * 64,
        "state": "closed",
        "limits": receipt_limits(),
        "counters": _counters(),
        "self_digest": "",
    }
    value["self_digest"] = egress_receipt_self_digest(value)
    return value


class E4PhaseSecurityMutationTests(unittest.TestCase):
    _SIDE_EFFECT_TARGETS = (
        "tools.ghb_phase1b.authorization.issue_authorization_packet",
        "tools.ghb_phase1b.live_boundary.consume_live_permit",
        "tools.ghb_phase1b.execution_ledger.reserve_attempt",
        "tools.ghb_phase1b.adapter.AuthorizedCommandAdapter",
        "subprocess.Popen",
        "tools.ghb_phase1b.codex_bridge.run_codex_bridge",
    )
    _OUTBOUND_TARGETS = (
        "tools.ghb_phase1b.authorization.issue_authorization_packet",
        "tools.ghb_phase1b.live_boundary.consume_live_permit",
        "tools.ghb_phase1b.adapter.AuthorizedCommandAdapter",
        "subprocess.Popen",
        "tools.ghb_phase1b.codex_bridge.run_codex_bridge",
    )

    def _assert_boundary_mutation_denied(
        self,
        *,
        packet: dict[str, object],
        context: dict[str, object],
        expected_scope: str,
    ) -> None:
        with ExitStack() as stack:
            spies = [stack.enter_context(mock.patch(target)) for target in self._SIDE_EFFECT_TARGETS]
            with self.assertRaisesRegex(
                LiveBoundaryError, "^dormant e4 phase packet is invalid$"
            ) as captured:
                validate_dormant_e4_boundary(
                    authorization_packet=packet,
                    validation_context=context,
                    expected_authorization_scope_digest=expected_scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )
        self.assertEqual(captured.exception.failure_code, "authorization_invalid")
        self.assertTrue(all(spy.call_count == 0 for spy in spies))

    def test_receipt_v3_rejects_behavior_scalars_before_callbacks_or_equality(self) -> None:
        binding = _receipt_binding()
        receipt = _receipt(binding)
        for field in (
            "record_type",
            "guard_id",
            "experiment_generation",
            "authorization_id",
            "authorization_phase",
            "trial_id_digest",
            "schedule_digest",
            "evidence_root_digest",
            "state",
        ):
            candidate = copy.deepcopy(receipt)
            hostile = _BehaviorString(str(candidate[field]))
            candidate[field] = hostile
            with ExitStack() as stack:
                spies = [stack.enter_context(mock.patch(target)) for target in self._SIDE_EFFECT_TARGETS]
                with self.subTest(field=field), self.assertRaises(EgressReceiptError):
                    validate_egress_receipt_v3(
                        candidate,
                        expected_binding=binding,
                        expected_policy_digest="sha256:" + "3" * 64,
                        expected_limits=receipt_limits(),
                    )
            self.assertTrue(all(spy.call_count == 0 for spy in spies))
            self.assertEqual(hostile.callback_count, 0)

    def test_receipt_v3_binding_rejects_behavior_identity_before_callbacks(self) -> None:
        for field, baseline in (
            ("experiment_generation", E4),
            ("authorization_phase", "screen"),
        ):
            hostile = _BehaviorString(baseline)
            kwargs = {
                "experiment_generation": E4,
                "authorization_id": "screen-authorization",
                "authorization_scope_digest": "sha256:" + "a" * 64,
                "single_use_nonce_digest": "sha256:" + "b" * 64,
                "boundary_digest": "sha256:" + "c" * 64,
                "auth_route_contract_digest": "sha256:" + "d" * 64,
                "authorization_phase": "screen",
                "trial_id_digest": "sha256:" + "e" * 64,
                "call_index": 1,
                "schedule_digest": "sha256:" + "f" * 64,
                "ledger_attempt_ordinal": 1,
                "evidence_root_digest": "sha256:" + "1" * 64,
            }
            kwargs[field] = hostile
            with ExitStack() as stack:
                spies = [stack.enter_context(mock.patch(target)) for target in self._SIDE_EFFECT_TARGETS]
                with self.subTest(field=field), self.assertRaises(EgressReceiptError):
                    EgressAttemptBindingV3(**kwargs)
            self.assertTrue(all(spy.call_count == 0 for spy in spies))
            self.assertEqual(hostile.callback_count, 0)

    def test_trial_root_receipt_and_type_mutations_name_the_exact_closed_branch(self) -> None:
        binding = _receipt_binding()
        receipt = _receipt(binding)
        mutations = (
            ("trial_id_digest", "sha256:" + "4" * 64, "Receipt v3 trial id digest drifted"),
            ("call_index", 2, "Receipt v3 call index drifted"),
            ("call_index", True, "Receipt v3 call index drifted"),
            ("schedule_digest", "sha256:" + "5" * 64, "Receipt v3 schedule digest drifted"),
            ("ledger_attempt_ordinal", 8, "Receipt v3 ledger attempt ordinal drifted"),
            ("evidence_root_digest", "sha256:" + "6" * 64, "Receipt v3 evidence root digest drifted"),
        )
        for field, replacement, message in mutations:
            candidate = copy.deepcopy(receipt)
            candidate[field] = replacement
            candidate["self_digest"] = egress_receipt_self_digest(candidate)
            with ExitStack() as stack:
                spies = [stack.enter_context(mock.patch(target)) for target in self._SIDE_EFFECT_TARGETS]
                with self.subTest(field=field, replacement=replacement), self.assertRaisesRegex(
                    EgressReceiptError, f"^{message}$"
                ):
                    validate_egress_receipt_v3(
                        candidate,
                        expected_binding=binding,
                        expected_policy_digest="sha256:" + "3" * 64,
                        expected_limits=receipt_limits(),
                    )
            self.assertTrue(all(spy.call_count == 0 for spy in spies))

    def test_cross_layer_resigned_mutation_matrix_fails_before_all_side_effects(self) -> None:
        def case() -> tuple[dict[str, object], dict[str, object], str]:
            packet, context, scope = _dormant_packet_case("screen")
            return copy.deepcopy(packet), copy.deepcopy(context), scope

        cases: list[
            tuple[
                str,
                Callable[[dict[str, object], dict[str, object]], str],
            ]
        ] = []

        def generation(packet, context):
            packet["experiment_generation"] = E3
            return _resign_packet(packet)

        cases.append(("generation/e3-live-injection", generation))

        def route(packet, context):
            route_value = context["route_contract"]
            route_value["connect_host"] = "auth.chatgpt.com"
            from tools.ghb_phase1b.auth_route import auth_route_contract_digest
            route_value["self_digest"] = auth_route_contract_digest(route_value)
            return str(packet["authorization_scope_digest"])

        cases.append(("route", route))

        for field, label in (
            ("source_digest", "source"),
            ("runtime_digest", "runtime"),
            ("host_evidence_digest", "host"),
            ("authority_attestation_digest", "Authority"),
        ):
            def mutate_manifest(packet, context, field=field):
                manifest = context["manifest"]
                manifest[field] = "sha256:" + "0" * 64
                _resign_manifest(manifest)
                packet["manifest_digest"] = manifest["self_digest"]
                return _resign_packet(packet)
            cases.append((label, mutate_manifest))

        for field, replacement, label in (
            ("collector_identity_digest", "sha256:" + "7" * 64, "risk-identity"),
            ("collection_method", "attacker-method", "risk-method"),
            ("not_after_utc", "2026-08-09T00:01:30Z", "risk-time"),
            ("raw_nonsecret_artifact_digest", "sha256:" + "7" * 64, "risk-artifact"),
        ):
            def mutate_risk(packet, context, field=field, replacement=replacement):
                risk = context["operator_risk_acceptance"]
                risk[field] = replacement
                risk["self_digest"] = operator_risk_acceptance_self_digest(risk)
                packet["operator_risk_acceptance_digest"] = risk["self_digest"]
                packet["model_digest"] = risk["self_digest"]
                return _resign_packet(packet)
            cases.append((label, mutate_risk))

        def review(packet, context):
            risk_review = context["operator_risk_review"]
            risk_review["independence"] = False
            risk_review["self_digest"] = _canonical_digest(
                {key: value for key, value in risk_review.items() if key != "self_digest"}
            )
            risk = context["operator_risk_acceptance"]
            risk["review_record_digest"] = risk_review["self_digest"]
            risk["predecessor_review_digest"] = risk_review["self_digest"]
            risk["self_digest"] = operator_risk_acceptance_self_digest(risk)
            packet["operator_risk_review_digest"] = risk_review["self_digest"]
            packet["operator_risk_acceptance_digest"] = risk["self_digest"]
            packet["model_digest"] = risk["self_digest"]
            return _resign_packet(packet)

        cases.append(("risk-review", review))

        def predecessor(packet, context):
            receipt = context["predecessor"]
            receipt["authorization_id"] = "cross-permit-canary"
            receipt["receipt_digest"] = _canonical_digest(
                {key: value for key, value in receipt.items() if key != "receipt_digest"}
            )
            return str(packet["authorization_scope_digest"])

        cases.append(("predecessor/cross-permit", predecessor))

        def schedule(packet, context):
            packet["schedule_digest"] = "sha256:" + "0" * 64
            return _resign_packet(packet)

        cases.append(("schedule", schedule))

        for field, replacement, label in (
            ("approved_oracle_inputs", [{"input_class": "candidate-output", "digest": "sha256:" + "0" * 64}], "arm-oracle-inputs"),
            ("excluded_input_classes", ["hidden-answers", "post-treatment-facts"], "arm-exclusions"),
            ("threshold_digest", "sha256:" + "0" * 64, "arm-threshold"),
        ):
            def mutate_decision(packet, context, field=field, replacement=replacement):
                contract = context["schedule"]["slots"][0]["decision_contract"]
                contract[field] = copy.deepcopy(replacement)
                contract["self_digest"] = decision_contract_self_digest(contract)
                return str(packet["authorization_scope_digest"])
            cases.append((label, mutate_decision))

        def trial(packet, context):
            context["schedule"]["slots"][0]["slot_id"] += "-adaptive"
            return str(packet["authorization_scope_digest"])

        cases.append(("trial/schedule-slot", trial))

        def ledger_header(packet, context):
            header = context["ledger_header"]
            header["phase_model_call_cap"] = 41
            header["self_digest"] = _canonical_digest(
                {key: value for key, value in header.items() if key != "self_digest"}
            )
            manifest = context["manifest"]
            manifest["ledger_header_digest"] = header["self_digest"]
            _resign_manifest(manifest)
            packet["ledger_header_digest"] = header["self_digest"]
            packet["manifest_digest"] = manifest["self_digest"]
            return _resign_packet(packet)

        cases.append(("ledger/cap", ledger_header))

        def packet_cap(packet, context):
            packet["call_cap"] = 41
            return _resign_packet(packet)

        cases.append(("packet-cap", packet_cap))

        def nonce(packet, context):
            context["replay_registry"] = [{
                "authorization_phase": "canary",
                "single_use_nonce_digest": packet["single_use_nonce_digest"],
            }]
            packet["replay_registry_digest"] = _canonical_digest(context["replay_registry"])
            return _resign_packet(packet)

        cases.append(("nonce/cross-phase-replay", nonce))

        for label, mutate in cases:
            packet, context, _scope = case()
            expected_scope = mutate(packet, context)
            with self.subTest(mutation=label):
                self._assert_boundary_mutation_denied(
                    packet=packet, context=context, expected_scope=expected_scope
                )

    def test_readiness_v2_is_historical_only_and_never_reaches_live_side_effects(self) -> None:
        packet, context, scope = _dormant_packet_case("screen")
        from tools.ghb_phase1b.readiness_manifest import (
            ReadinessManifestError,
            validate_dormant_e4_readiness_bundle,
        )
        with ExitStack() as stack:
            spies = [stack.enter_context(mock.patch(target)) for target in self._SIDE_EFFECT_TARGETS]
            with self.assertRaises(ReadinessManifestError):
                validate_dormant_e4_readiness_bundle(
                    route_readiness=_historical_e3_readiness(),
                    readiness_manifest=historical_readiness_manifest(),
                    authorization_packet=packet,
                    validation_context=context,
                    expected_authorization_scope_digest=scope,
                    verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
                )
        self.assertTrue(all(spy.call_count == 0 for spy in spies))

    def test_global_lock_denies_e3_e4_at_every_public_capability_seam(self) -> None:
        for generation in (E3, E4):
            packet = {"experiment_generation": generation}
            operations = (
                (
                    "issuer",
                    lambda: authorization.issue_authorization_packet(packet),
                    ("tools.ghb_phase1b.authorization.validate_authorization_packet",),
                ),
                (
                    "coordinator",
                    lambda: coordinator.run_authorized_screen(
                        manifest={},
                        review={},
                        authorization_packet=packet,
                        frozen=None,  # type: ignore[arg-type]
                        source_root=Path.cwd(),
                        adapter_argv=(),
                        output_root=Path("/tmp/never-created"),
                        projection_factory=lambda *_args: b"unused",
                        evaluation_factory=lambda *_args: None,  # type: ignore[arg-type]
                    ),
                    (
                        "tools.ghb_phase1b.coordinator.authorize_live_run",
                        "tools.ghb_phase1b.coordinator.reserve_attempt",
                    ),
                ),
                (
                    "live-boundary",
                    lambda: authorize_live_run(
                        manifest={},
                        authorization_packet=packet,
                        review={},
                        frozen=None,  # type: ignore[arg-type]
                        source_root=Path.cwd(),
                        adapter_argv=(),
                    ),
                    (
                        "tools.ghb_phase1b.live_boundary.validate_manifest",
                        "tools.ghb_phase1b.live_boundary.validate_live_boundary",
                    ),
                ),
            )
            for seam, operation, local_targets in operations:
                with ExitStack() as stack:
                    local_spies = [stack.enter_context(mock.patch(target)) for target in local_targets]
                    outbound_targets = tuple(
                        target
                        for target in self._SIDE_EFFECT_TARGETS
                        if not (
                            seam == "issuer"
                            and target
                            == "tools.ghb_phase1b.authorization.issue_authorization_packet"
                        )
                    )
                    outbound_spies = [stack.enter_context(mock.patch(target)) for target in outbound_targets]
                    with self.subTest(generation=generation, seam=seam), self.assertRaisesRegex(
                        ExternalExecutionLockError, "^generation-execution-locked$"
                    ):
                        operation()
                self.assertTrue(all(spy.call_count == 0 for spy in (*local_spies, *outbound_spies)))

        hostile = _BehaviorString(E4)
        behavior_packet = {"experiment_generation": hostile}
        with mock.patch(
            "tools.ghb_phase1b.authorization.validate_authorization_packet"
        ) as validation_spy, self.assertRaisesRegex(
            ExternalExecutionLockError, "^generation-execution-locked$"
        ):
            authorization.issue_authorization_packet(behavior_packet)
        validation_spy.assert_not_called()
        self.assertEqual(hostile.callback_count, 0)

    def test_trial_root_allocator_rejects_reuse_and_index_gap_before_outbound(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw)
            first = allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="mutation-run",
                call_index=1,
                trial_id="trial-one",
            )
            attacks = (
                (2, "trial-one", "^evidence trial id was reused$"),
                (3, "trial-three", "^evidence call index is not contiguous$"),
            )
            for call_index, trial_id, branch in attacks:
                with ExitStack() as stack:
                    spies = [stack.enter_context(mock.patch(target)) for target in self._SIDE_EFFECT_TARGETS]
                    with self.subTest(call_index=call_index, trial_id=trial_id), self.assertRaisesRegex(
                        TrialEvidenceError, branch
                    ):
                        allocate_trial_evidence_root(
                            generation_root=generation_root,
                            authorization_phase="screen",
                            run_id="mutation-run",
                            call_index=call_index,
                            trial_id=trial_id,
                        )
                self.assertTrue(all(spy.call_count == 0 for spy in spies))
            self.assertTrue(first.root.is_dir())

    def test_ledger_cross_permit_restart_crash_replacement_caps_and_close(self) -> None:
        digest_a = "sha256:" + "a" * 64
        digest_b = "sha256:" + "b" * 64

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            ledger_root = root / "cross-permit"
            ledger_root.mkdir(mode=0o700)
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=("slot-001", "slot-002"),
                schedule_digest=digest_a,
                permit_digest=digest_b,
                generation_call_count_before_phase=1,
            )
            execution_ledger.open_execution_phase(
                root=ledger_root, experiment_generation=E4, authorization_phase="screen"
            )
            execution_ledger.reserve_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=digest_b,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            for label, kwargs, branch in (
                (
                    "cross-permit",
                    {"slot_id": "slot-002", "permit_digest": digest_a, "evidence_root_digest": "sha256:" + "2" * 64},
                    "^execution ledger permit drifted$",
                ),
                (
                    "root-reuse",
                    {"slot_id": "slot-002", "permit_digest": digest_b, "evidence_root_digest": "sha256:" + "1" * 64},
                    "^execution ledger evidence root was reused$",
                ),
            ):
                with ExitStack() as stack:
                    spies = [stack.enter_context(mock.patch(target)) for target in self._OUTBOUND_TARGETS]
                    with self.subTest(label=label), self.assertRaisesRegex(
                        execution_ledger.ExecutionLedgerError, branch
                    ):
                        execution_ledger.reserve_attempt(
                            root=ledger_root,
                            experiment_generation=E4,
                            authorization_phase="screen",
                            **kwargs,
                        )
                self.assertTrue(all(spy.call_count == 0 for spy in spies))

        with tempfile.TemporaryDirectory() as raw:
            ledger_root = Path(raw)
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=("slot-001",),
                schedule_digest=digest_a,
                permit_digest=digest_b,
                generation_call_count_before_phase=1,
            )
            execution_ledger.open_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            execution_ledger.reserve_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=digest_b,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            execution_ledger.commit_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=1,
                outcome="infrastructure_failure",
                invocation_started=False,
                popen_attempted=False,
                failure_stage="pre-popen",
                proof_digest="sha256:" + "2" * 64,
                receipt_digest=None,
                diagnostic_digest="sha256:" + "3" * 64,
            )
            execution_ledger.reserve_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=digest_b,
                evidence_root_digest="sha256:" + "4" * 64,
                replacement_of=1,
            )
            execution_ledger.commit_attempt(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=2,
                outcome="infrastructure_failure",
                invocation_started=False,
                popen_attempted=False,
                failure_stage="pre-popen",
                proof_digest="sha256:" + "5" * 64,
                receipt_digest=None,
                diagnostic_digest="sha256:" + "6" * 64,
            )
            replacement_state = execution_ledger.load_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(replacement_state["attempt_record_count"], 2)
            self.assertEqual(replacement_state["conservative_model_call_count"], 0)
            for label, replacement_of in (("third-attempt", None), ("second-replacement", 1)):
                with self.subTest(label=label), self.assertRaisesRegex(
                    execution_ledger.ExecutionLedgerError,
                    "^execution ledger per-slot attempt cap exhausted$",
                ):
                    execution_ledger.reserve_attempt(
                        root=ledger_root,
                        experiment_generation=E4,
                        authorization_phase="screen",
                        slot_id="slot-001",
                        permit_digest=digest_b,
                        evidence_root_digest="sha256:" + ("7" if replacement_of is None else "8") * 64,
                        replacement_of=replacement_of,
                    )
            execution_ledger.close_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            restarted = importlib.reload(execution_ledger)
            with self.assertRaisesRegex(
                restarted.ExecutionLedgerError, "^execution phase cannot be opened$"
            ):
                restarted.open_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            with self.assertRaisesRegex(
                restarted.ExecutionLedgerError,
                "^execution ledger namespace already exists$",
            ):
                restarted.create_execution_ledger(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    schedule_slots=("slot-001",),
                    schedule_digest=digest_a,
                    permit_digest=digest_a,
                    generation_call_count_before_phase=1,
                )

        slots = tuple(f"slot-{index:03d}" for index in range(1, 42))
        with tempfile.TemporaryDirectory() as raw:
            ledger_root = Path(raw)
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=slots,
                schedule_digest=digest_a,
                permit_digest=digest_b,
                generation_call_count_before_phase=1,
            )
            execution_ledger.open_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            for index in range(1, 41):
                reserved = execution_ledger.reserve_attempt(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id=f"slot-{index:03d}",
                    permit_digest=digest_b,
                    evidence_root_digest="sha256:" + f"{index:064x}",
                )
                execution_ledger.mark_invocation_started(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=reserved["attempt_ordinal"],
                )
                execution_ledger.commit_attempt(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=reserved["attempt_ordinal"],
                    outcome="success",
                    invocation_started=True,
                    popen_attempted=True,
                    failure_stage=None,
                    proof_digest=None,
                    receipt_digest=digest_a,
                    diagnostic_digest=digest_b,
                )
            state = execution_ledger.load_execution_ledger(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["conservative_model_call_count"], 40)
            self.assertEqual(state["generation_conservative_model_call_count"], 41)
            self.assertEqual(state["attempt_record_count"], 40)
            with self.assertRaisesRegex(
                execution_ledger.ExecutionLedgerError,
                "^execution ledger model call cap exhausted$",
            ):
                execution_ledger.reserve_attempt(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-041",
                    permit_digest=digest_b,
                    evidence_root_digest="sha256:" + "e" * 64,
                )

    def test_crash_recovery_counts_uncertain_invocation_and_never_replaces_it(self) -> None:
        digest_a = "sha256:" + "a" * 64
        digest_b = "sha256:" + "b" * 64
        with tempfile.TemporaryDirectory() as raw:
            ledger_root = Path(raw)
            execution_ledger.create_execution_ledger(
                root=ledger_root,
                experiment_generation=E4,
                authorization_phase="screen",
                schedule_slots=("slot-001",),
                schedule_digest=digest_a,
                permit_digest=digest_b,
                generation_call_count_before_phase=1,
            )
            execution_ledger.open_execution_phase(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            child = os.fork()
            if child == 0:
                try:
                    execution_ledger.reserve_attempt(
                        root=ledger_root,
                        experiment_generation=E4,
                        authorization_phase="screen",
                        slot_id="slot-001",
                        permit_digest=digest_b,
                        evidence_root_digest="sha256:" + "1" * 64,
                    )
                except BaseException:
                    os._exit(2)
                os._exit(0)
            _pid, status = os.waitpid(child, 0)
            self.assertEqual(os.WEXITSTATUS(status), 0)
            self.assertEqual(
                execution_ledger.recover_orphan_attempts(
                    root=ledger_root, experiment_generation=E4, authorization_phase="screen"
                ),
                (1,),
            )
            state = execution_ledger.load_execution_ledger(root=ledger_root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["conservative_model_call_count"], 1)
            self.assertEqual(state["generation_conservative_model_call_count"], 2)
            self.assertEqual(state["attempts"][0]["outcome"], "crash_orphan_failure")
            with self.assertRaisesRegex(
                execution_ledger.ExecutionLedgerError,
                "^execution ledger replacement proof is invalid$",
            ):
                execution_ledger.reserve_attempt(
                    root=ledger_root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=digest_b,
                    evidence_root_digest="sha256:" + "2" * 64,
                    replacement_of=1,
                )

    def test_all_formal_public_operator_and_internal_selectors_deny_first(self) -> None:
        packet = formal_packet()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            operations = (
                ("run_formal", coordinator.CoordinatorError, lambda: coordinator.run_formal(manifest=coordinator_manifest(), adapter=object(), output_root=root), None),
                ("run_authorized_formal", coordinator.CoordinatorError, lambda: coordinator.run_authorized_formal(manifest=coordinator_manifest(), review={}, authorization_packet=packet, frozen=None, source_root=root, adapter_argv=(), output_root=root, projection_factory=lambda *_args: b"", evaluation_factory=lambda *_args: None), None),
                ("validate_live_boundary", LiveBoundaryError, lambda: live_boundary.validate_live_boundary(manifest={}, authorization_packet=packet, adapter_argv=()), None),
                ("authorize_live_run", LiveBoundaryError, lambda: authorize_live_run(manifest={}, authorization_packet=packet, review={}, frozen=None, source_root=root, adapter_argv=()), None),
                ("consume_live_permit", LiveBoundaryError, lambda: live_boundary.consume_live_permit(formal_permit(), phase="formal"), "tools.ghb_phase1b.live_boundary.consume_live_permit"),
                ("operator_materials", materials.MaterialsError, lambda: materials.validate_operator_materials({}, authorization_phase="formal"), None),
                ("internal_locked_harness", coordinator.CoordinatorError, lambda: coordinator._run_dormant_e4_locked_phase(authorization_packet=packet, validation_context={}, expected_authorization_scope_digest="sha256:" + "0" * 64, verification_time_utc=datetime.now(timezone.utc), ledger_root=root, generation_evidence_root=root, run_id="formal", attempts=()), None),
            )
            for label, error_type, operation, excluded_target in operations:
                with ExitStack() as stack:
                    spies = [
                        stack.enter_context(mock.patch(target))
                        for target in self._SIDE_EFFECT_TARGETS
                        if target != excluded_target
                    ]
                    with self.subTest(operation=label), self.assertRaisesRegex(
                        error_type, "^formal-disabled-this-round$"
                    ):
                        operation()
                self.assertTrue(all(spy.call_count == 0 for spy in spies))
        self.assertNotIn("run_formal", coordinator.__all__)
        self.assertNotIn("run_authorized_formal", coordinator.__all__)


if __name__ == "__main__":
    unittest.main()
