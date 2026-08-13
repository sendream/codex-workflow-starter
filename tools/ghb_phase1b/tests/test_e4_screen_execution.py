from __future__ import annotations

import dataclasses
import hashlib
import inspect
import json
import subprocess
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b import adapter as adapter_module
from tools.ghb_phase1b import authority_deployment
from tools.ghb_phase1b import completion_authority_service
from tools.ghb_phase1b import coordinator
from tools.ghb_phase1b import execution_ledger
from tools.ghb_phase1b import g10_wiring
from tools.ghb_phase1b import transport_canary
from tools.ghb_phase1b.adapter import AgentRequest, AgentRun, CommandAdapter
from tools.ghb_phase1b.auth_route import auth_route_contract_digest
from tools.ghb_phase1b.authorization import (
    dormant_e4_packet_canonical_bytes,
    dormant_e4_packet_self_digest,
)
from tools.ghb_phase1b.egress_guard import (
    build_e4_guard_receipt_v3,
    egress_guard_receipt_digest,
)
from tools.ghb_phase1b.egress_receipt import (
    EgressAttemptBindingV3,
    persist_egress_receipt_v3,
)
from tools.ghb_phase1b.generation_contract import E4_SOL_HIGH_GENERATION
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.manifest import dormant_e4_manifest_self_digest
from tools.ghb_phase1b.operator_risk_acceptance import (
    build_screen_operator_risk_acceptance,
    operator_risk_acceptance_self_digest,
)
from tools.ghb_phase1b.projection import (
    CandidateTrialProjection,
    build_candidate_trial_projection,
)
from tools.ghb_phase1b.trial_evidence import allocate_trial_evidence_root


REPO_ROOT = Path(__file__).resolve().parents[3]
BENCHMARK_ROOT = REPO_ROOT / "experiments" / "generic-harness-benchmark"
SCREEN_FREEZE = (
    REPO_ROOT
    / "docs"
    / "superpowers"
    / "evidence"
    / "stage-d-e4-task9-screen-schedule-freeze.json"
)
VERIFICATION_TIME = "2026-08-09T00:08:00Z"
AUTH_METADATA_DIGEST = (
    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
)

CS_TEST_METHODS = (
    "test_fixed_screen_projection_and_evaluator_are_value_functions",
    "test_fixed_screen_wiring_rejects_source_commit_task_and_arm_drift",
    "test_phase_neutral_adapter_runs_bound_screen_attempt",
    "test_phase_neutral_adapter_rejects_forged_phase_ordinal_call_index_and_evidence",
    "test_candidate_signature_exposes_no_behavior_injection",
    "test_candidate_persists_fake_pass_and_commits_exact_attempt",
    "test_candidate_records_fail_inconclusive_and_started_failure_without_retry",
    "test_candidate_commits_pre_popen_failure_without_count_or_internal_replacement",
    "test_recovery_rebuilds_only_missing_postcommit_report_and_receipt",
    "test_canary_runner_remains_phase_canary_ordinal_one_and_schema_compatible",
)

FORBIDDEN_CANDIDATE_PARAMETERS = {
    "authorization_phase",
    "slot_id",
    "task_id",
    "arm",
    "repeat",
    "call_index",
    "attempt_ordinal",
    "schedule_digest",
    "decision_contract",
    "prompt",
    "projection_factory",
    "evaluation_factory",
    "parser",
    "verifier",
    "receipt_digest",
}

EXPECTED_CANDIDATE_PARAMETERS = (
    "adapter",
    "phase_permit",
    "authorization_packet",
    "validation_context",
    "verification_time_utc",
    "lock_root",
    "ledger_root",
    "evidence_root",
    "source_root",
)


def _required_callable(test: unittest.TestCase, module: object, name: str):
    value = getattr(module, name, None)
    test.assertTrue(callable(value), f"required callable missing: {name}")
    return value


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _canonical_digest(value: object) -> str:
    return _digest(_canonical(value))


def _head_commit() -> str:
    return subprocess.check_output(
        ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True
    ).strip()


def _screen_schedule() -> dict[str, object]:
    raw = SCREEN_FREEZE.read_bytes()
    value = json.loads(raw)
    if raw != _canonical(value):
        raise AssertionError("tracked Screen schedule is not canonical")
    if (
        type(value) is not dict
        or value.get("record_type")
        != "stage_d_e4_task9_screen_schedule_freeze_v1"
        or value.get("experiment_generation") != E4_SOL_HIGH_GENERATION
        or value.get("authorization_phase") != "screen"
        or value.get("slot_count") != 40
        or type(value.get("candidate_schedule")) is not dict
    ):
        raise AssertionError("tracked Screen schedule fixture drifted")
    schedule = value["candidate_schedule"]
    if (
        schedule.get("schedule_digest") != value.get("schedule_digest")
        or type(schedule.get("slots")) is not list
        or len(schedule["slots"]) != 40
    ):
        raise AssertionError("tracked Screen schedule binding drifted")
    return schedule


def _route_contract() -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": "stage_d_auth_egress_route_contract_v2",
        "contract_id": "stage-d-chatgpt-route-v2",
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "provider_id": "openai",
        "endpoint_contract_digest": "sha256:" + "5" * 64,
        "auth_mode": "chatgpt",
        "auth_metadata_digest": AUTH_METADATA_DIGEST,
        "provider_home_digest": "sha256:" + "8" * 64,
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": "",
    }
    value["self_digest"] = auth_route_contract_digest(value)
    return value


def _ledger_header(
    phase: str, schedule: dict[str, object] | None
) -> dict[str, object]:
    if phase == "canary":
        slots = [f"{E4_SOL_HIGH_GENERATION}/canary/1"]
        schedule_digest = _canonical_digest(
            {"authorization_phase": "canary", "schedule_slots": slots}
        )
        phase_cap, attempt_cap, replacement_cap, prior_calls = 1, 1, 0, 0
    else:
        if schedule is None:
            raise AssertionError("Screen schedule fixture is unavailable")
        slots = [slot["slot_id"] for slot in schedule["slots"]]
        schedule_digest = schedule["schedule_digest"]
        phase_cap, attempt_cap, replacement_cap, prior_calls = 40, 80, 1, 1
    value: dict[str, object] = {
        "record_type": "stage_d_generation_phase_execution_ledger_header_v1",
        "schema_version": 1,
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "authorization_phase": phase,
        "schedule_slots": slots,
        "schedule_digest": schedule_digest,
        "phase_model_call_cap": phase_cap,
        "generation_model_call_cap": 41,
        "generation_call_count_before_phase": prior_calls,
        "attempt_record_cap": attempt_cap,
        "per_slot_replacement_cap": replacement_cap,
        "dormant_only": True,
        "self_digest": "",
    }
    value["self_digest"] = _canonical_digest(
        {key: item for key, item in value.items() if key != "self_digest"}
    )
    return value


def _manifest(
    phase: str,
    *,
    route_digest: str,
    schedule_digest: str | None,
    decision_contracts_digest: str | None,
    ledger_header_digest: str,
) -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": "stage_d_dormant_e4_phase_manifest_v1",
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "authorization_phase": phase,
        "source_digest": stage_d_source_digest(REPO_ROOT),
        "runtime_digest": "sha256:" + "3" * 64,
        "readiness_manifest_digest": "sha256:" + "4" * 64,
        "endpoint_contract_digest": "sha256:" + "5" * 64,
        "configuration_digest": "sha256:" + "6" * 64,
        "resource_digest": "sha256:" + "7" * 64,
        "provider_home_digest": "sha256:" + "8" * 64,
        "auth_route_contract_digest": route_digest,
        "network_policy_digest": "sha256:" + "a" * 64,
        "egress_guard_digest": "sha256:" + "b" * 64,
        "host_evidence_digest": "sha256:" + "c" * 64,
        "authority_attestation_digest": "sha256:" + "1" * 64,
        "schedule_digest": schedule_digest,
        "decision_contracts_digest": decision_contracts_digest,
        "ledger_header_digest": ledger_header_digest,
        "execution_locked": True,
        "self_digest": "",
    }
    value["self_digest"] = dormant_e4_manifest_self_digest(value)
    return value


def _successful_canary_receipt(route_digest: str) -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": "stage-d-transport-canary-receipt-v2",
        "schema_version": 2,
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "authorization_id": "dormant-e4-canary-authorization",
        "authorization_phase": "canary",
        "manifest_digest": "sha256:" + "1" * 64,
        "boundary_digest": "sha256:" + "2" * 64,
        "auth_route_contract_digest": route_digest,
        "generation_phase_ledger_digest": "sha256:" + "3" * 64,
        "ledger_attempt_ordinal": 1,
        "egress_receipt_digest": "sha256:" + "4" * 64,
        "report_digest": "sha256:" + "5" * 64,
        "report_bytes_digest": "sha256:" + "6" * 64,
        "passed": True,
        "attempt_count": 1,
        "model_call_count": 1,
        "receipt_digest": "",
    }
    value["receipt_digest"] = _canonical_digest(
        {key: item for key, item in value.items() if key != "receipt_digest"}
    )
    return value


def _risk_records(
    *, manifest: dict[str, object], predecessor_digest: str
) -> tuple[dict[str, object], dict[str, object]]:
    provisional_review_digest = "sha256:" + "0" * 64
    bindings = {
        "source_digest": manifest["source_digest"],
        "runtime_digest": manifest["runtime_digest"],
        "manifest_digest": manifest["self_digest"],
        "endpoint_contract_digest": manifest["endpoint_contract_digest"],
        "configuration_digest": manifest["configuration_digest"],
        "resource_digest": manifest["resource_digest"],
        "provider_home_digest": manifest["provider_home_digest"],
        "auth_route_contract_digest": manifest["auth_route_contract_digest"],
        "network_policy_digest": manifest["network_policy_digest"],
        "egress_guard_digest": manifest["egress_guard_digest"],
        "host_evidence_digest": manifest["host_evidence_digest"],
        "predecessor_receipt_digest": predecessor_digest,
        "predecessor_review_digest": provisional_review_digest,
    }
    risk = build_screen_operator_risk_acceptance(
        collector_identity_digest="sha256:" + "1" * 64,
        operator_identity_digest="sha256:" + "2" * 64,
        reviewer_identity_digest="sha256:" + "3" * 64,
        collected_at_utc="2026-08-09T00:00:00Z",
        accepted_at_utc="2026-08-09T00:01:00Z",
        not_after_utc="2026-08-09T00:16:00Z",
        raw_nonsecret_artifact_digest="sha256:" + "4" * 64,
        acquisition_record_digest="sha256:" + "5" * 64,
        review_record_digest=provisional_review_digest,
        bindings=bindings,
    )
    subject = {
        key: item
        for key, item in risk.items()
        if key
        not in {"review_record_digest", "predecessor_review_digest", "self_digest"}
    }
    review: dict[str, object] = {
        "record_type": "stage_d_operator_risk_review_v1",
        "schema_version": 1,
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "authorization_phase": "screen",
        "reviewed_risk_subject_digest": _canonical_digest(subject),
        "collector_identity_digest": risk["collector_identity_digest"],
        "operator_identity_digest": risk["operator_identity_digest"],
        "reviewer_identity_digest": risk["reviewer_identity_digest"],
        "review_verdict": "accept-risk",
        "independence": True,
        "self_digest": "",
    }
    review["self_digest"] = _canonical_digest(
        {key: item for key, item in review.items() if key != "self_digest"}
    )
    risk["review_record_digest"] = review["self_digest"]
    risk["predecessor_review_digest"] = review["self_digest"]
    risk["self_digest"] = operator_risk_acceptance_self_digest(risk)
    return risk, review


def _packet_and_context(phase: str) -> tuple[dict[str, object], dict[str, object]]:
    schedule = None if phase == "canary" else _screen_schedule()
    header = _ledger_header(phase, schedule)
    schedule_digest = None if schedule is None else str(schedule["schedule_digest"])
    decisions_digest = (
        None
        if schedule is None
        else _canonical_digest(
            [slot["decision_contract"] for slot in schedule["slots"]]
        )
    )
    route = _route_contract()
    manifest = _manifest(
        phase,
        route_digest=str(route["self_digest"]),
        schedule_digest=schedule_digest,
        decision_contracts_digest=decisions_digest,
        ledger_header_digest=str(header["self_digest"]),
    )
    if phase == "canary":
        predecessor = None
        predecessor_digest = None
        risk = None
        risk_review = None
        risk_digest = None
        risk_review_digest = None
        model_digest = route["self_digest"]
        model_digest_kind = "route-contract"
        call_cap = 1
    else:
        predecessor = _successful_canary_receipt(str(route["self_digest"]))
        predecessor_digest = str(predecessor["receipt_digest"])
        risk, risk_review = _risk_records(
            manifest=manifest, predecessor_digest=predecessor_digest
        )
        risk_digest = risk["self_digest"]
        risk_review_digest = risk_review["self_digest"]
        model_digest = risk_digest
        model_digest_kind = "operator-risk-acceptance"
        call_cap = 40
    replay_registry: list[dict[str, object]] = []
    packet: dict[str, object] = {
        "record_type": "stage_d_dormant_e4_phase_packet_v1",
        "schema_version": 1,
        "suite_generation": "ghb-calibration-v2-g10",
        "experiment_generation": E4_SOL_HIGH_GENERATION,
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "authorization_phase": phase,
        "authorization_id": f"dormant-e4-{phase}-authorization",
        "authorization_scope_digest": "sha256:" + "d" * 64,
        "model_digest": model_digest,
        "model_digest_kind": model_digest_kind,
        "manifest_digest": manifest["self_digest"],
        "nonce_domain": f"stage-d-e4/{phase}",
        "single_use_nonce_digest": (
            "sha256:" + ("a" if phase == "canary" else "b") * 64
        ),
        "replay_registry_digest": _canonical_digest(replay_registry),
        "call_cap": call_cap,
        "predecessor_receipt_digest": predecessor_digest,
        "predecessor_review_digest": None,
        "operator_risk_acceptance_digest": risk_digest,
        "operator_risk_review_digest": risk_review_digest,
        "schedule_digest": schedule_digest,
        "decision_contracts_digest": decisions_digest,
        "ledger_header_digest": header["self_digest"],
        "packet_status": "dormant-validation-only",
        "execution_locked": True,
        "self_digest": "",
    }
    scope = {
        key: item
        for key, item in packet.items()
        if key not in {"authorization_scope_digest", "self_digest"}
    }
    packet["authorization_scope_digest"] = _canonical_digest(scope)
    packet["self_digest"] = dormant_e4_packet_self_digest(packet)
    context: dict[str, object] = {
        "manifest": manifest,
        "route_contract": route,
        "ledger_header": header,
        "predecessor": predecessor,
        "predecessor_review_digest": None,
        "operator_risk_acceptance": risk,
        "operator_risk_review": risk_review,
        "schedule": schedule,
        "replay_registry": replay_registry,
    }
    return packet, context


def _issue_permit(
    root: Path,
    *,
    phase: str,
    packet: dict[str, object],
    context: dict[str, object],
):
    canonical_packet = dormant_e4_packet_canonical_bytes(
        packet,
        validation_context=context,
        expected_authorization_scope_digest=str(
            packet["authorization_scope_digest"]
        ),
        verification_time_utc=datetime(
            2026, 8, 9, 0, 8, 0, tzinfo=timezone.utc
        ),
    )
    authority_root = root / "authority"
    authority_root.mkdir(mode=0o700)
    authority = authority_deployment._TestCompletionAuthority(authority_root)
    head = authority.execution_anchor_current()["current_external_monotonic_head"]
    header = context["ledger_header"]
    if type(header) is not dict:
        raise AssertionError("ledger header fixture is unavailable")
    with mock.patch.object(
        completion_authority_service,
        "_utc_now",
        return_value=datetime(2026, 8, 11, 0, 0, tzinfo=timezone.utc),
    ):
        return authority_deployment._issue_e4_phase_permit_for_test(
            authority_contract_digest="sha256:" + "1" * 64,
            authority_current_head=head,
            authorization_phase=phase,
            authorization_record_digest=_digest(canonical_packet),
            expires_at_utc="2026-08-11T00:15:00Z",
            experiment_generation=E4_SOL_HIGH_GENERATION,
            host_binding_digest="sha256:" + "2" * 64,
            ledger_header_digest=str(header["self_digest"]),
            schedule_digest=str(header["schedule_digest"]),
            authority=authority,
            allow_test_seam=True,
        )


def _fixture(root: Path, *, phase: str = "screen") -> dict[str, object]:
    packet, context = _packet_and_context(phase)
    permit = _issue_permit(
        root, phase=phase, packet=packet, context=context
    )
    header = context["ledger_header"]
    if type(header) is not dict:
        raise AssertionError("ledger header fixture is unavailable")
    slots = tuple(header["schedule_slots"])
    if phase == "screen":
        schedule = context["schedule"]
        if type(schedule) is not dict or type(schedule["slots"]) is not list:
            raise AssertionError("Screen schedule fixture is unavailable")
        slot = schedule["slots"][0]
        slot_id = str(slot["slot_id"])
        task_id = str(slot["task_id"])
        arm = str(slot["arm"])
        repeat = int(slot["repeat"])
        trial_id = f"screen-01-{task_id}-{arm}"
        prior_calls = 1
        run_id = "screen-cs"
    else:
        slot = None
        slot_id = slots[0]
        task_id = "transport-canary"
        arm = "canary"
        repeat = 1
        trial_id = "stage-d-transport-canary"
        prior_calls = 0
        run_id = "transport-e4"
    evidence_parent = root / "evidence"
    evidence_parent.mkdir(mode=0o700)
    evidence_root = allocate_trial_evidence_root(
        generation_root=evidence_parent,
        authorization_phase=phase,
        run_id=run_id,
        call_index=1,
        trial_id=trial_id,
    )
    execution_ledger.create_execution_ledger(
        root=root,
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_phase=phase,
        schedule_slots=slots,
        schedule_digest=str(header["schedule_digest"]),
        permit_digest=None,
        generation_call_count_before_phase=prior_calls,
    )
    execution_ledger.open_execution_phase(
        root=root,
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_phase=phase,
    )
    reserved = execution_ledger._reserve_attempt_for_test(
        root=root,
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_phase=phase,
        slot_id=slot_id,
        permit_digest=permit._permit_digest,
        evidence_root_digest=evidence_root.root_digest,
        allow_test_seam=True,
    )
    ledger = execution_ledger.load_execution_ledger(
        root=root,
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_phase=phase,
    )
    body = dict(permit._snapshot["envelope"]["signed_body"])
    route = context["route_contract"]
    if type(route) is not dict:
        raise AssertionError("route fixture is unavailable")
    binding = EgressAttemptBindingV3(
        experiment_generation=E4_SOL_HIGH_GENERATION,
        authorization_id=str(packet["authorization_id"]),
        authorization_scope_digest=str(packet["authorization_scope_digest"]),
        single_use_nonce_digest=_digest(
            str(body["single_use_nonce"]).encode("utf-8")
        ),
        boundary_digest=permit._permit_digest,
        auth_route_contract_digest=str(route["self_digest"]),
        authorization_phase=phase,
        trial_id_digest=evidence_root.trial_id_digest,
        call_index=1,
        schedule_digest=str(header["schedule_digest"]),
        ledger_attempt_ordinal=1,
        evidence_root_digest=evidence_root.root_digest,
        reserved_generation_phase_ledger_digest=str(ledger["self_digest"]),
    )
    adapter = CommandAdapter(
        ("/usr/bin/true",),
        allowed_environment=frozenset(),
        max_stdout_bytes=1024 * 1024,
        max_stderr_bytes=1024 * 1024,
        sandboxed=True,
    )
    return {
        "adapter": adapter,
        "arm": arm,
        "binding": binding,
        "context": context,
        "evidence_root": evidence_root,
        "ledger": ledger,
        "packet": packet,
        "permit": permit,
        "repeat": repeat,
        "reserved": reserved,
        "root": root,
        "slot": slot,
        "slot_id": slot_id,
        "task_id": task_id,
        "trial_id": trial_id,
    }


def _request_for_fixture(
    fixture: dict[str, object], *, binding: EgressAttemptBindingV3 | None = None
) -> AgentRequest:
    evidence_root = fixture["evidence_root"]
    workspace = evidence_root.root / "workspace"
    workspace.mkdir(mode=0o700)
    prompt = (
        build_candidate_trial_projection(
            BENCHMARK_ROOT,
            task_id=str(fixture["task_id"]),
            arm=str(fixture["arm"]),
        ).candidate_payload_bytes
        if fixture["permit"]._snapshot["envelope"]["signed_body"][
            "authorization_phase"
        ]
        == "screen"
        else b"screen-adapter-contract"
    )
    return AgentRequest(
        trial_id=str(fixture["trial_id"]),
        workspace=workspace,
        prompt=prompt,
        timeout_seconds=1,
        environment={},
        attempt_binding=fixture["binding"] if binding is None else binding,
        evidence_root=evidence_root.root,
    )


def _o01_response() -> bytes:
    projection = build_candidate_trial_projection(
        BENCHMARK_ROOT, task_id="K-O01", arm="incumbent"
    )
    cases = []
    for case in projection.case_projections:
        values = case.candidate_payload["case_input"]["payload"]["values"]
        normalized = sorted(
            {value.strip().casefold() for value in values if value.strip()}
        )
        cases.append({"result": {"observation": {"result": normalized}}})
    return _canonical(
        {"protocol_version": "stage-d-candidate-output-v1", "cases": cases}
    )


def _persist_positive_receipt(
    fixture: dict[str, object], binding: EgressAttemptBindingV3
) -> Path:
    route = fixture["context"]["route_contract"]
    receipt = build_e4_guard_receipt_v3(
        auth_route_contract=route, attempt_binding=binding
    )
    counters = dict(receipt["counters"])
    counters.update(
        {
            "connections_admitted": 1,
            "connections_completed": 1,
            "peak_active_connections": 1,
            "tunnels_established": 1,
            "bytes_client_to_upstream": 1,
            "bytes_upstream_to_client": 1,
            "bytes_total": 2,
            "max_connection_bytes": 2,
        }
    )
    receipt["counters"] = counters
    receipt["self_digest"] = egress_guard_receipt_digest(receipt)
    path, _artifact_digest = persist_egress_receipt_v3(
        fixture["evidence_root"].root, receipt
    )
    return path


def _candidate_values(fixture: dict[str, object]) -> dict[str, object]:
    return {
        "adapter": fixture["adapter"],
        "phase_permit": fixture["permit"],
        "authorization_packet": fixture["packet"],
        "validation_context": fixture["context"],
        "verification_time_utc": VERIFICATION_TIME,
        "lock_root": fixture["root"],
        "ledger_root": fixture["root"],
        "evidence_root": fixture["evidence_root"],
        "source_root": REPO_ROOT,
    }


class _BehaviorRoute(dict[str, object]):
    callbacks = 0

    def __iter__(self):
        type(self).callbacks += 1
        return super().__iter__()


class E4ScreenExecutionTests(unittest.TestCase):
    def test_fixed_screen_projection_and_evaluator_are_value_functions(self) -> None:
        project = _required_callable(
            self, g10_wiring, "project_e4_screen_trial_from_source"
        )
        evaluate = _required_callable(
            self, g10_wiring, "evaluate_e4_screen_trial_from_source"
        )
        source_commit = _head_commit()
        projection = project(
            source_root=REPO_ROOT,
            source_commit=source_commit,
            task_id="K-O01",
            arm="incumbent",
        )
        self.assertIs(type(projection), CandidateTrialProjection)
        self.assertNotIsInstance(projection, type(lambda: None))
        with tempfile.TemporaryDirectory() as workspace_raw, tempfile.TemporaryDirectory() as trial_raw:
            request = AgentRequest(
                trial_id="screen-01-K-O01-incumbent",
                workspace=Path(workspace_raw),
                prompt=projection.candidate_payload_bytes,
                timeout_seconds=1,
                environment={},
            )
            evaluation = evaluate(
                source_root=REPO_ROOT,
                source_commit=source_commit,
                task_id="K-O01",
                arm="incumbent",
                request=request,
                result=AgentRun(
                    0, False, _o01_response(), b"", 1, None, None
                ),
                trial_root=Path(trial_raw),
            )
        self.assertIs(type(evaluation), coordinator.TrialEvaluation)
        self.assertEqual(evaluation.episode_judgment, "pass")
        self.assertTrue(evaluation.eligible)

    def test_fixed_screen_wiring_rejects_source_commit_task_and_arm_drift(self) -> None:
        project = _required_callable(
            self, g10_wiring, "project_e4_screen_trial_from_source"
        )
        evaluate = _required_callable(
            self, g10_wiring, "evaluate_e4_screen_trial_from_source"
        )
        source_commit = _head_commit()
        with self.assertRaises(ValueError):
            project(
                source_root=REPO_ROOT,
                source_commit="0" * 40,
                task_id="K-O01",
                arm="incumbent",
            )
        with self.assertRaises(ValueError):
            project(
                source_root=REPO_ROOT,
                source_commit=source_commit,
                task_id="K-O99",
                arm="incumbent",
            )
        projection = build_candidate_trial_projection(
            BENCHMARK_ROOT, task_id="K-O01", arm="incumbent"
        )
        with tempfile.TemporaryDirectory() as workspace_raw, tempfile.TemporaryDirectory() as trial_raw:
            request = AgentRequest(
                trial_id="screen-01-K-O01-incumbent",
                workspace=Path(workspace_raw),
                prompt=projection.candidate_payload_bytes,
                timeout_seconds=1,
                environment={},
            )
            with self.assertRaises(ValueError):
                evaluate(
                    source_root=REPO_ROOT,
                    source_commit=source_commit,
                    task_id="K-O01",
                    arm="forged-arm",
                    request=request,
                    result=AgentRun(0, False, b"{}", b"", 1, None, None),
                    trial_root=Path(trial_raw),
                )

    def test_phase_neutral_adapter_runs_bound_screen_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            fixture = _fixture(Path(raw))
            request = _request_for_fixture(fixture)
            expected = AgentRun(
                0, False, b"screen", b"", 1, None, None, invocation_started=True
            )
            with mock.patch.object(
                CommandAdapter, "_run_core", autospec=True, return_value=expected
            ) as run_core:
                try:
                    observed = fixture["adapter"]._run_e4_authorized(
                        request,
                        phase_permit=fixture["permit"],
                        ledger_root=fixture["root"],
                        auth_route_contract=fixture["context"]["route_contract"],
                    )
                except ValueError as error:
                    self.fail(f"phase-neutral Screen adapter rejected bound attempt: {error}")
        self.assertIs(observed, expected)
        self.assertEqual(run_core.call_count, 1)

    def test_phase_neutral_adapter_rejects_forged_phase_ordinal_call_index_and_evidence(self) -> None:
        mutations = (
            (
                "phase",
                lambda binding: dataclasses.replace(
                    binding, authorization_phase="canary"
                ),
                "forged phase rejected before effects",
            ),
            (
                "ordinal",
                lambda binding: dataclasses.replace(
                    binding, ledger_attempt_ordinal=2
                ),
                "forged ordinal rejected before effects",
            ),
            (
                "call_index",
                lambda binding: dataclasses.replace(binding, call_index=2),
                "forged call index rejected before effects",
            ),
            (
                "source",
                lambda binding: binding,
                "forged source rejected before effects",
            ),
            (
                "schedule",
                lambda binding: dataclasses.replace(
                    binding, schedule_digest="sha256:" + "1" * 64
                ),
                "forged schedule rejected before effects",
            ),
            (
                "evidence_root",
                lambda binding: dataclasses.replace(
                    binding, evidence_root_digest="sha256:" + "2" * 64
                ),
                "forged evidence root rejected before effects",
            ),
            (
                "ledger_digest",
                lambda binding: dataclasses.replace(
                    binding,
                    reserved_generation_phase_ledger_digest="sha256:" + "3" * 64,
                ),
                "forged ledger digest rejected before effects",
            ),
            (
                "route_digest",
                lambda binding: dataclasses.replace(
                    binding, auth_route_contract_digest="sha256:" + "4" * 64
                ),
                "forged route digest rejected before effects",
            ),
            (
                "permit",
                lambda binding: dataclasses.replace(
                    binding, boundary_digest="sha256:" + "5" * 64
                ),
                "forged permit rejected before effects",
            ),
            ("callback", lambda binding: binding, "callback input rejected before effects"),
        )
        for label, mutate, message in mutations:
            with self.subTest(binding=label), tempfile.TemporaryDirectory() as raw:
                fixture = _fixture(Path(raw))
                request = _request_for_fixture(
                    fixture, binding=mutate(fixture["binding"])
                )
                if label == "source":
                    request = dataclasses.replace(
                        request, prompt=b"forged-source-projection"
                    )
                route = fixture["context"]["route_contract"]
                if label == "callback":
                    route = _BehaviorRoute(route)
                with mock.patch.object(
                    CommandAdapter, "_run_core", autospec=True
                ) as run_core, mock.patch.object(
                    execution_ledger, "mark_invocation_started"
                ) as marked, mock.patch.object(
                    adapter_module.subprocess, "Popen"
                ) as spawned:
                    with self.assertRaises(ValueError):
                        fixture["adapter"]._run_e4_authorized(
                            request,
                            phase_permit=fixture["permit"],
                            ledger_root=fixture["root"],
                            auth_route_contract=route,
                        )
                self.assertEqual(run_core.call_count, 0, message)
                self.assertEqual(marked.call_count, 0, message)
                self.assertEqual(spawned.call_count, 0, message)

    def test_candidate_signature_exposes_no_behavior_injection(self) -> None:
        candidate = _required_callable(
            self, coordinator, "run_e4_screen_attempt_candidate_v1"
        )
        signature = inspect.signature(candidate)
        self.assertEqual(tuple(signature.parameters), EXPECTED_CANDIDATE_PARAMETERS)
        self.assertTrue(
            all(
                parameter.kind is inspect.Parameter.KEYWORD_ONLY
                for parameter in signature.parameters.values()
            )
        )
        self.assertFalse(
            FORBIDDEN_CANDIDATE_PARAMETERS & set(signature.parameters)
        )

    def test_candidate_persists_fake_pass_and_commits_exact_attempt(self) -> None:
        candidate = _required_callable(
            self, coordinator, "run_e4_screen_attempt_candidate_v1"
        )
        with tempfile.TemporaryDirectory() as raw:
            fixture = _fixture(Path(raw))

            def execute(_adapter, request, **_values):
                binding = request.attempt_binding
                self.assertIs(type(binding), EgressAttemptBindingV3)
                execution_ledger.mark_invocation_started(
                    root=fixture["root"],
                    experiment_generation=E4_SOL_HIGH_GENERATION,
                    authorization_phase="screen",
                    attempt_ordinal=1,
                )
                receipt_path = _persist_positive_receipt(fixture, binding)
                return AgentRun(
                    0,
                    False,
                    _o01_response(),
                    b"",
                    1,
                    1,
                    None,
                    invocation_started=True,
                    egress_receipt_path=receipt_path,
                )

            with mock.patch.object(
                CommandAdapter,
                "_run_e4_authorized",
                autospec=True,
                side_effect=execute,
            ) as invoked, mock.patch.object(
                coordinator, "commit_attempt", wraps=execution_ledger.commit_attempt
            ) as committed:
                result = candidate(**_candidate_values(fixture))
            ledger = execution_ledger.load_execution_ledger(
                root=fixture["root"],
                experiment_generation=E4_SOL_HIGH_GENERATION,
                authorization_phase="screen",
            )
            attempt = ledger["attempts"][0]
            core_bytes = result.core_receipt_path.read_bytes()
            report = json.loads(result.report_path.read_bytes())
            receipt = json.loads(result.receipt_path.read_bytes())
        self.assertEqual(invoked.call_count, 1)
        self.assertEqual(committed.call_count, 1)
        self.assertEqual(committed.call_args.kwargs["attempt_ordinal"], 1)
        self.assertEqual(
            committed.call_args.kwargs["receipt_digest"], _digest(core_bytes)
        )
        self.assertEqual(attempt["receipt_digest"], _digest(core_bytes))
        self.assertEqual(result.episode_judgment, "pass")
        self.assertTrue(result.eligible)
        self.assertTrue(result.invocation_started)
        self.assertEqual(result.model_call_count, 1)
        self.assertEqual(report["committed_ledger_digest"], ledger["self_digest"])
        self.assertEqual(receipt["report_digest"], result.report_digest)

    def test_candidate_records_fail_inconclusive_and_started_failure_without_retry(self) -> None:
        candidate = _required_callable(
            self, coordinator, "run_e4_screen_attempt_candidate_v1"
        )
        cases = (
            ("fail", "candidate", "fail", "validation_failure"),
            ("inconclusive", "infra", "inconclusive", "infrastructure_failure"),
            ("started-failure", "provider", "inconclusive", "provider_failure"),
        )
        for label, domain, judgment, outcome in cases:
            with self.subTest(case=label), tempfile.TemporaryDirectory() as raw:
                fixture = _fixture(Path(raw))

                def execute(_adapter, request, **_values):
                    binding = request.attempt_binding
                    execution_ledger.mark_invocation_started(
                        root=fixture["root"],
                        experiment_generation=E4_SOL_HIGH_GENERATION,
                        authorization_phase="screen",
                        attempt_ordinal=1,
                    )
                    receipt_path = _persist_positive_receipt(fixture, binding)
                    return AgentRun(
                        1,
                        False,
                        b"",
                        label.encode("ascii"),
                        1,
                        None,
                        domain,
                        "provider" if domain == "provider" else "protocol",
                        "provider_failure" if domain == "provider" else "invalid_output",
                        _digest(label.encode("ascii")),
                        False,
                        invocation_started=True,
                        egress_receipt_path=receipt_path,
                    )

                with mock.patch.object(
                    CommandAdapter,
                    "_run_e4_authorized",
                    autospec=True,
                    side_effect=execute,
                ) as invoked, mock.patch.object(
                    coordinator,
                    "commit_attempt",
                    wraps=execution_ledger.commit_attempt,
                ) as committed:
                    result = candidate(**_candidate_values(fixture))
                ledger = execution_ledger.load_execution_ledger(
                    root=fixture["root"],
                    experiment_generation=E4_SOL_HIGH_GENERATION,
                    authorization_phase="screen",
                )
                self.assertEqual(invoked.call_count, 1)
                self.assertEqual(committed.call_count, 1)
                self.assertEqual(result.episode_judgment, judgment)
                self.assertFalse(result.eligible)
                self.assertEqual(ledger["attempts"][0]["outcome"], outcome)
                self.assertEqual(ledger["conservative_model_call_count"], 1)
                self.assertEqual(len(ledger["attempts"]), 1)

    def test_candidate_commits_pre_popen_failure_without_count_or_internal_replacement(self) -> None:
        candidate = _required_callable(
            self, coordinator, "run_e4_screen_attempt_candidate_v1"
        )
        with tempfile.TemporaryDirectory() as raw:
            fixture = _fixture(Path(raw))
            failed = AgentRun(
                None,
                False,
                b"",
                b"pre-popen failure",
                0,
                None,
                "infra",
                "pre-popen",
                "process_launch_failed",
                _digest(b"pre-popen failure"),
                True,
                invocation_started=False,
            )
            with mock.patch.object(
                CommandAdapter,
                "_run_e4_authorized",
                autospec=True,
                return_value=failed,
            ) as invoked, mock.patch.object(
                coordinator, "reserve_attempt", create=True
            ) as reserve, mock.patch.object(
                coordinator, "commit_attempt", wraps=execution_ledger.commit_attempt
            ) as committed:
                result = candidate(**_candidate_values(fixture))
            ledger = execution_ledger.load_execution_ledger(
                root=fixture["root"],
                experiment_generation=E4_SOL_HIGH_GENERATION,
                authorization_phase="screen",
            )
            attempt = ledger["attempts"][0]
        self.assertEqual(invoked.call_count, 1)
        self.assertEqual(reserve.call_count, 0)
        self.assertEqual(committed.call_count, 1)
        self.assertFalse(result.invocation_started)
        self.assertEqual(result.model_call_count, 0)
        self.assertEqual(attempt["state"], "committed")
        self.assertEqual(attempt["outcome"], "infrastructure_failure")
        self.assertEqual(attempt["failure_stage"], "pre-popen")
        self.assertIsNone(attempt["receipt_digest"])
        self.assertEqual(len(ledger["attempts"]), 1)

    def test_recovery_rebuilds_only_missing_postcommit_report_and_receipt(self) -> None:
        candidate = _required_callable(
            self, coordinator, "run_e4_screen_attempt_candidate_v1"
        )
        recover = _required_callable(
            self, coordinator, "recover_e4_screen_attempt_evidence_v1"
        )
        with tempfile.TemporaryDirectory() as raw:
            fixture = _fixture(Path(raw))

            def execute(_adapter, request, **_values):
                binding = request.attempt_binding
                execution_ledger.mark_invocation_started(
                    root=fixture["root"],
                    experiment_generation=E4_SOL_HIGH_GENERATION,
                    authorization_phase="screen",
                    attempt_ordinal=1,
                )
                receipt_path = _persist_positive_receipt(fixture, binding)
                return AgentRun(
                    0,
                    False,
                    _o01_response(),
                    b"",
                    1,
                    None,
                    None,
                    invocation_started=True,
                    egress_receipt_path=receipt_path,
                )

            original_persist = getattr(
                coordinator, "_persist_e4_screen_json", None
            )
            self.assertTrue(
                callable(original_persist),
                "required callable missing: _persist_e4_screen_json",
            )
            persist_calls = 0

            def stop_after_core(*args, **kwargs):
                nonlocal persist_calls
                persist_calls += 1
                if persist_calls == 2:
                    raise OSError("simulated postcommit interruption")
                return original_persist(*args, **kwargs)

            with mock.patch.object(
                CommandAdapter,
                "_run_e4_authorized",
                autospec=True,
                side_effect=execute,
            ) as invoked, mock.patch.object(
                coordinator,
                "_persist_e4_screen_json",
                side_effect=stop_after_core,
            ):
                with self.assertRaises(OSError):
                    candidate(**_candidate_values(fixture))
            core_path = fixture["evidence_root"].root / "screen-attempt-core-receipt-v1.json"
            core_before = core_path.read_bytes()
            with mock.patch.object(
                CommandAdapter, "_run_e4_authorized", autospec=True
            ) as reinvoked, mock.patch.object(
                execution_ledger, "commit_attempt"
            ) as recommitted:
                result = recover(
                    ledger_root=fixture["root"],
                    evidence_root=fixture["evidence_root"],
                    source_root=REPO_ROOT,
                )
            core_after = core_path.read_bytes()
            report_exists = result.report_path.is_file()
            receipt_exists = result.receipt_path.is_file()
        self.assertEqual(invoked.call_count, 1)
        self.assertEqual(reinvoked.call_count, 0)
        self.assertEqual(recommitted.call_count, 0)
        self.assertEqual(core_before, core_after)
        self.assertTrue(report_exists)
        self.assertTrue(receipt_exists)

    def test_canary_runner_remains_phase_canary_ordinal_one_and_schema_compatible(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            fixture = _fixture(Path(raw), phase="canary")

            def execute(_adapter, request, **values):
                binding = request.attempt_binding
                self.assertEqual(binding.authorization_phase, "canary")
                self.assertEqual(binding.ledger_attempt_ordinal, 1)
                self.assertEqual(binding.call_index, 1)
                self.assertIs(values["phase_permit"], fixture["permit"])
                execution_ledger.mark_invocation_started(
                    root=fixture["root"],
                    experiment_generation=E4_SOL_HIGH_GENERATION,
                    authorization_phase="canary",
                    attempt_ordinal=1,
                )
                receipt_path = _persist_positive_receipt(fixture, binding)
                return AgentRun(
                    0,
                    False,
                    b"ok",
                    b"",
                    1,
                    1,
                    None,
                    invocation_started=True,
                    egress_receipt_path=receipt_path,
                )

            with mock.patch.object(
                CommandAdapter,
                "_run_e4_authorized",
                autospec=True,
                side_effect=execute,
            ) as invoked, mock.patch.object(
                transport_canary,
                "_utc_now",
                side_effect=[
                    "2026-08-11T00:00:00Z",
                    "2026-08-11T00:00:01Z",
                ],
            ):
                result = transport_canary.run_e4_transport_canary_v3(
                    **_candidate_values(fixture)
                )
            report = transport_canary.validate_e4_transport_canary_report_v3(
                json.loads(result.report_path.read_bytes())
            )
            receipt = transport_canary.validate_e4_transport_canary_receipt_v3(
                json.loads(result.receipt_path.read_bytes())
            )
        self.assertEqual(invoked.call_count, 1)
        self.assertEqual(result.authorization_phase, "canary")
        self.assertEqual(result.ledger_attempt_ordinal, 1)
        self.assertEqual(report["authorization_phase"], "canary")
        self.assertEqual(receipt["ledger_attempt_ordinal"], 1)
        self.assertIs(
            transport_canary.run_transport_canary,
            transport_canary.run_historical_e3_transport_canary_v2,
        )


if __name__ == "__main__":
    unittest.main()
