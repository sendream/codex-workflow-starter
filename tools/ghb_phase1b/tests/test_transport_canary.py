from __future__ import annotations

import json
import hashlib
import inspect
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import unittest
import uuid
from collections.abc import Mapping
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType
from unittest import mock

from tools.ghb_phase1b.adapter import (
    AgentRequest,
    AgentRun,
    AdapterError,
    AuthorizedCommandAdapter,
    CommandAdapter,
    _persist_outer_stderr_artifact,
)
from tools.ghb_phase1b import authority_deployment, completion_authority_service
from tools.ghb_phase1b import adapter as adapter_module
from tools.ghb_phase1b import generation_contract
from tools.ghb_phase1b import execution_ledger
from tools.ghb_phase1b.authorization import (
    dormant_e4_authorization_scope_digest,
    dormant_e4_packet_canonical_bytes,
    dormant_e4_packet_self_digest,
)
from tools.ghb_phase1b.codex_bridge import digest_codex_binary
from tools.ghb_phase1b.diagnostic_envelope import (
    build_bridge_failure_envelope,
    serialize_bridge_failure_envelope,
)
from tools.ghb_phase1b.failure_taxonomy import FailureEvidence
from tools.ghb_phase1b.frozen_inputs import stage_d_source_digest
from tools.ghb_phase1b.coordinator import _json_digest
from tools.ghb_phase1b.live_boundary import LiveRunPermit
from tools.ghb_phase1b.egress_guard import (
    EGRESS_GUARD_ID,
    EGRESS_GUARD_RECEIPT_RECORD_TYPE,
    EgressGuardError,
    _RECEIPT_COUNTER_FIELDS,
    _RECEIPT_LIMIT_FIELDS,
    egress_guard_receipt_digest,
    egress_guard_record,
)
from tools.ghb_phase1b.egress_receipt import (
    EgressAttemptBinding,
    EgressAttemptBindingV3,
    persist_egress_receipt_v3,
    persist_egress_receipt_v2,
)
from tools.ghb_phase1b.egress_guard import build_e4_guard_receipt_v3
from tools.ghb_phase1b.tests.test_authorization_packet import (
    DORMANT_E4_VERIFICATION_TIME,
    _dormant_packet_case,
)
from tools.ghb_phase1b.trial_evidence import allocate_trial_evidence_root
from tools.ghb_phase1b.generation_termination import (
    GenerationTerminatedError,
    assert_generation_open,
    generation_completion_path,
    validate_generation_termination_record,
)
import tools.ghb_phase1b.generation_termination as generation_termination
from tools.ghb_phase1b.transport_canary import (
    build_transport_canary_prompt,
    is_issued_transport_canary_receipt,
    load_transport_canary_receipt,
    parse_historical_transport_canary_receipt,
    parse_historical_transport_canary_report,
    persist_transport_canary_receipt,
    run_historical_e3_transport_canary_v2 as run_transport_canary,
    validate_historical_persisted_transport_canary_report,
    validate_dormant_e4_transport_canary_receipt,
    validate_dormant_e4_transport_canary_report,
    validate_e4_transport_canary_receipt_v3,
    validate_e4_transport_canary_report_v3,
    validate_persisted_transport_canary_report,
)
import tools.ghb_phase1b.transport_canary as transport_canary_module


GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
E4_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"


class _BehaviorMapping(Mapping[object, object]):
    def __init__(self) -> None:
        self.callbacks = 0

    def __getitem__(self, key: object) -> object:
        self.callbacks += 1
        raise KeyError(key)

    def __iter__(self):
        self.callbacks += 1
        return iter(())

    def __len__(self) -> int:
        self.callbacks += 1
        return 0


class _BehaviorString(str):
    callbacks = 0

    def __eq__(self, other: object) -> bool:
        type(self).callbacks += 1
        return super().__eq__(other)

    def __hash__(self) -> int:
        type(self).callbacks += 1
        return super().__hash__()

    def __str__(self) -> str:
        type(self).callbacks += 1
        return super().__str__()


class _BehaviorList(list[object]):
    callbacks = 0

    def __iter__(self):
        type(self).callbacks += 1
        return super().__iter__()


class _BehaviorDict(dict[str, object]):
    callbacks = 0

    def __iter__(self):
        type(self).callbacks += 1
        return super().__iter__()

    def __eq__(self, other: object) -> bool:
        type(self).callbacks += 1
        return super().__eq__(other)


class _TestCompletionAuthority:
    _test_only = True
    authority_id = "test-authority"
    algorithm = "test-detached-sha256-v1"
    _secret = b"test-only-completion-authority"

    def sign(self, payload: bytes) -> str:
        return hashlib.sha256(self._secret + payload).hexdigest()

    def verify(self, payload: bytes, signature: str) -> None:
        expected = hashlib.sha256(self._secret + payload).hexdigest()
        if signature != expected:
            raise ValueError("invalid test authority signature")

    def probe(self) -> None:
        return None

    def prepare(self, payload: bytes) -> str:
        return "transport-reservation-token"

    def commit(self, token: str, payload: bytes) -> str:
        if token != "transport-reservation-token":
            raise ValueError("reservation token drifted")
        return self.sign(payload)

    def abort(self, token: str, reason: bytes) -> None:
        if token != "transport-reservation-token" or not reason:
            raise ValueError("abort input drifted")


class _CommitFailCompletionAuthority(_TestCompletionAuthority):
    def commit(self, token: str, payload: bytes) -> str:
        raise ValueError("authority service restarted during commit")


def _candidate() -> bytes:
    return json.dumps(
        {
            "protocol_version": "stage-d-candidate-output-v1",
            "cases": [
                {"result": {"ack": "transport-only"}}
                for _ in range(4)
            ],
        },
        separators=(",", ":"),
    ).encode("utf-8")


def _dormant_e4_canary_report() -> dict[str, object]:
    value: dict[str, object] = {
        "record_type": "stage-d-transport-canary-v3",
        "schema_version": 3,
        "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e4",
        "authorization_id": "auth-e4-canary",
        "authorization_phase": "canary",
        "authorization_scope_digest": "sha256:" + "1" * 64,
        "single_use_nonce_digest": "sha256:" + "2" * 64,
        "model": "gpt-5.6-sol",
        "reasoning_effort": "high",
        "manifest_digest": "sha256:" + "3" * 64,
        "boundary_digest": "sha256:" + "4" * 64,
        "auth_route_contract_digest": "sha256:" + "5" * 64,
        "generation_phase_ledger_digest": "sha256:" + "6" * 64,
        "ledger_attempt_ordinal": 1,
        "egress_receipt_digest": "sha256:" + "7" * 64,
        "started_at_utc": "2026-08-09T00:00:00Z",
        "finished_at_utc": "2026-08-09T00:00:01Z",
        "passed": True,
        "attempt_count": 1,
        "model_call_count": 1,
        "failure_stage": None,
        "failure_code": None,
        "failure_retryable": None,
    }
    value["report_digest"] = _json_digest(value)
    return value


def _dormant_e4_canary_receipt() -> dict[str, object]:
    report = _dormant_e4_canary_report()
    value: dict[str, object] = {
        "record_type": "stage-d-transport-canary-receipt-v2",
        "schema_version": 2,
        "experiment_generation": report["experiment_generation"],
        "authorization_id": report["authorization_id"],
        "authorization_phase": report["authorization_phase"],
        "manifest_digest": report["manifest_digest"],
        "boundary_digest": report["boundary_digest"],
        "auth_route_contract_digest": report["auth_route_contract_digest"],
        "generation_phase_ledger_digest": report["generation_phase_ledger_digest"],
        "ledger_attempt_ordinal": report["ledger_attempt_ordinal"],
        "egress_receipt_digest": report["egress_receipt_digest"],
        "report_digest": report["report_digest"],
        "report_bytes_digest": "sha256:" + "8" * 64,
        "passed": report["passed"],
        "attempt_count": report["attempt_count"],
        "model_call_count": report["model_call_count"],
    }
    value["receipt_digest"] = _json_digest(value)
    return value


def _closed_egress_receipt(
    attempt_binding: object | None = None,
) -> dict[str, object]:
    limits = {
        "max_connections": 8,
        "max_concurrent_connections": 4,
        "max_bytes_per_connection": 16 * 1024 * 1024,
        "max_total_bytes": 64 * 1024 * 1024,
        "max_connection_seconds": 900,
        "shutdown_grace_seconds": 1,
    }
    counters = {field: 0 for field in _RECEIPT_COUNTER_FIELDS}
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
    receipt: dict[str, object] = {
        "record_type": EGRESS_GUARD_RECEIPT_RECORD_TYPE,
        "guard_id": EGRESS_GUARD_ID,
        "guard_instance_id": "sha256:" + "1" * 64,
        "experiment_generation": GENERATION,
        "authorization_id": "canary-approval",
        "authorization_scope_digest": "sha256:" + "e" * 64,
        "single_use_nonce_digest": "sha256:" + "2" * 64,
        "boundary_digest": "sha256:" + "3" * 64,
        "auth_route_contract_digest": "sha256:" + "4" * 64,
        "policy_digest": "sha256:" + "5" * 64,
        "state": "closed",
        "limits": limits,
        "counters": counters,
    }
    if attempt_binding is not None:
        for field in (
            "experiment_generation",
            "authorization_id",
            "authorization_scope_digest",
            "single_use_nonce_digest",
            "boundary_digest",
            "auth_route_contract_digest",
        ):
            receipt[field] = getattr(attempt_binding, field)
    receipt["self_digest"] = egress_guard_receipt_digest(receipt)
    return receipt


def _valid_auth_route() -> dict[str, object]:
    return {
        "record_type": "stage_d_auth_egress_route_contract_v1",
        "contract_id": "stage-d-chatgpt-route-v1",
        "experiment_generation": GENERATION,
        "provider_id": "openai",
        "endpoint_contract_digest": "sha256:" + "1" * 64,
        "auth_mode": "chatgpt",
        "auth_metadata_digest": (
            "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
        ),
        "provider_home_digest": "sha256:" + "2" * 64,
        "connect_host": "chatgpt.com",
        "connect_port": 443,
        "sni_host": "chatgpt.com",
        "path_observation": "/backend-api",
        "path_enforced": False,
        "credential_material": "excluded",
        "self_digest": (
            "sha256:8389165bc6585e33cb03d3428c67c077a35583b65e12b105877888ecd1833f8a"
        ),
    }


def _successful_run(
    request: AgentRequest | None = None, *, wall_ms: int = 3
) -> AgentRun:
    receipt = _closed_egress_receipt(
        request.attempt_binding if request is not None else None
    )
    receipt_path = None
    if request is not None:
        assert request.evidence_root is not None
        _persist_outer_stderr_artifact(request.evidence_root, b"")
        receipt_path, _artifact_digest = persist_egress_receipt_v2(
            request.evidence_root, receipt
        )
    return AgentRun(
        0,
        False,
        _candidate(),
        b"",
        wall_ms,
        None,
        None,
        egress_receipt=receipt,
        invocation_started=True,
        egress_receipt_path=receipt_path,
    )


def _with_outer_artifact(result: AgentRun):
    def run(request: AgentRequest) -> AgentRun:
        assert request.evidence_root is not None
        _persist_outer_stderr_artifact(request.evidence_root, result.stderr)
        return result

    return run


def _rederive_report_with_inner(
    report: dict[str, object], inner: dict[str, object]
) -> dict[str, object]:
    mutated = dict(report)
    mutated["inner_diagnostic"] = inner
    outcome = transport_canary_module.derive_canary_outcome(
        outer_process_fact=mutated["outer_process_fact"],
        inner_diagnostic=inner,
        receipt_status=mutated["egress_receipt_status"],
        postprocess_status=mutated["postprocess_status"],
    )
    mutated.update(outcome)
    if outcome["passed"] is True:
        mutated.update(
            {
                "failure_diagnostic": None,
                "failure_diagnostic_status": "none",
                "failure_diagnostic_closure": "not-applicable",
                "failure_summary_digest": None,
                "generation_termination_digest": None,
            }
        )
    else:
        diagnostic = {
            "stage": outcome["failure_stage"],
            "code": outcome["failure_code"],
            "retryable": outcome["failure_retryable"],
        }
        mutated.update(
            {
                "failure_diagnostic": diagnostic,
                "failure_diagnostic_status": "available",
                "failure_diagnostic_closure": "redacted-diagnostic-digest-bound",
                "failure_summary_digest": _json_digest(diagnostic),
                "generation_termination_digest": "sha256:" + "7" * 64,
            }
        )
    mutated["report_digest"] = _json_digest(
        {key: value for key, value in mutated.items() if key != "report_digest"}
    )
    return mutated


def _permit(generation: str = GENERATION) -> LiveRunPermit:
    registry_dir = Path(
        os.environ.get("GHB_STAGE_D_TERMINATION_ROOT", tempfile.gettempdir())
    )
    registry_dir.mkdir(mode=0o700, exist_ok=True)
    registry_dir.chmod(0o700)
    registry_path = registry_dir / ("transport-" + uuid.uuid4().hex + ".used")
    permit = object.__new__(LiveRunPermit)
    implementation_commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=Path.cwd(), text=True
    ).strip()
    approved_outer = Path(sys.executable).resolve()
    boundary = MappingProxyType(
        {
            "approved_argv": ("/usr/bin/true",),
            "approved_executable": str(approved_outer),
            "outer_executable_digest": digest_codex_binary(approved_outer),
            "source_root": str(Path.cwd()),
            "authorization_id": "canary-approval",
            "authorization_phase": "canary",
            "authorization_valid_from_utc": (datetime.now(timezone.utc) - timedelta(minutes=5)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "authorization_expires_at_utc": (datetime.now(timezone.utc) + timedelta(hours=1)).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "authorization_scope_digest": "sha256:" + "e" * 64,
            "single_use_nonce": "nonce-stage-d-canary-" + uuid.uuid4().hex,
            "replay_registry_path": str(registry_path),
            "predecessor_receipt_digest": None,
            "predecessor_review_digest": None,
            "experiment_generation": generation,
            "model": "gpt-5.6-sol",
            "reasoning_effort": "high",
            "auth_route_contract_digest": "sha256:" + "4" * 64,
            "implementation_commit": implementation_commit,
            "runtime_commit": implementation_commit,
            "stage_d_source_digest": stage_d_source_digest(Path.cwd()),
        }
    )
    object.__setattr__(permit, "boundary", boundary)
    object.__setattr__(permit, "boundary_digest", _json_digest(dict(boundary)))
    object.__setattr__(permit, "manifest_digest", "sha256:" + "b" * 64)
    object.__setattr__(permit, "source_commit", implementation_commit)
    object.__setattr__(permit, "stage_d_source_digest", stage_d_source_digest(Path.cwd()))
    object.__setattr__(permit, "preflight_digest", "sha256:" + "d" * 64)
    return permit


def _adapter(permit: LiveRunPermit) -> AuthorizedCommandAdapter:
    return AuthorizedCommandAdapter(
        CommandAdapter(
            ("/usr/bin/true",),
            allowed_environment=frozenset(),
            max_stdout_bytes=64 * 1024,
            max_stderr_bytes=64 * 1024,
            sandboxed=True,
        ),
        permit,
    )


def _e4_test_permit(
    root: Path,
    *,
    authorization_record_digest: str,
    ledger_header_digest: str,
    schedule_digest: str,
):
    authority_root = root / "authority"
    authority_root.mkdir(mode=0o700)
    authority = authority_deployment._TestCompletionAuthority(authority_root)
    head = authority.execution_anchor_current()["current_external_monotonic_head"]
    with mock.patch.object(
        completion_authority_service,
        "_utc_now",
        return_value=datetime(2026, 8, 11, 0, 0, tzinfo=timezone.utc),
    ):
        return authority_deployment._issue_e4_phase_permit_for_test(
            authority_contract_digest="sha256:" + "1" * 64,
            authority_current_head=head,
            authorization_phase="canary",
            authorization_record_digest=authorization_record_digest,
            expires_at_utc="2026-08-11T00:15:00Z",
            experiment_generation=E4_GENERATION,
            host_binding_digest="sha256:" + "2" * 64,
            ledger_header_digest=ledger_header_digest,
            schedule_digest=schedule_digest,
            authority=authority,
            allow_test_seam=True,
        )


def _e4_packet_and_permit(root: Path):
    packet, context, scope_digest = _dormant_packet_case("canary")
    canonical = dormant_e4_packet_canonical_bytes(
        packet,
        validation_context=context,
        expected_authorization_scope_digest=scope_digest,
        verification_time_utc=DORMANT_E4_VERIFICATION_TIME,
    )
    ledger_header = context["ledger_header"]
    assert type(ledger_header) is dict
    schedule_digest = str(ledger_header["schedule_digest"])
    permit = _e4_test_permit(
        root,
        authorization_record_digest=(
            "sha256:" + hashlib.sha256(canonical).hexdigest()
        ),
        ledger_header_digest=str(ledger_header["self_digest"]),
        schedule_digest=schedule_digest,
    )
    evidence_parent = root / "evidence"
    evidence_parent.mkdir(mode=0o700)
    evidence_root = allocate_trial_evidence_root(
        generation_root=evidence_parent,
        authorization_phase="canary",
        run_id="transport-e4",
        call_index=1,
        trial_id="stage-d-transport-canary",
    )
    return packet, context, scope_digest, schedule_digest, permit, evidence_root


def _reserve_e4_test_ledger(
    root: Path, *, permit, schedule_digest: str, evidence_root
) -> dict[str, object]:
    execution_ledger.create_execution_ledger(
        root=root,
        experiment_generation=E4_GENERATION,
        authorization_phase="canary",
        schedule_slots=(f"{E4_GENERATION}/canary/1",),
        schedule_digest=schedule_digest,
        permit_digest=None,
        generation_call_count_before_phase=0,
    )
    execution_ledger.open_execution_phase(
        root=root,
        experiment_generation=E4_GENERATION,
        authorization_phase="canary",
    )
    execution_ledger._reserve_attempt_for_test(
        root=root,
        experiment_generation=E4_GENERATION,
        authorization_phase="canary",
        slot_id=f"{E4_GENERATION}/canary/1",
        permit_digest=permit._permit_digest,
        evidence_root_digest=evidence_root.root_digest,
        allow_test_seam=True,
    )
    return execution_ledger.load_execution_ledger(
        root=root,
        experiment_generation=E4_GENERATION,
        authorization_phase="canary",
    )


class TransportCanaryTests(unittest.TestCase):
    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_explicit_historical_runner_ignores_mutable_live_selector_and_emits_v2(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw, mock.patch.object(
            generation_contract,
            "LIVE_SOL_HIGH_GENERATION",
            E4_GENERATION,
        ):
            root = Path(raw) / "historical"
            result = transport_canary_module.run_historical_e3_transport_canary_v2(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            receipt = json.loads(
                (root / "canary-receipt.json").read_text(encoding="utf-8")
            )
        self.assertTrue(result.passed)
        self.assertEqual(report["record_type"], "stage-d-transport-canary-v2")
        self.assertEqual(
            receipt["record_type"], "stage-d-transport-canary-receipt-v1"
        )
        self.assertEqual(report["experiment_generation"], GENERATION)

    def test_transport_runners_have_exact_generation_specific_interfaces(self) -> None:
        self.assertTrue(
            hasattr(transport_canary_module, "run_historical_e3_transport_canary_v2"),
            "explicit historical e3/v2 runner is missing",
        )
        self.assertTrue(
            hasattr(transport_canary_module, "run_e4_transport_canary_v3"),
            "real e4/v3 runner is missing",
        )
        historical = transport_canary_module.run_historical_e3_transport_canary_v2
        current = transport_canary_module.run_transport_canary
        e4 = transport_canary_module.run_e4_transport_canary_v3

        self.assertIs(current, e4)
        self.assertIsNot(current, historical)
        self.assertEqual(
            tuple(inspect.signature(historical).parameters),
            ("adapter", "permit", "root", "experiment_generation", "source_root"),
        )
        self.assertEqual(
            tuple(inspect.signature(e4).parameters),
            (
                "adapter",
                "phase_permit",
                "authorization_packet",
                "validation_context",
                "verification_time_utc",
                "lock_root",
                "ledger_root",
                "evidence_root",
                "source_root",
            ),
        )
        forbidden = {
            "experiment_generation",
            "attempt_ordinal",
            "authorization_scope_digest",
            "authorization_record_digest",
            "generation_phase_ledger_digest",
            "attempt_binding",
            "egress_receipt",
        }
        self.assertFalse(forbidden & set(inspect.signature(e4).parameters))

    def test_e4_runner_rejects_self_consistent_alternate_packet_before_effects(self) -> None:
        self.assertTrue(
            hasattr(transport_canary_module, "run_e4_transport_canary_v3"),
            "real e4/v3 runner is missing",
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (
                packet,
                context,
                _scope_digest,
                _schedule_digest,
                permit,
                evidence_root,
            ) = _e4_packet_and_permit(root)
            alternate = dict(packet)
            alternate["authorization_id"] = "self-consistent-but-unsealed"
            alternate["authorization_scope_digest"] = (
                dormant_e4_authorization_scope_digest(alternate)
            )
            alternate["self_digest"] = dormant_e4_packet_self_digest(alternate)
            adapter = CommandAdapter(
                ("/usr/bin/true",),
                allowed_environment=frozenset(),
                max_stdout_bytes=1024,
                max_stderr_bytes=1024,
                sandboxed=True,
            )
            with mock.patch.object(
                transport_canary_module, "load_execution_ledger", create=True
            ) as loaded, mock.patch.object(
                CommandAdapter, "_run_e4_authorized", autospec=True
            ) as invoked, mock.patch.object(
                transport_canary_module, "commit_attempt", create=True
            ) as committed, mock.patch.object(
                transport_canary_module, "persist_egress_receipt_v3", create=True
            ) as persisted:
                with self.assertRaises(ValueError):
                    transport_canary_module.run_e4_transport_canary_v3(
                        adapter=adapter,
                        phase_permit=permit,
                        authorization_packet=alternate,
                        validation_context=context,
                        verification_time_utc="2026-08-09T00:08:00Z",
                        lock_root=root,
                        ledger_root=root,
                        evidence_root=evidence_root,
                        source_root=Path.cwd(),
                    )
            self.assertEqual(loaded.call_count, 0)
            self.assertEqual(invoked.call_count, 0)
            self.assertEqual(committed.call_count, 0)
            self.assertEqual(persisted.call_count, 0)

    def test_e4_runner_commits_reserved_ordinal_once_and_persists_three_records(self) -> None:
        self.assertTrue(
            hasattr(transport_canary_module, "run_e4_transport_canary_v3"),
            "real e4/v3 runner is missing",
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (
                packet,
                context,
                _scope_digest,
                schedule_digest,
                permit,
                evidence_root,
            ) = _e4_packet_and_permit(root)
            ledger = _reserve_e4_test_ledger(
                root,
                permit=permit,
                schedule_digest=schedule_digest,
                evidence_root=evidence_root,
            )
            reserved_digest = str(ledger["self_digest"])
            adapter = CommandAdapter(
                ("/usr/bin/true",),
                allowed_environment=frozenset(),
                max_stdout_bytes=1024,
                max_stderr_bytes=1024,
                sandboxed=True,
            )

            def execute(_adapter, request, **values):
                binding = request.attempt_binding
                self.assertIsInstance(binding, EgressAttemptBindingV3)
                self.assertEqual(
                    binding.reserved_generation_phase_ledger_digest,
                    reserved_digest,
                )
                self.assertIs(values["phase_permit"], permit)
                execution_ledger.mark_invocation_started(
                    root=root,
                    experiment_generation=E4_GENERATION,
                    authorization_phase="canary",
                    attempt_ordinal=1,
                )
                receipt = build_e4_guard_receipt_v3(
                    auth_route_contract=context["route_contract"],
                    attempt_binding=binding,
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
                receipt_path, _artifact_digest = persist_egress_receipt_v3(
                    evidence_root.root, receipt
                )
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
                transport_canary_module,
                "commit_attempt",
                wraps=execution_ledger.commit_attempt,
            ) as committed, mock.patch.object(
                transport_canary_module,
                "reserve_first_e4_attempt",
                create=True,
            ) as reserved, mock.patch.object(
                transport_canary_module,
                "_utc_now",
                side_effect=[
                    "2026-08-11T00:00:00Z",
                    "2026-08-11T00:00:01Z",
                ],
            ):
                result = transport_canary_module.run_e4_transport_canary_v3(
                    adapter=adapter,
                    phase_permit=permit,
                    authorization_packet=packet,
                    validation_context=context,
                    verification_time_utc="2026-08-09T00:08:00Z",
                    lock_root=root,
                    ledger_root=root,
                    evidence_root=evidence_root,
                    source_root=Path.cwd(),
                )

            committed_ledger = execution_ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4_GENERATION,
                authorization_phase="canary",
            )
            committed_digest = str(committed_ledger["self_digest"])
            self.assertTrue(result.passed)
            self.assertEqual(invoked.call_count, 1)
            self.assertEqual(committed.call_count, 1)
            self.assertEqual(reserved.call_count, 0)
            commit_values = committed.call_args.kwargs
            self.assertEqual(commit_values["attempt_ordinal"], 1)
            self.assertIs(commit_values["invocation_started"], True)
            self.assertIs(commit_values["popen_attempted"], True)
            self.assertEqual(committed_ledger["attempts"][0]["state"], "committed")
            self.assertEqual(
                committed_ledger["attempts"][0]["receipt_digest"],
                commit_values["receipt_digest"],
            )
            report_path = evidence_root.root / "canary-report-v3.json"
            receipt_path = evidence_root.root / "canary-receipt-v2.json"
            egress_path = evidence_root.root / "egress" / "guard-receipt-v3.json"
            report = validate_e4_transport_canary_report_v3(
                json.loads(report_path.read_text(encoding="utf-8"))
            )
            receipt = validate_e4_transport_canary_receipt_v3(
                json.loads(receipt_path.read_text(encoding="utf-8"))
            )
            egress = json.loads(egress_path.read_text(encoding="utf-8"))
            self.assertEqual(
                egress["reserved_generation_phase_ledger_digest"],
                reserved_digest,
            )
            self.assertEqual(
                report["generation_phase_ledger_digest"], committed_digest
            )
            self.assertEqual(
                receipt["generation_phase_ledger_digest"], committed_digest
            )
            self.assertEqual(
                report["egress_receipt_digest"],
                "sha256:" + hashlib.sha256(egress_path.read_bytes()).hexdigest(),
            )

    def test_e4_runner_commits_preflight_failure_without_count_or_retry(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (
                packet,
                context,
                _scope_digest,
                schedule_digest,
                permit,
                evidence_root,
            ) = _e4_packet_and_permit(root)
            ledger = _reserve_e4_test_ledger(
                root,
                permit=permit,
                schedule_digest=schedule_digest,
                evidence_root=evidence_root,
            )
            reserved_digest = str(ledger["self_digest"])
            adapter = CommandAdapter(
                (
                    sys.executable,
                    str(Path.cwd() / "tools" / "ghb_phase1b" / "codex_bridge.py"),
                ),
                allowed_environment=frozenset(),
                max_stdout_bytes=1024,
                max_stderr_bytes=1024,
                sandboxed=True,
            )

            with mock.patch.object(
                adapter_module,
                "validate_live_bridge_argv",
                side_effect=adapter_module.BridgeError("bridge invalid"),
            ) as validated, mock.patch.object(
                adapter_module,
                "mark_invocation_started",
            ) as marked, mock.patch.object(
                adapter_module.subprocess,
                "Popen",
            ) as spawned, mock.patch.object(
                transport_canary_module,
                "commit_attempt",
                wraps=execution_ledger.commit_attempt,
            ) as committed, mock.patch.object(
                transport_canary_module,
                "reserve_first_e4_attempt",
                create=True,
            ) as reserved, mock.patch.object(
                transport_canary_module,
                "_utc_now",
                side_effect=[
                    "2026-08-11T00:00:00Z",
                    "2026-08-11T00:00:01Z",
                ],
            ):
                result = transport_canary_module.run_e4_transport_canary_v3(
                    adapter=adapter,
                    phase_permit=permit,
                    authorization_packet=packet,
                    validation_context=context,
                    verification_time_utc="2026-08-09T00:08:00Z",
                    lock_root=root,
                    ledger_root=root,
                    evidence_root=evidence_root,
                    source_root=Path.cwd(),
                )

            committed_ledger = execution_ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4_GENERATION,
                authorization_phase="canary",
            )
            attempt = committed_ledger["attempts"][0]
            self.assertFalse(result.passed)
            self.assertEqual(result.model_call_count, 0)
            self.assertNotEqual(
                result.generation_phase_ledger_digest, reserved_digest
            )
            self.assertEqual(validated.call_count, 1)
            self.assertEqual(marked.call_count, 0)
            self.assertEqual(spawned.call_count, 0)
            self.assertEqual(committed.call_count, 1)
            self.assertEqual(reserved.call_count, 0)
            self.assertIs(attempt["invocation_started"], False)
            self.assertIs(attempt["popen_attempted"], False)
            self.assertEqual(attempt["outcome"], "infrastructure_failure")
            self.assertEqual(attempt["failure_stage"], "pre-popen")
            self.assertIsNone(attempt["receipt_digest"])
            report = validate_e4_transport_canary_report_v3(
                json.loads(result.report_path.read_text(encoding="utf-8"))
            )
            receipt = validate_e4_transport_canary_receipt_v3(
                json.loads(result.receipt_path.read_text(encoding="utf-8"))
            )
            self.assertIs(report["passed"], False)
            self.assertEqual(report["model_call_count"], 0)
            self.assertIs(receipt["passed"], False)
            self.assertTrue(result.egress_receipt_path.is_file())

    def test_e4_runner_rejects_reserved_slot_binding_drift_before_workspace(self) -> None:
        mutations = (
            ("ordinal", lambda value: value["attempts"][0].update(attempt_ordinal=2)),
            (
                "slot",
                lambda value: value["attempts"][0].update(
                    slot_id=f"{E4_GENERATION}/screen/1"
                ),
            ),
            (
                "evidence",
                lambda value: value["attempts"][0].update(
                    evidence_root_digest="sha256:" + "6" * 64
                ),
            ),
            (
                "permit",
                lambda value: value.update(permit_digest="sha256:" + "7" * 64),
            ),
            (
                "schedule",
                lambda value: value.update(schedule_digest="sha256:" + "8" * 64),
            ),
            (
                "already-started",
                lambda value: value["attempts"][0].update(invocation_started=True),
            ),
        )
        for label, mutate in mutations:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as raw:
                root = Path(raw)
                (
                    packet,
                    context,
                    _scope_digest,
                    schedule_digest,
                    permit,
                    evidence_root,
                ) = _e4_packet_and_permit(root)
                ledger = _reserve_e4_test_ledger(
                    root,
                    permit=permit,
                    schedule_digest=schedule_digest,
                    evidence_root=evidence_root,
                )
                candidate = json.loads(json.dumps(ledger))
                mutate(candidate)
                adapter = CommandAdapter(
                    ("/usr/bin/true",),
                    allowed_environment=frozenset(),
                    max_stdout_bytes=1024,
                    max_stderr_bytes=1024,
                    sandboxed=True,
                )
                with mock.patch.object(
                    transport_canary_module,
                    "load_execution_ledger",
                    return_value=candidate,
                ), mock.patch.object(
                    CommandAdapter, "_run_e4_authorized", autospec=True
                ) as invoked, mock.patch.object(
                    transport_canary_module, "commit_attempt"
                ) as committed:
                    with self.assertRaises(ValueError):
                        transport_canary_module.run_e4_transport_canary_v3(
                            adapter=adapter,
                            phase_permit=permit,
                            authorization_packet=packet,
                            validation_context=context,
                            verification_time_utc="2026-08-09T00:08:00Z",
                            lock_root=root,
                            ledger_root=root,
                            evidence_root=evidence_root,
                            source_root=Path.cwd(),
                        )
                self.assertEqual(invoked.call_count, 0)
                self.assertEqual(committed.call_count, 0)
                self.assertFalse((evidence_root.root / "workspace").exists())

    def test_e4_runner_counts_started_failure_and_commits_without_retry(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            (
                packet,
                context,
                _scope_digest,
                schedule_digest,
                permit,
                evidence_root,
            ) = _e4_packet_and_permit(root)
            _reserve_e4_test_ledger(
                root,
                permit=permit,
                schedule_digest=schedule_digest,
                evidence_root=evidence_root,
            )
            adapter = CommandAdapter(
                ("/usr/bin/true",),
                allowed_environment=frozenset(),
                max_stdout_bytes=1024,
                max_stderr_bytes=1024,
                sandboxed=True,
            )

            def fail_after_mark(_adapter, request, **_values):
                binding = request.attempt_binding
                execution_ledger.mark_invocation_started(
                    root=root,
                    experiment_generation=E4_GENERATION,
                    authorization_phase="canary",
                    attempt_ordinal=1,
                )
                receipt = build_e4_guard_receipt_v3(
                    auth_route_contract=context["route_contract"],
                    attempt_binding=binding,
                )
                receipt_path, _artifact_digest = persist_egress_receipt_v3(
                    evidence_root.root, receipt
                )
                return AgentRun(
                    None,
                    False,
                    b"",
                    b"popen failed",
                    0,
                    None,
                    "infra",
                    "launch",
                    "process_launch_failed",
                    "sha256:" + "9" * 64,
                    False,
                    invocation_started=True,
                    egress_receipt_path=receipt_path,
                )

            with mock.patch.object(
                CommandAdapter,
                "_run_e4_authorized",
                autospec=True,
                side_effect=fail_after_mark,
            ) as invoked, mock.patch.object(
                transport_canary_module,
                "commit_attempt",
                wraps=execution_ledger.commit_attempt,
            ) as committed, mock.patch.object(
                transport_canary_module,
                "reserve_first_e4_attempt",
                create=True,
            ) as reserved, mock.patch.object(
                transport_canary_module,
                "_utc_now",
                side_effect=[
                    "2026-08-11T00:00:00Z",
                    "2026-08-11T00:00:01Z",
                ],
            ):
                result = transport_canary_module.run_e4_transport_canary_v3(
                    adapter=adapter,
                    phase_permit=permit,
                    authorization_packet=packet,
                    validation_context=context,
                    verification_time_utc="2026-08-09T00:08:00Z",
                    lock_root=root,
                    ledger_root=root,
                    evidence_root=evidence_root,
                    source_root=Path.cwd(),
                )

            final = execution_ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4_GENERATION,
                authorization_phase="canary",
            )
            attempt = final["attempts"][0]
            self.assertFalse(result.passed)
            self.assertEqual(result.model_call_count, 1)
            self.assertEqual(invoked.call_count, 1)
            self.assertEqual(committed.call_count, 1)
            self.assertEqual(reserved.call_count, 0)
            self.assertIs(attempt["invocation_started"], True)
            self.assertIs(attempt["popen_attempted"], True)
            self.assertEqual(attempt["outcome"], "infrastructure_failure")
            self.assertEqual(final["conservative_model_call_count"], 1)
            self.assertIsNotNone(attempt["receipt_digest"])

    def test_e4_transport_validators_never_construct_historical_v2_binding(self) -> None:
        report = _dormant_e4_canary_report()
        receipt = _dormant_e4_canary_receipt()
        with mock.patch.object(
            transport_canary_module,
            "EgressAttemptBinding",
            return_value=object(),
        ) as historical_binding:
            self.assertEqual(validate_e4_transport_canary_report_v3(report), report)
            self.assertEqual(
                validate_e4_transport_canary_receipt_v3(receipt), receipt
            )
            historical_report = dict(report)
            historical_report["experiment_generation"] = (
                "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
            )
            historical_report["report_digest"] = _json_digest(
                {
                    key: item
                    for key, item in historical_report.items()
                    if key != "report_digest"
                }
            )
            with self.assertRaises(ValueError):
                validate_e4_transport_canary_report_v3(historical_report)
            historical_receipt = dict(receipt)
            historical_receipt["experiment_generation"] = (
                "ghb-stage-d-g10-gpt-5p6-sol-high-e3"
            )
            historical_receipt["receipt_digest"] = _json_digest(
                {
                    key: item
                    for key, item in historical_receipt.items()
                    if key != "receipt_digest"
                }
            )
            with self.assertRaises(ValueError):
                validate_e4_transport_canary_receipt_v3(historical_receipt)
        self.assertEqual(historical_binding.call_count, 0)

    def test_dormant_e4_report_v3_and_receipt_v2_are_pure_closed_records(self) -> None:
        report = _dormant_e4_canary_report()
        receipt = _dormant_e4_canary_receipt()

        self.assertEqual(validate_dormant_e4_transport_canary_report(report), report)
        self.assertEqual(validate_dormant_e4_transport_canary_receipt(receipt), receipt)
        for validator, baseline, digest_field in (
            (validate_dormant_e4_transport_canary_report, report, "report_digest"),
            (validate_dormant_e4_transport_canary_receipt, receipt, "receipt_digest"),
        ):
            with self.subTest(validator=validator.__name__, mutation="extra"):
                candidate = dict(baseline)
                candidate["execution_allowed"] = True
                candidate[digest_field] = _json_digest(
                    {key: item for key, item in candidate.items() if key != digest_field}
                )
                with self.assertRaises(ValueError):
                    validator(candidate)
            with self.subTest(validator=validator.__name__, mutation="pass-without-call"):
                candidate = dict(baseline)
                candidate["model_call_count"] = 0
                candidate[digest_field] = _json_digest(
                    {key: item for key, item in candidate.items() if key != digest_field}
                )
                with self.assertRaises(ValueError):
                    validator(candidate)
            with self.subTest(validator=validator.__name__, mutation="digest"):
                candidate = dict(baseline)
                candidate[digest_field] = "sha256:" + "0" * 64
                with self.assertRaises(ValueError):
                    validator(candidate)
            with self.subTest(validator=validator.__name__, mutation="ordinal"):
                candidate = dict(baseline)
                candidate["ledger_attempt_ordinal"] = 2
                candidate[digest_field] = _json_digest(
                    {key: item for key, item in candidate.items() if key != digest_field}
                )
                with self.assertRaises(ValueError):
                    validator(candidate)

    def test_dormant_canary_parsers_reject_behavior_bearing_json_without_callbacks(self) -> None:
        for validator, baseline in (
            (validate_dormant_e4_transport_canary_report, _dormant_e4_canary_report()),
            (validate_dormant_e4_transport_canary_receipt, _dormant_e4_canary_receipt()),
        ):
            _BehaviorDict.callbacks = 0
            hostile = _BehaviorDict(baseline)
            with self.subTest(validator=validator.__name__):
                with self.assertRaises(ValueError):
                    validator(hostile)
                self.assertEqual(_BehaviorDict.callbacks, 0)

    def setUp(self) -> None:
        self._termination_root = tempfile.TemporaryDirectory()
        self._termination_env = mock.patch.dict(
            os.environ,
            {"GHB_STAGE_D_TERMINATION_ROOT": self._termination_root.name},
        )
        self._termination_env.start()
        self.addCleanup(self._termination_env.stop)
        self.addCleanup(self._termination_root.cleanup)
        self._authority_patch = mock.patch.object(
            generation_termination,
            "authority_root",
            return_value=Path(self._termination_root.name),
        )
        self._authority_patch.start()
        self.addCleanup(self._authority_patch.stop)
        self._completion_authority_patch = mock.patch.object(
            generation_termination,
            "get_completion_authority",
            return_value=_TestCompletionAuthority(),
        )
        self._completion_authority_patch.start()
        self.addCleanup(self._completion_authority_patch.stop)
        self._tree_patch = mock.patch(
            "tools.ghb_phase1b.adapter.assert_benchmark_tree_unchanged"
        )
        self._stage_patch = mock.patch(
            "tools.ghb_phase1b.adapter.stage_d_source_digest",
            return_value=stage_d_source_digest(Path.cwd()),
        )
        self._outer_patch = mock.patch(
            "tools.ghb_phase1b.adapter.digest_codex_binary",
            return_value=digest_codex_binary(Path(sys.executable).resolve()),
        )
        self._tree_patch.start()
        self._stage_patch.start()
        self._outer_patch.start()
        expected_receipt = _closed_egress_receipt()
        self._real_expected_receipt_contract = (
            transport_canary_module._expected_egress_receipt_contract
        )
        self._receipt_expectation_patch = mock.patch.object(
            transport_canary_module,
            "_expected_egress_receipt_contract",
            return_value=(
                expected_receipt["policy_digest"],
                dict(expected_receipt["limits"]),
            ),
        )
        self._receipt_expectation_patch.start()
        self.addCleanup(self._tree_patch.stop)
        self.addCleanup(self._stage_patch.stop)
        self.addCleanup(self._outer_patch.stop)
        self.addCleanup(self._receipt_expectation_patch.stop)

    def test_prompt_is_four_case_rpc_without_benchmark_labels(self) -> None:
        value = json.loads(build_transport_canary_prompt(generation=GENERATION))
        self.assertEqual(value["protocol_version"], "stage-d-task-bundle-v1")
        self.assertEqual(len(value["cases"]), 4)
        self.assertTrue(all(case["channel_mode"] == "rpc" for case in value["cases"]))
        payload = json.dumps(value, sort_keys=True)
        self.assertNotIn("known_good", payload)
        self.assertNotIn("known_bad", payload)
        self.assertNotIn("arm", payload)

    def test_agent_run_defaults_to_not_started(self) -> None:
        value = AgentRun(0, False, b"", b"", 0, None, None)
        self.assertFalse(value.invocation_started)

    def test_outer_stderr_artifact_is_atomic_exact_and_no_clobber(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            root.mkdir(mode=0o700)
            path, digest = _persist_outer_stderr_artifact(root, b"bounded-stderr")
            self.assertEqual(path, root / "outer-stderr.bin")
            self.assertEqual(path.read_bytes(), b"bounded-stderr")
            self.assertEqual(
                digest,
                "sha256:" + hashlib.sha256(b"bounded-stderr").hexdigest(),
            )
            with self.assertRaises(AdapterError):
                _persist_outer_stderr_artifact(root, b"replacement")
            self.assertEqual(path.read_bytes(), b"bounded-stderr")

    def test_outer_stderr_publish_rejects_path_swap_and_cleans_only_owned_inode(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            root.mkdir(mode=0o700)
            attacker = root / "attacker.bin"
            attacker.write_bytes(b"attacker-controlled")
            attacker.chmod(0o600)
            real_stat = os.stat
            final_observations = 0

            def swap_after_observation(
                path: object, *args: object, **kwargs: object
            ) -> os.stat_result:
                nonlocal final_observations
                observed = real_stat(path, *args, **kwargs)
                if path == "outer-stderr.bin":
                    final_observations += 1
                    if final_observations == 1:
                        os.rename(
                            "attacker.bin",
                            "outer-stderr.bin",
                            src_dir_fd=kwargs.get("dir_fd"),
                            dst_dir_fd=kwargs.get("dir_fd"),
                        )
                return observed

            with mock.patch.object(os, "stat", side_effect=swap_after_observation):
                with self.assertRaises(AdapterError):
                    _persist_outer_stderr_artifact(root, b"trusted")
            self.assertEqual((root / "outer-stderr.bin").read_bytes(), b"attacker-controlled")

    def test_outer_stderr_reader_rejects_path_swap_after_fd_read(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            root.mkdir(mode=0o700)
            _persist_outer_stderr_artifact(root, b"trusted")
            replacement = root / "replacement.bin"
            replacement.write_bytes(b"attacker")
            replacement.chmod(0o600)
            run = AgentRun(2, False, b"", b"trusted", 1, None, "candidate")
            root_stat = root.stat()
            real_read = os.read
            swapped = False

            def swap_after_read(fd: int, size: int) -> bytes:
                nonlocal swapped
                chunk = real_read(fd, size)
                if chunk and not swapped:
                    swapped = True
                    os.link(
                        root / "outer-stderr.bin",
                        root / "original-preserved.bin",
                    )
                    os.replace(replacement, root / "outer-stderr.bin")
                return chunk

            with mock.patch.object(os, "read", side_effect=swap_after_read):
                with self.assertRaises(ValueError):
                    transport_canary_module._read_outer_stderr_artifact(
                        run,
                        root=root,
                        expected_root_identity=(root_stat.st_dev, root_stat.st_ino),
                    )

    def test_receipt_validation_uses_independent_expected_policy_and_limits(
        self,
    ) -> None:
        permit = _permit()
        boundary = permit.boundary
        binding = EgressAttemptBinding(
            experiment_generation=GENERATION,
            authorization_id=str(boundary["authorization_id"]),
            authorization_scope_digest=str(boundary["authorization_scope_digest"]),
            single_use_nonce_digest=(
                "sha256:"
                + hashlib.sha256(str(boundary["single_use_nonce"]).encode()).hexdigest()
            ),
            boundary_digest=permit.boundary_digest,
            auth_route_contract_digest=str(boundary["auth_route_contract_digest"]),
        )
        expected = _closed_egress_receipt(binding)
        expected_limits = dict(expected["limits"])
        drifted = _closed_egress_receipt(binding)
        drifted["policy_digest"] = "sha256:" + "6" * 64
        drifted_limits = dict(drifted["limits"])
        drifted_limits["max_connections"] += 1
        drifted["limits"] = drifted_limits
        drifted["self_digest"] = egress_guard_receipt_digest(drifted)
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            root.mkdir(mode=0o700)
            _persist_outer_stderr_artifact(root, b"")
            receipt_path, _digest_value = persist_egress_receipt_v2(root, drifted)
            run = AgentRun(
                0,
                False,
                _candidate(),
                b"",
                1,
                None,
                None,
                invocation_started=True,
                egress_receipt_path=receipt_path,
            )
            root_stat = root.stat()
            with self.assertRaises(EgressGuardError):
                transport_canary_module._validate_canary_egress_receipt(
                    run,
                    root=root,
                    expected_root_identity=(root_stat.st_dev, root_stat.st_ino),
                    expected_binding=binding,
                    expected_policy_digest=str(expected["policy_digest"]),
                    expected_limits=expected_limits,
                )

    def test_expected_receipt_contract_is_rebuilt_from_permit_route(self) -> None:
        route = _valid_auth_route()
        policy = egress_guard_record(auth_route_contract=route)
        host_socket = policy["host_socket"]
        assert type(host_socket) is dict
        base = _permit()
        boundary = dict(base.boundary)
        entrypoint = Path.cwd() / "tools" / "ghb_phase1b" / "codex_bridge.py"
        boundary.update(
            {
                "approved_argv": (str(Path(sys.executable).resolve()), str(entrypoint)),
                "approved_executable": str(Path(sys.executable).resolve()),
                "source_root": str(Path.cwd()),
                "auth_route_contract_digest": route["self_digest"],
            }
        )
        permit = object.__new__(LiveRunPermit)
        object.__setattr__(permit, "boundary", MappingProxyType(boundary))
        runtime = mock.Mock()
        runtime.auth_route_contract.return_value = route
        with mock.patch.object(
            transport_canary_module,
            "validate_live_bridge_argv",
            return_value=runtime,
        ) as validate:
            policy_digest, limits = self._real_expected_receipt_contract(permit)
        self.assertEqual(policy_digest, policy["self_digest"])
        self.assertEqual(
            limits,
            {field: host_socket[field] for field in _RECEIPT_LIMIT_FIELDS},
        )
        validate.assert_called_once_with(
            boundary["approved_argv"],
            approved_executable=boundary["approved_executable"],
            expected_entrypoint=entrypoint.resolve(),
        )

    def test_report_validators_reject_behavior_objects_before_callbacks(self) -> None:
        hostile_mapping = _BehaviorMapping()
        with self.assertRaises(ValueError):
            validate_persisted_transport_canary_report(
                hostile_mapping,
                artifact_root=Path("/not-observed"),
            )
        self.assertEqual(hostile_mapping.callbacks, 0)

        historical = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json"
            ).read_text(encoding="utf-8")
        )
        _BehaviorString.callbacks = 0
        historical["record_type"] = _BehaviorString(historical["record_type"])
        with self.assertRaises(ValueError):
            validate_historical_persisted_transport_canary_report(historical)
        self.assertEqual(_BehaviorString.callbacks, 0)

        with mock.patch.object(
            AuthorizedCommandAdapter,
            "run",
            side_effect=_successful_run,
        ):
            permit = _permit()
            with tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / "canary"
                run_transport_canary(
                    adapter=_adapter(permit),
                    permit=permit,
                    root=root,
                    experiment_generation=GENERATION,
                    source_root=Path.cwd(),
                )
                report = json.loads(
                    (root / "canary-report.json").read_text(encoding="utf-8")
                )
                _BehaviorList.callbacks = 0
                conflict = dict(report["evidence_conflict"])
                conflict["reason_codes"] = _BehaviorList(
                    conflict["reason_codes"]
                )
                report["evidence_conflict"] = conflict
                with self.assertRaises(ValueError):
                    validate_persisted_transport_canary_report(
                        report,
                        artifact_root=root,
                    )
                self.assertEqual(_BehaviorList.callbacks, 0)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_e3_success_report_binds_outer_inner_conflict_and_receipt_facts(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            outer_stderr_exists = (root / "outer-stderr.bin").is_file()
        self.assertTrue(result.passed)
        self.assertEqual(report["record_type"], "stage-d-transport-canary-v2")
        self.assertEqual(
            report["outer_process_fact"],
            {
                "return_code": 0,
                "timed_out": False,
                "overflow": False,
                "stderr_byte_count": 0,
                "stderr_digest": "sha256:" + hashlib.sha256(b"").hexdigest(),
            },
        )
        self.assertEqual(
            report["inner_diagnostic"],
            {"status": "absent", "envelope": None, "reason_codes": []},
        )
        self.assertEqual(
            report["evidence_conflict"],
            {"status": "none", "reason_codes": []},
        )
        self.assertEqual(report["failure_derivation"], None)
        self.assertEqual(report["egress_receipt_status"], "positive")
        self.assertEqual(
            report["egress_artifact_file_digest"], report["egress_receipt_digest"]
        )
        self.assertTrue(outer_stderr_exists)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_e3_accepts_inner_envelope_without_reclassifying_bridge_stderr_text(
        self, run: mock.Mock
    ) -> None:
        envelope = build_bridge_failure_envelope(
            FailureEvidence(
                "authentication",
                "authentication_rejected",
                False,
                1,
                0,
                "sha256:" + hashlib.sha256(b"").hexdigest(),
            )
        )
        stderr = serialize_bridge_failure_envelope(envelope)

        def failed(request: AgentRequest) -> AgentRun:
            successful = _successful_run(request)
            assert request.evidence_root is not None
            (request.evidence_root / "outer-stderr.bin").unlink()
            _persist_outer_stderr_artifact(request.evidence_root, stderr)
            return AgentRun(
                2,
                False,
                b"",
                stderr,
                3,
                None,
                "candidate",
                invocation_started=True,
                egress_receipt_path=successful.egress_receipt_path,
            )

        run.side_effect = failed
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
        self.assertFalse(result.passed)
        self.assertEqual(report["failure_derivation"], "accepted_inner")
        self.assertEqual(
            (result.failure_stage, result.failure_code, result.failure_retryable),
            ("authentication", "authentication_rejected", False),
        )
        self.assertEqual(report["inner_diagnostic"]["status"], "accepted")

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_e3_rejected_inner_uses_closed_outer_fallback_not_stderr_text(
        self, run: mock.Mock
    ) -> None:
        stderr = b"api key SECRET must never influence classification"

        def failed(request: AgentRequest) -> AgentRun:
            successful = _successful_run(request)
            assert request.evidence_root is not None
            (request.evidence_root / "outer-stderr.bin").unlink()
            _persist_outer_stderr_artifact(request.evidence_root, stderr)
            return AgentRun(
                2,
                False,
                b"",
                stderr,
                3,
                None,
                "candidate",
                "authentication",
                "authentication_rejected",
                None,
                False,
                invocation_started=True,
                egress_receipt_path=successful.egress_receipt_path,
            )

        run.side_effect = failed
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["failure_derivation"], "outer_fallback")
        self.assertEqual(report["inner_diagnostic"]["status"], "rejected")
        self.assertEqual(
            (result.failure_stage, result.failure_code, result.failure_retryable),
            ("provider", "unknown_nonzero_exit", False),
        )

    def test_live_v2_and_historical_v1_reports_have_separate_validators(self) -> None:
        historical = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json"
            ).read_text(encoding="utf-8")
        )
        validate_historical_persisted_transport_canary_report(
            historical,
            expected_source_digest=historical["stage_d_source_digest"],
            expected_verification_source_digest=historical["verification_source_digest"],
        )
        with self.assertRaises(ValueError):
            validate_persisted_transport_canary_report(
                historical,
                artifact_root=Path("/not-observed"),
                expected_source_digest=historical["stage_d_source_digest"],
            )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_v2_report_rejects_self_consistent_malformed_evidence_objects(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
        malformed_outer = dict(report["outer_process_fact"])
        malformed_outer["producer_status"] = "pass"
        diagnostic = {
            "stage": "provider",
            "code": "unknown_nonzero_exit",
            "retryable": False,
        }
        report.update(
            {
                "passed": False,
                "outer_process_fact": malformed_outer,
                "evidence_conflict": {
                    "status": "conflict",
                    "reason_codes": ["unclassified_evidence_tuple"],
                },
                "failure_derivation": "evidence_conflict",
                "failure_stage": "provider",
                "failure_code": "unknown_nonzero_exit",
                "failure_retryable": False,
                "failure_diagnostic": diagnostic,
                "failure_diagnostic_status": "available",
                "failure_diagnostic_closure": "redacted-diagnostic-digest-bound",
                "failure_summary_digest": _json_digest(diagnostic),
                "generation_termination_digest": "sha256:" + "1" * 64,
            }
        )
        report["report_digest"] = _json_digest(
            {key: value for key, value in report.items() if key != "report_digest"}
        )
        with self.assertRaises(ValueError):
            validate_persisted_transport_canary_report(report, artifact_root=root)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_v2_validator_recomputes_outer_fact_from_bound_artifact(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            outer = dict(report["outer_process_fact"])
            outer["stderr_byte_count"] = 1
            outer["stderr_digest"] = (
                "sha256:" + hashlib.sha256(b"x").hexdigest()
            )
            report["outer_process_fact"] = outer
            report["report_digest"] = _json_digest(
                {key: value for key, value in report.items() if key != "report_digest"}
            )
            with self.assertRaises(ValueError):
                validate_persisted_transport_canary_report(
                    report,
                    artifact_root=root,
                )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_v2_validator_rejects_json_equal_outer_type_drift(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            for field, drifted in (
                ("return_code", False),
                ("timed_out", 0),
                ("overflow", 0),
                ("stderr_byte_count", False),
            ):
                mutated = json.loads(json.dumps(report))
                mutated["outer_process_fact"][field] = drifted
                mutated["report_digest"] = _json_digest(
                    {
                        key: value
                        for key, value in mutated.items()
                        if key != "report_digest"
                    }
                )
                with self.subTest(field=field), self.assertRaises(ValueError):
                    validate_persisted_transport_canary_report(
                        mutated,
                        artifact_root=root,
                    )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_v2_validator_rejects_json_equal_inner_envelope_type_drift(
        self, run: mock.Mock
    ) -> None:
        envelope = build_bridge_failure_envelope(
            FailureEvidence(
                "provider",
                "unknown_nonzero_exit",
                False,
                2,
                0,
                "sha256:" + hashlib.sha256(b"").hexdigest(),
            )
        )
        stderr = serialize_bridge_failure_envelope(envelope)

        def failed(request: AgentRequest) -> AgentRun:
            successful = _successful_run(request)
            assert request.evidence_root is not None
            (request.evidence_root / "outer-stderr.bin").unlink()
            _persist_outer_stderr_artifact(request.evidence_root, stderr)
            return AgentRun(
                2,
                False,
                b"",
                stderr,
                3,
                None,
                "candidate",
                invocation_started=True,
                egress_receipt_path=successful.egress_receipt_path,
            )

        run.side_effect = failed
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            for field, drifted in (
                ("retryable", 0),
                ("codex_process_return_code", False),
                ("codex_stderr_byte_count", False),
            ):
                mutated = json.loads(json.dumps(report))
                mutated["inner_diagnostic"]["envelope"][field] = drifted
                mutated["report_digest"] = _json_digest(
                    {
                        key: value
                        for key, value in mutated.items()
                        if key != "report_digest"
                    }
                )
                with self.subTest(field=field), self.assertRaises(ValueError):
                    validate_persisted_transport_canary_report(
                        mutated,
                        artifact_root=root,
                    )

            invalid_digest = json.loads(json.dumps(report))
            invalid_digest["inner_diagnostic"]["envelope"][
                "diagnostic_digest"
            ] = "sha256:" + "0" * 64
            invalid_digest["report_digest"] = _json_digest(
                {
                    key: value
                    for key, value in invalid_digest.items()
                    if key != "report_digest"
                }
            )
            with self.assertRaises(ValueError):
                validate_persisted_transport_canary_report(
                    invalid_digest,
                    artifact_root=root,
                )

            for field, hostile in (
                ("envelope", _BehaviorDict(report["inner_diagnostic"]["envelope"])),
                ("reason_codes", _BehaviorList([])),
            ):
                mutated = json.loads(json.dumps(report))
                mutated["report_digest"] = _json_digest(
                    {
                        key: value
                        for key, value in mutated.items()
                        if key != "report_digest"
                    }
                )
                type(hostile).callbacks = 0
                mutated["inner_diagnostic"][field] = hostile
                with self.subTest(field=field), self.assertRaises(ValueError):
                    validate_persisted_transport_canary_report(
                        mutated,
                        artifact_root=root,
                    )
                self.assertEqual(type(hostile).callbacks, 0)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_v2_validator_rebuilds_accepted_and_rejected_inner_from_empty_artifact(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            accepted = {
                "status": "accepted",
                "envelope": build_bridge_failure_envelope(
                    FailureEvidence(
                        "provider",
                        "unknown_nonzero_exit",
                        False,
                        2,
                        0,
                        "sha256:" + hashlib.sha256(b"").hexdigest(),
                    )
                ),
                "reason_codes": [],
            }
            rejected = {
                "status": "rejected",
                "envelope": None,
                "reason_codes": ["non_diagnostic_stderr"],
            }
            for claimed in (accepted, rejected):
                mutated = _rederive_report_with_inner(report, claimed)
                with self.subTest(status=claimed["status"]), self.assertRaises(
                    ValueError
                ):
                    validate_persisted_transport_canary_report(
                        mutated,
                        artifact_root=root,
                    )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_v2_validator_rejects_claimed_absent_inner_for_diagnostic_artifact(
        self, run: mock.Mock
    ) -> None:
        envelope = build_bridge_failure_envelope(
            FailureEvidence(
                "provider",
                "unknown_nonzero_exit",
                False,
                2,
                0,
                "sha256:" + hashlib.sha256(b"").hexdigest(),
            )
        )
        stderr = serialize_bridge_failure_envelope(envelope)

        def failed(request: AgentRequest) -> AgentRun:
            successful = _successful_run(request)
            assert request.evidence_root is not None
            (request.evidence_root / "outer-stderr.bin").unlink()
            _persist_outer_stderr_artifact(request.evidence_root, stderr)
            return AgentRun(
                2,
                False,
                b"",
                stderr,
                3,
                None,
                "candidate",
                invocation_started=True,
                egress_receipt_path=successful.egress_receipt_path,
            )

        run.side_effect = failed
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            mutated = _rederive_report_with_inner(
                report,
                {"status": "absent", "envelope": None, "reason_codes": []},
            )
            with self.assertRaises(ValueError):
                validate_persisted_transport_canary_report(
                    mutated,
                    artifact_root=root,
                )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_phase_entry_freezes_exact_private_evidence_root_into_request(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            request = run.call_args.args[0]
            self.assertIs(type(request.evidence_root), type(Path()))
            self.assertEqual(request.evidence_root, root)
            self.assertEqual(stat.S_IMODE(root.stat().st_mode), 0o700)
            self.assertTrue(result.passed)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_root_is_exact_absolute_new_and_nonsymlink_before_attempt(
        self, run: mock.Mock
    ) -> None:
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            existing = base / "existing"
            existing.mkdir()
            target = base / "target"
            target.mkdir()
            link = base / "link"
            link.symlink_to(target, target_is_directory=True)
            parent_link = base / "parent-link"
            parent_link.symlink_to(base, target_is_directory=True)
            invalid = (
                "string-root",
                Path("relative"),
                existing,
                link,
                parent_link / "new-through-link",
            )
            for root in invalid:
                with self.subTest(root=root), self.assertRaises((TypeError, ValueError, FileExistsError)):
                    run_transport_canary(
                        adapter=_adapter(permit),
                        permit=permit,
                        root=root,  # type: ignore[arg-type]
                        experiment_generation=GENERATION,
                        source_root=Path.cwd(),
                    )
        run.assert_not_called()

    def test_root_creation_failure_precedes_phase_begin_and_permit_consumption(self) -> None:
        permit = _permit()
        adapter = _adapter(permit)
        with tempfile.TemporaryDirectory() as raw, mock.patch.object(
            os, "mkdir", side_effect=OSError("sensitive create detail")
        ), mock.patch.object(
            AuthorizedCommandAdapter, "_begin_live_execution"
        ) as begin, mock.patch.object(
            AuthorizedCommandAdapter, "run"
        ) as run:
            with self.assertRaises(ValueError):
                run_transport_canary(
                    adapter=adapter, permit=permit, root=Path(raw) / "canary",
                    experiment_generation=GENERATION, source_root=Path.cwd(),
                )
        begin.assert_not_called()
        run.assert_not_called()

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_started_persistence_failure_terminates_with_fixed_code_before_report(
        self, run: mock.Mock
    ) -> None:
        events: list[str] = []

        def failed_run(request: AgentRequest) -> AgentRun:
            self.assertIsNotNone(request.evidence_root)
            events.append("receipt")
            assert request.evidence_root is not None
            _persist_outer_stderr_artifact(
                request.evidence_root,
                b"receipt persistence failed",
            )
            return AgentRun(
                0,
                False,
                _candidate(),
                b"receipt persistence failed",
                3,
                None,
                "infra",
                "launch",
                "receipt_persistence_failed",
                "sha256:" + "1" * 64,
                False,
                invocation_started=True,
            )

        run.side_effect = failed_run
        real_termination = transport_canary_module.record_generation_termination
        real_write = transport_canary_module._write_report

        def termination(*args: object, **kwargs: object):
            events.append("termination")
            return real_termination(*args, **kwargs)

        def write(*args: object, **kwargs: object):
            events.append("report")
            return real_write(*args, **kwargs)

        permit = _permit()
        with tempfile.TemporaryDirectory() as raw, mock.patch(
            "tools.ghb_phase1b.transport_canary.record_generation_termination",
            side_effect=termination,
        ), mock.patch(
            "tools.ghb_phase1b.transport_canary._write_report", side_effect=write
        ):
            result = run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=Path(raw) / "canary",
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
        self.assertEqual(events, ["receipt", "termination", "report"])
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_stage, "launch")
        self.assertEqual(result.failure_code, "receipt_persistence_failed")
        self.assertFalse(result.failure_retryable)
        self.assertEqual(result.model_call_count, 1)
        self.assertIsNotNone(result.generation_termination_digest)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_persistence_failure_precedes_overflow_and_malformed_stdout(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(
                -15, False, b"malformed-nonempty", b"receipt persistence failed",
                3, None, "infra", "launch", "receipt_persistence_failed",
                "sha256:" + "1" * 64, False, invocation_started=True,
                stderr_overflow=True,
            )
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=Path(raw) / "canary",
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
        self.assertEqual(
            (result.failure_stage, result.failure_code, result.failure_retryable),
            ("launch", "receipt_persistence_failed", False),
        )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_receipt_invalid_precedes_overflow_and_malformed_stdout(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(
                -15, False, b"malformed-nonempty", b"x" * 32, 3, None,
                "candidate", "protocol", "output_limit_exceeded",
                "sha256:" + "2" * 64, False, invocation_started=True,
                stderr_overflow=True,
            )
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=Path(raw) / "canary",
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
        self.assertEqual(
            (result.failure_stage, result.failure_code, result.failure_retryable),
            ("launch", "receipt_persistence_failed", False),
        )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_unavailable_completion_authority_blocks_before_adapter_run(
        self, run: mock.Mock
    ) -> None:
        permit = _permit()
        with mock.patch(
            "tools.ghb_phase1b.transport_canary.ensure_completion_authority_ready",
            side_effect=ValueError("authority unavailable"),
        ):
            with tempfile.TemporaryDirectory() as raw:
                with self.assertRaises(ValueError):
                    run_transport_canary(
                        adapter=_adapter(permit),
                        permit=permit,
                        root=Path(raw) / "canary",
                        experiment_generation=GENERATION,
                        source_root=Path.cwd(),
                    )
        run.assert_not_called()

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_reservation_failure_blocks_before_adapter_run(self, run: mock.Mock) -> None:
        permit = _permit()
        with mock.patch(
            "tools.ghb_phase1b.transport_canary.prepare_completion_authority",
            side_effect=ValueError("reservation unavailable"),
        ):
            with tempfile.TemporaryDirectory() as raw:
                with self.assertRaises(ValueError):
                    run_transport_canary(
                        adapter=_adapter(permit),
                        permit=permit,
                        root=Path(raw) / "canary",
                        experiment_generation=GENERATION,
                        source_root=Path.cwd(),
                    )
        run.assert_not_called()

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_success_requires_a_closed_policy_bound_egress_receipt(self, run: mock.Mock) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(0, False, _candidate(), b"", 3, None, None)
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=Path(raw) / "canary",
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
        self.assertFalse(result.passed)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_commit_failure_is_a_failed_canary_not_an_uncaught_success_path(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        authority = _CommitFailCompletionAuthority()
        with mock.patch.object(generation_termination, "get_completion_authority", return_value=authority):
            permit = _permit()
            with tempfile.TemporaryDirectory() as raw:
                root = Path(raw) / "canary"
                result = run_transport_canary(
                    adapter=_adapter(permit), permit=permit, root=root,
                    experiment_generation=GENERATION, source_root=Path.cwd(),
                )
                report = json.loads(
                    (root / "canary-report.json").read_text(encoding="utf-8")
                )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_code, "completion_authority_commit_failed")
        self.assertEqual(
            report["postprocess_status"], "completion_authority_commit_failed"
        )
        derived = transport_canary_module.derive_canary_outcome(
            outer_process_fact=report["outer_process_fact"],
            inner_diagnostic=report["inner_diagnostic"],
            receipt_status=report["egress_receipt_status"],
            postprocess_status=report["postprocess_status"],
        )
        for field in (
            "passed",
            "failure_derivation",
            "failure_stage",
            "failure_code",
            "failure_retryable",
            "evidence_conflict",
        ):
            self.assertEqual(report[field], derived[field])

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_guard_failure_after_invocation_cannot_publish_success(self, run: mock.Mock) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(
                0, False, _candidate(), b"", 3, None, "infra",
                egress_receipt={"state": "closing"}, invocation_started=True,
            )
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=Path(raw) / "canary",
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
        self.assertFalse(result.passed)
        self.assertEqual(result.model_call_count, 1)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_model_call_count_uses_explicit_invocation_fact(self, run: mock.Mock) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(
                None, False, b"", b"launch failed", 0, None, "infra",
                invocation_started=False,
            )
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=Path(raw) / "canary",
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
        self.assertEqual(result.model_call_count, 0)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_success_writes_only_dedicated_canary_report(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root, experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            self.assertTrue(result.passed)
            self.assertEqual(result.model_call_count, 1)
            self.assertTrue((root / "canary-report.json").is_file())
            self.assertFalse((root / "screen").exists())
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            self.assertEqual(report["record_type"], "stage-d-transport-canary-v2")
            self.assertEqual(parse_historical_transport_canary_report(report), report)
            with self.assertRaises(ValueError):
                validate_dormant_e4_transport_canary_report(report)
            malformed_historical = dict(report)
            malformed_historical["attempt_count"] = True
            malformed_historical["report_digest"] = _json_digest(
                {
                    key: value
                    for key, value in malformed_historical.items()
                    if key != "report_digest"
                }
            )
            with self.assertRaises(ValueError):
                parse_historical_transport_canary_report(malformed_historical)
            self.assertEqual(report["egress_receipt_digest"], result.egress_receipt_digest)
            self.assertIsNotNone(report["egress_receipt_digest"])
            self.assertEqual(
                result.report_digest,
                _json_digest({key: value for key, value in report.items() if key != "report_digest"}),
            )
            self.assertTrue(is_issued_transport_canary_receipt(result))
            forged = dict(report)
            self.assertFalse(is_issued_transport_canary_receipt(forged))

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_historical_transport_parsers_reject_all_reviewed_field_mutations(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            receipt = json.loads(
                (root / "canary-receipt.json").read_text(encoding="utf-8")
            )

        self.assertEqual(parse_historical_transport_canary_report(report), report)
        self.assertEqual(parse_historical_transport_canary_receipt(receipt), receipt)
        report_mutations: dict[str, object] = {
            "return_code": False,
            "failure_diagnostic": {
                "stage": "provider",
                "code": "unknown_nonzero_exit",
                "retryable": False,
            },
            "failure_diagnostic_status": "available",
            "failure_diagnostic_closure": "redacted-diagnostic-digest-bound",
            "failure_summary_digest": "sha256:" + "9" * 64,
            "egress_receipt_digest": None,
            "evidence_mode": "historical-normalized-projection",
            "historical_projection_version": (
                "stage-d-transport-canary-historical-normalization-v1"
            ),
            "source_report_digest": "sha256:" + "a" * 64,
            "generation_termination_digest": "sha256:" + "b" * 64,
            "outer_process_fact": {
                **report["outer_process_fact"],
                "return_code": 2,
            },
            "inner_diagnostic": {
                "status": "rejected",
                "envelope": None,
                "reason_codes": ["non_diagnostic_stderr"],
            },
            "evidence_conflict": {
                "status": "conflict",
                "reason_codes": ["diagnostic_on_zero_exit"],
            },
            "failure_derivation": "outer_fallback",
            "postprocess_status": "candidate_output_invalid",
            "egress_receipt_status": "missing",
            "egress_receipt_self_digest": None,
            "egress_artifact_file_digest": None,
        }
        self.assertEqual(len(report_mutations), 18)
        for field, replacement in report_mutations.items():
            with self.subTest(record="report", field=field):
                candidate = dict(report)
                candidate[field] = replacement
                candidate["report_digest"] = _json_digest(
                    {key: value for key, value in candidate.items() if key != "report_digest"}
                )
                with self.assertRaises(ValueError):
                    parse_historical_transport_canary_report(candidate)

        receipt_mutations: dict[str, object] = {
            "return_code": False,
            "failure_diagnostic": {
                "stage": "provider",
                "code": "unknown_nonzero_exit",
                "retryable": False,
            },
            "failure_diagnostic_status": "available",
            "failure_diagnostic_closure": "redacted-diagnostic-digest-bound",
            "failure_summary_digest": "sha256:" + "c" * 64,
            "authorization_scope_digest": False,
            "single_use_nonce_digest": False,
            "generation_termination_digest": "sha256:" + "d" * 64,
            "egress_receipt_digest": None,
            "report_relative_path": "../canary-report.json",
            "source_record_relative_path": "/canary-source-record.json",
        }
        self.assertEqual(len(receipt_mutations), 11)
        for field, replacement in receipt_mutations.items():
            with self.subTest(record="receipt", field=field):
                candidate = dict(receipt)
                candidate[field] = replacement
                candidate["receipt_digest"] = _json_digest(
                    {key: value for key, value in candidate.items() if key != "receipt_digest"}
                )
                with self.assertRaises(ValueError):
                    parse_historical_transport_canary_receipt(candidate)

        for field in ("report_relative_path", "source_record_relative_path"):
            with self.subTest(record="receipt", field=field, mutation="bare_dot"):
                candidate = dict(receipt)
                candidate[field] = "."
                candidate["receipt_digest"] = _json_digest(
                    {key: value for key, value in candidate.items() if key != "receipt_digest"}
                )
                with self.assertRaises(ValueError):
                    parse_historical_transport_canary_receipt(candidate)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_historical_transport_parsers_accept_closed_failed_fake_run(
        self, run: mock.Mock
    ) -> None:
        def failed(request: AgentRequest) -> AgentRun:
            successful = _successful_run(request)
            assert request.evidence_root is not None
            (request.evidence_root / "outer-stderr.bin").unlink()
            stderr = b"bounded provider failure"
            _persist_outer_stderr_artifact(request.evidence_root, stderr)
            return AgentRun(
                2,
                False,
                b"",
                stderr,
                3,
                None,
                "candidate",
                invocation_started=True,
                egress_receipt_path=successful.egress_receipt_path,
            )

        run.side_effect = failed
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            receipt = json.loads(
                (root / "canary-receipt.json").read_text(encoding="utf-8")
            )

        self.assertFalse(report["passed"])
        self.assertEqual(parse_historical_transport_canary_report(report), report)
        self.assertEqual(parse_historical_transport_canary_receipt(receipt), receipt)

        report_mutation = dict(report)
        report_mutation["failure_derivation"] = "accepted_inner"
        report_mutation["report_digest"] = _json_digest(
            {
                key: value
                for key, value in report_mutation.items()
                if key != "report_digest"
            }
        )
        with self.assertRaises(ValueError):
            parse_historical_transport_canary_report(report_mutation)

        receipt_mutation = dict(receipt)
        receipt_mutation["failure_diagnostic"] = {
            "stage": receipt["failure_stage"],
            "code": receipt["failure_code"],
            "retryable": not receipt["failure_retryable"],
        }
        receipt_mutation["failure_summary_digest"] = _json_digest(
            receipt_mutation["failure_diagnostic"]
        )
        receipt_mutation["receipt_digest"] = _json_digest(
            {
                key: value
                for key, value in receipt_mutation.items()
                if key != "receipt_digest"
            }
        )
        with self.assertRaises(ValueError):
            parse_historical_transport_canary_receipt(receipt_mutation)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_transport_record_timestamps_require_canonical_utc(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
            receipt = json.loads(
                (root / "canary-receipt.json").read_text(encoding="utf-8")
            )

        cases = (
            (parse_historical_transport_canary_report, report, "report_digest"),
            (parse_historical_transport_canary_receipt, receipt, "receipt_digest"),
            (
                validate_dormant_e4_transport_canary_report,
                _dormant_e4_canary_report(),
                "report_digest",
            ),
        )
        for validator, baseline, digest_field in cases:
            with self.subTest(validator=validator.__name__):
                candidate = dict(baseline)
                candidate["started_at_utc"] = str(
                    candidate["started_at_utc"]
                ).replace("T", " ", 1)
                candidate["finished_at_utc"] = str(
                    candidate["finished_at_utc"]
                ).replace("T", " ", 1)
                candidate[digest_field] = _json_digest(
                    {
                        key: value
                        for key, value in candidate.items()
                        if key != digest_field
                    }
                )
                with self.assertRaises(ValueError):
                    validator(candidate)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_receipt_survives_process_boundary_without_plaintext_nonce(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            receipt_path = root / "canary-receipt.json"
            self.assertTrue(receipt_path.is_file())
            source_record_path = root / "canary-source-record.json"
            self.assertTrue(source_record_path.is_file())
            source_record = json.loads(source_record_path.read_text(encoding="utf-8"))
            self.assertEqual(source_record["report_digest"], result.report_digest)
            self.assertEqual(
                source_record["report_bytes_digest"],
                "sha256:" + __import__("hashlib").sha256(
                    (root / "canary-report.json").read_bytes()
                ).hexdigest(),
            )
            receipt_text = receipt_path.read_text(encoding="utf-8")
            self.assertNotIn(permit.boundary["single_use_nonce"], receipt_text)
            receipt = json.loads(receipt_text)
            self.assertEqual(parse_historical_transport_canary_receipt(receipt), receipt)
            with self.assertRaises(ValueError):
                validate_dormant_e4_transport_canary_receipt(receipt)
            malformed_historical = dict(receipt)
            malformed_historical["model_call_count"] = True
            malformed_historical["receipt_digest"] = _json_digest(
                {
                    key: value
                    for key, value in malformed_historical.items()
                    if key != "receipt_digest"
                }
            )
            with self.assertRaises(ValueError):
                parse_historical_transport_canary_receipt(malformed_historical)
            import tools.ghb_phase1b.transport_canary as transport_canary

            with transport_canary._RECEIPT_LOCK:
                transport_canary._ISSUED_RECEIPTS.clear()
                transport_canary._RECEIPT_PATHS.clear()
            loaded = load_transport_canary_receipt(receipt_path)
            self.assertEqual(loaded.report_digest, result.report_digest)
            self.assertTrue(is_issued_transport_canary_receipt(loaded))

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_persisted_pass_receipt_requires_authority_completion_marker(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            completion = generation_completion_path(GENERATION)
            self.assertTrue(completion.is_file())
            completion.unlink()
            import tools.ghb_phase1b.transport_canary as transport_canary

            with transport_canary._RECEIPT_LOCK:
                transport_canary._ISSUED_RECEIPTS.clear()
                transport_canary._RECEIPT_PATHS.clear()
            with self.assertRaises(ValueError):
                load_transport_canary_receipt(root / "canary-receipt.json")

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_persisted_pass_receipt_rejects_completion_report_drift(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            completion = generation_completion_path(GENERATION)
            marker = json.loads(completion.read_text(encoding="utf-8"))
            marker["report_digest"] = "sha256:" + "0" * 64
            body = dict(marker)
            body.pop("record_digest")
            marker["record_digest"] = _json_digest(body)
            completion.write_text(
                json.dumps(marker, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            import tools.ghb_phase1b.transport_canary as transport_canary

            with transport_canary._RECEIPT_LOCK:
                transport_canary._ISSUED_RECEIPTS.clear()
                transport_canary._RECEIPT_PATHS.clear()
            with self.assertRaises(ValueError):
                load_transport_canary_receipt(root / "canary-receipt.json")

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_persisted_pass_receipt_rejects_self_consistent_marker_without_authority_signature(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            completion = generation_completion_path(GENERATION)
            marker = json.loads(completion.read_text(encoding="utf-8"))
            marker["authority_signature"] = "0" * 64
            body = dict(marker)
            body.pop("record_digest")
            marker["record_digest"] = _json_digest(body)
            completion.write_text(
                json.dumps(marker, sort_keys=True, separators=(",", ":")),
                encoding="utf-8",
            )
            import tools.ghb_phase1b.transport_canary as transport_canary

            with transport_canary._RECEIPT_LOCK:
                transport_canary._ISSUED_RECEIPTS.clear()
                transport_canary._RECEIPT_PATHS.clear()
            with self.assertRaises(ValueError):
                load_transport_canary_receipt(root / "canary-receipt.json")

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_receipt_rejects_source_record_drift(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            source_path = root / "canary-source-record.json"
            source = json.loads(source_path.read_text(encoding="utf-8"))
            source["report_bytes_digest"] = "sha256:" + "0" * 64
            body = dict(source)
            body.pop("source_record_digest")
            source["source_record_digest"] = _json_digest(body)
            source_path.write_text(json.dumps(source, sort_keys=True), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_transport_canary_receipt(root / "canary-receipt.json")

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_persisted_receipt_rejects_report_digest_drift(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            receipt_path = root / "canary-receipt.json"
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            receipt["report_digest"] = "sha256:" + "0" * 64
            receipt_body = dict(receipt)
            receipt_body.pop("receipt_digest")
            receipt["receipt_digest"] = _json_digest(receipt_body)
            receipt_path.write_text(json.dumps(receipt, sort_keys=True), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_transport_canary_receipt(receipt_path)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_persisted_failed_receipt_cannot_be_rewritten_as_success(self, run: mock.Mock) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(2, False, b"", b"provider failed", 3, None, "candidate")
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            self.assertFalse(result.passed)
            receipt_path = root / "canary-receipt.json"
            receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
            receipt.update(
                {
                    "passed": True,
                    "return_code": 0,
                    "failure_stage": None,
                    "failure_code": None,
                    "failure_retryable": None,
                    "failure_diagnostic": None,
                    "failure_diagnostic_status": "none",
                    "failure_diagnostic_closure": "not-applicable",
                    "failure_summary_digest": None,
                    "generation_termination_digest": None,
                }
            )
            body = dict(receipt)
            body.pop("receipt_digest")
            receipt["receipt_digest"] = _json_digest(body)
            receipt_path.write_text(json.dumps(receipt, sort_keys=True), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_transport_canary_receipt(receipt_path)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_persisted_receipt_consumption_survives_memory_reset(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            receipt_path = root / "canary-receipt.json"
            import tools.ghb_phase1b.transport_canary as transport_canary

            loaded = load_transport_canary_receipt(receipt_path)
            with transport_canary._RECEIPT_LOCK:
                transport_canary._ISSUED_RECEIPTS.clear()
                transport_canary._CONSUMED_RECEIPTS.clear()
            loaded = load_transport_canary_receipt(receipt_path)
            from tools.ghb_phase1b.transport_canary import consume_transport_canary_receipt

            consume_transport_canary_receipt(loaded)
            with self.assertRaises(ValueError):
                consume_transport_canary_receipt(load_transport_canary_receipt(receipt_path))

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_receipt_consumption_cannot_be_reset_by_copying_artifact_root(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            original = base / "original"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=original,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            left = base / "left"
            right = base / "right"
            shutil.copytree(original, left)
            shutil.copytree(original, right)
            from tools.ghb_phase1b.transport_canary import consume_transport_canary_receipt

            consume_transport_canary_receipt(load_transport_canary_receipt(left / "canary-receipt.json"))
            with self.assertRaises(ValueError):
                consume_transport_canary_receipt(load_transport_canary_receipt(right / "canary-receipt.json"))

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_malformed_output_is_a_redacted_candidate_failure(self, run: mock.Mock) -> None:
        def malformed(request: AgentRequest) -> AgentRun:
            persisted = _successful_run(request)
            return AgentRun(
                0,
                False,
                b"not-json",
                b"",
                3,
                None,
                "candidate",
                egress_receipt=persisted.egress_receipt,
                invocation_started=True,
                egress_receipt_path=persisted.egress_receipt_path,
            )

        run.side_effect = malformed
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root, experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            self.assertTrue((root / "egress" / "guard-receipt-v2.json").is_file())
            report = json.loads(
                (root / "canary-report.json").read_text(encoding="utf-8")
            )
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_stage, "candidate_output")
        self.assertNotEqual(result.failure_code, None)
        self.assertEqual(report["postprocess_status"], "candidate_output_invalid")
        derived = transport_canary_module.derive_canary_outcome(
            outer_process_fact=report["outer_process_fact"],
            inner_diagnostic=report["inner_diagnostic"],
            receipt_status=report["egress_receipt_status"],
            postprocess_status=report["postprocess_status"],
        )
        for field in (
            "passed",
            "failure_derivation",
            "failure_stage",
            "failure_code",
            "failure_retryable",
            "evidence_conflict",
        ):
            self.assertEqual(report[field], derived[field])

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_stderr_overflow_keeps_persisted_receipt_and_exact_failure(
        self, run: mock.Mock
    ) -> None:
        def overflow(request: AgentRequest) -> AgentRun:
            persisted = _successful_run(request)
            assert request.evidence_root is not None
            (request.evidence_root / "outer-stderr.bin").unlink()
            _persist_outer_stderr_artifact(request.evidence_root, b"x" * 32)
            return AgentRun(
                -15,
                False,
                b"",
                b"x" * 32,
                3,
                None,
                "candidate",
                "protocol",
                "output_limit_exceeded",
                "sha256:" + "6" * 64,
                False,
                egress_receipt=persisted.egress_receipt,
                invocation_started=True,
                stderr_overflow=True,
                egress_receipt_path=persisted.egress_receipt_path,
            )

        run.side_effect = overflow
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            self.assertTrue((root / "egress" / "guard-receipt-v2.json").is_file())
        self.assertFalse(result.passed)
        self.assertEqual(result.failure_stage, "protocol")
        self.assertEqual(result.failure_code, "output_limit_exceeded")
        self.assertFalse(result.failure_retryable)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_started_malformed_persisted_receipt_fails_closed_and_terminates(
        self, run: mock.Mock
    ) -> None:
        def malformed_receipt(request: AgentRequest) -> AgentRun:
            receipt = _closed_egress_receipt()
            counters = receipt["counters"]
            assert type(counters) is dict
            counters.pop("workers_alive")
            receipt["self_digest"] = egress_guard_receipt_digest(receipt)
            assert request.evidence_root is not None
            _persist_outer_stderr_artifact(request.evidence_root, b"")
            path, _digest_value = persist_egress_receipt_v2(
                request.evidence_root, receipt
            )
            return AgentRun(
                0,
                False,
                _candidate(),
                b"",
                3,
                None,
                None,
                invocation_started=True,
                egress_receipt_path=path,
            )

        run.side_effect = malformed_receipt
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            result = run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=Path(raw) / "canary",
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
        self.assertFalse(result.passed)
        self.assertEqual(result.model_call_count, 1)
        self.assertIsNotNone(result.generation_termination_digest)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_failed_report_is_canonical_and_closes_generation(self, run: mock.Mock) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(2, False, b"", b"provider failed", 3, None, "candidate")
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            result = run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            validate_persisted_transport_canary_report(
                report,
                artifact_root=root,
                expected_source_digest=stage_d_source_digest(Path.cwd()),
            )
            self.assertFalse(result.passed)
            self.assertFalse(result.failure_retryable)
            self.assertIsNotNone(result.generation_termination_digest)
            with self.assertRaises(GenerationTerminatedError):
                assert_generation_open(GENERATION)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_failed_report_requires_machine_readable_diagnostic_closure(self, run: mock.Mock) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(2, False, b"", b"provider failed", 3, None, "candidate")
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            report["failure_diagnostic_closure"] = "wrong"
            report["report_digest"] = _json_digest(
                {key: value for key, value in report.items() if key != "report_digest"}
            )
            with self.assertRaises(ValueError):
                validate_persisted_transport_canary_report(report, artifact_root=root)

    def test_historical_projection_requires_verification_source_binding(self) -> None:
        report = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json"
            ).read_text(encoding="utf-8")
        )
        with self.assertRaises(ValueError):
            validate_historical_persisted_transport_canary_report(
                report,
                expected_source_digest=report["stage_d_source_digest"],
                expected_verification_source_digest="sha256:" + "0" * 64,
            )

    def test_historical_report_and_termination_record_rebuild_together(self) -> None:
        report = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json"
            ).read_text(encoding="utf-8")
        )
        termination = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-generation-termination.json"
            ).read_text(encoding="utf-8")
        )
        validate_historical_persisted_transport_canary_report(
            report,
            expected_source_digest=report["stage_d_source_digest"],
            expected_verification_source_digest=report["verification_source_digest"],
        )
        validate_generation_termination_record(termination)
        from tools.ghb_phase1b.transport_canary import validate_historical_canary_evidence

        validate_historical_canary_evidence(
            report,
            termination,
            expected_verification_source_digest=report["verification_source_digest"],
        )

    def test_historical_source_record_preimage_is_publicly_recomputable(self) -> None:
        source = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-source-record.json"
            ).read_text(encoding="utf-8")
        )
        report = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json"
            ).read_text(encoding="utf-8")
        )
        from tools.ghb_phase1b.transport_canary import _HISTORICAL_SOURCE_RECORD_DIGEST

        self.assertEqual(_json_digest(source), _HISTORICAL_SOURCE_RECORD_DIGEST)
        self.assertEqual(_json_digest(source), report["source_report_digest"])

    def test_historical_source_anchor_rejects_rewritten_failure_classification(self) -> None:
        report = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json"
            ).read_text(encoding="utf-8")
        )
        termination = json.loads(
            (
                Path.cwd()
                / "docs/evidence/20260804-ghb-stage-d-generation-termination.json"
            ).read_text(encoding="utf-8")
        )
        report["failure_code"] = "provider_rate_limited"
        report["report_digest"] = _json_digest(
            {key: value for key, value in report.items() if key != "report_digest"}
        )
        termination["failure_code"] = report["failure_code"]
        termination["failure_event_digest"] = _json_digest(
            {key: value for key, value in report.items() if key != "report_digest"}
        )
        termination_body = dict(termination)
        termination_body.pop("record_digest")
        termination["record_digest"] = _json_digest(termination_body)
        report["generation_termination_digest"] = termination["record_digest"]
        report["report_digest"] = _json_digest(
            {key: value for key, value in report.items() if key != "report_digest"}
        )
        with self.assertRaises(ValueError):
            from tools.ghb_phase1b.transport_canary import validate_historical_canary_evidence

            validate_historical_canary_evidence(
                report,
                termination,
                expected_verification_source_digest=stage_d_source_digest(Path.cwd()),
            )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_report_rejects_unregistered_failure_code_even_with_recomputed_digest(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(2, False, b"", b"provider failed", 3, None, "candidate")
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            report["failure_code"] = "invented_failure_code"
            report["report_digest"] = _json_digest(
                {key: value for key, value in report.items() if key != "report_digest"}
            )
            with self.assertRaises(ValueError):
                validate_persisted_transport_canary_report(report, artifact_root=root)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_report_rejects_retryability_drift_for_registered_failure_code(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(2, False, b"", b"provider failed", 3, None, "candidate")
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            report["failure_code"] = "provider_rate_limited"
            report["report_digest"] = _json_digest(
                {key: value for key, value in report.items() if key != "report_digest"}
            )
            with self.assertRaises(ValueError):
                validate_persisted_transport_canary_report(report, artifact_root=root)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_report_uses_shared_registry_for_stage_pair_drift(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(2, False, b"", b"provider failed", 3, None, "candidate")
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            report["failure_stage"] = "authority"
            diagnostic = dict(report["failure_diagnostic"])
            diagnostic["stage"] = "authority"
            report["failure_diagnostic"] = diagnostic
            report["failure_summary_digest"] = _json_digest(diagnostic)
            report["report_digest"] = _json_digest(
                {key: value for key, value in report.items() if key != "report_digest"}
            )
            with self.assertRaisesRegex(ValueError, "failure tuple is not registered"):
                validate_persisted_transport_canary_report(report, artifact_root=root)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_runtime_not_retained_failure_cannot_hide_classification(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(2, False, b"", b"provider failed", 3, None, "candidate")
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=root,
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            report["failure_diagnostic"] = None
            report["failure_diagnostic_status"] = "not-retained"
            report["failure_diagnostic_closure"] = "summary-digest-only"
            report["evidence_mode"] = "runtime"
            report["historical_projection_version"] = None
            report["source_report_digest"] = None
            report["report_digest"] = _json_digest(
                {key: value for key, value in report.items() if key != "report_digest"}
            )
            with self.assertRaises(ValueError):
                validate_persisted_transport_canary_report(report, artifact_root=root)

    def test_historical_termination_timestamp_is_independently_anchored(self) -> None:
        report = json.loads(
            (Path.cwd() / "docs/evidence/20260804-ghb-stage-d-transport-canary-result.json").read_text()
        )
        termination = json.loads(
            (Path.cwd() / "docs/evidence/20260804-ghb-stage-d-generation-termination.json").read_text()
        )
        termination["terminated_at_utc"] = "2026-08-04T15:00:00.000Z"
        termination_body = dict(termination)
        termination_body.pop("record_digest")
        termination["record_digest"] = _json_digest(termination_body)
        report["generation_termination_digest"] = termination["record_digest"]
        report["report_digest"] = _json_digest(
            {key: value for key, value in report.items() if key != "report_digest"}
        )
        with self.assertRaises(ValueError):
            from tools.ghb_phase1b.transport_canary import validate_historical_canary_evidence

            validate_historical_canary_evidence(
                report,
                termination,
                expected_verification_source_digest=stage_d_source_digest(Path.cwd()),
            )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_report_rejects_wrong_field_types_even_with_recomputed_digest(
        self, run: mock.Mock
    ) -> None:
        run.side_effect = _with_outer_artifact(
            AgentRun(2, False, b"", b"provider failed", 3, None, "candidate")
        )
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            run_transport_canary(
                adapter=_adapter(permit),
                permit=permit,
                root=root,
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            report = json.loads((root / "canary-report.json").read_text(encoding="utf-8"))
            for field, invalid in {
                "experiment_generation": None,
                "authorization_id": 7,
                "model": {},
                "reasoning_effort": [],
                "return_code": "nonzero",
                "failure_stage": "",
                "failure_code": "",
                "failure_summary_digest": "not-a-digest",
                "generation_termination_digest": "not-a-digest",
            }.items():
                mutated = dict(report)
                mutated[field] = invalid
                mutated["report_digest"] = _json_digest(
                    {key: value for key, value in mutated.items() if key != "report_digest"}
                )
                with self.subTest(field=field), self.assertRaises(ValueError):
                    validate_persisted_transport_canary_report(
                        mutated,
                        artifact_root=root,
                    )

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_different_permit_cannot_reenter_generation_after_success(
        self,
        run: mock.Mock,
    ) -> None:
        run.side_effect = _successful_run
        permit_a = _permit()
        permit_b = _permit()
        with tempfile.TemporaryDirectory() as raw:
            first = run_transport_canary(
                adapter=_adapter(permit_a),
                permit=permit_a,
                root=Path(raw) / "first",
                experiment_generation=GENERATION,
                source_root=Path.cwd(),
            )
            self.assertTrue(first.passed)
            with self.assertRaises(AdapterError):
                run_transport_canary(
                    adapter=_adapter(permit_b),
                    permit=permit_b,
                    root=Path(raw) / "second",
                    experiment_generation=GENERATION,
                    source_root=Path.cwd(),
                )

    def test_stale_generation_or_wrong_permit_fails_before_root_creation(self) -> None:
        permit = _permit()
        adapter = _adapter(permit)
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "canary"
            with self.assertRaises(ValueError):
                run_transport_canary(
                    adapter=adapter, permit=permit, root=root,
                    experiment_generation="ghb-stage-d-g10-other-e1", source_root=Path.cwd(),
                )
            self.assertFalse(root.exists())
            other = _permit()
            with self.assertRaises(ValueError):
                run_transport_canary(
                    adapter=adapter, permit=other, root=root, experiment_generation=GENERATION,
                    source_root=Path.cwd(),
                )
            self.assertFalse(root.exists())

    @mock.patch(
        "tools.ghb_phase1b.adapter.stage_d_source_digest",
        return_value="sha256:" + "f" * 64,
    )
    def test_source_drift_fails_after_root_creation_before_provider(self, _stage_digest: mock.Mock) -> None:
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "drifted"
            with self.assertRaises(ValueError):
                run_transport_canary(
                    adapter=_adapter(permit),
                    permit=permit,
                    root=root,
                    experiment_generation=GENERATION,
                    source_root=Path.cwd(),
                )
            self.assertTrue(root.is_dir())
            self.assertEqual(stat.S_IMODE(root.stat().st_mode), 0o700)

    @mock.patch.object(CommandAdapter, "_run_authorized", autospec=True)
    def test_concurrent_canary_adapter_calls_are_single_use(self, run: mock.Mock) -> None:
        run.side_effect = lambda _delegate, request, **_: _successful_run(request, wall_ms=1)
        permit = _permit()
        adapter = _adapter(permit)
        adapter._begin_live_execution(
            phase="canary",
            source_root=Path.cwd(),
            evidence_root=Path(self._termination_root.name),
        )
        barrier = threading.Barrier(16)
        successes: list[object] = []
        failures: list[Exception] = []

        def invoke() -> None:
            try:
                barrier.wait(timeout=2)
                successes.append(adapter.run(
                    AgentRequest(
                        "concurrent",
                        Path.cwd(),
                        b"{}",
                        1,
                        {},
                        evidence_root=Path(self._termination_root.name),
                    )
                ))
            except Exception as error:  # expected for all but one caller
                failures.append(error)

        threads = [threading.Thread(target=invoke) for _ in range(16)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=3)
        self.assertEqual(len(successes), 1, repr(failures))
        self.assertEqual(run.call_count, 1)

    @mock.patch.object(AuthorizedCommandAdapter, "run")
    def test_one_canary_permit_cannot_be_consumed_twice(self, run: mock.Mock) -> None:
        run.side_effect = _successful_run
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            first = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=Path(raw) / "first",
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
            self.assertTrue(first.passed)
            with self.assertRaises(ValueError):
                run_transport_canary(
                    adapter=_adapter(permit), permit=permit, root=Path(raw) / "second",
                    experiment_generation=GENERATION, source_root=Path.cwd(),
                )

    @mock.patch.object(AuthorizedCommandAdapter, "run", side_effect=RuntimeError("startup"))
    def test_startup_failure_is_not_counted_as_provider_model_call(self, _run: mock.Mock) -> None:
        permit = _permit()
        with tempfile.TemporaryDirectory() as raw:
            result = run_transport_canary(
                adapter=_adapter(permit), permit=permit, root=Path(raw) / "canary",
                experiment_generation=GENERATION, source_root=Path.cwd(),
            )
        self.assertEqual(result.attempt_count, 1)
        self.assertEqual(result.model_call_count, 0)


if __name__ == "__main__":
    unittest.main()
