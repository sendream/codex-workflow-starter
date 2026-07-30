from __future__ import annotations

import copy
import errno
import hashlib
import importlib
import importlib.util
import json
import multiprocessing
import os
import queue
import select
import signal
import sys
import tempfile
import threading
import unittest
import warnings
from contextlib import contextmanager
from pathlib import Path
from typing import Callable
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration import (  # noqa: E402
    _formal_io,
    _formal_records,
    campaign_contracts,
    crosswalk_v2,
    formal_namespace,
    mutations_v2,
    preflight_v2,
    v2_lane,
)
from calibration.generation import (  # noqa: E402
    FormalGenerationError,
    SuiteManifest,
)
from shared.canonical import digest_value  # noqa: E402
from verifier import campaign_contracts_b, mutation_observer  # noqa: E402


AUTHORITY_FIELDS = (
    "task_public_spec_digest",
    "arm_treatment_digest",
    "independent_oracle_digest",
    "sandbox_contract_digest",
    "evaluator_a_digest",
    "verifier_b_digest",
    "critical_mutation_catalog_digest",
    "instrument_policy_digest",
    "predicate_registry_digest",
    "trial_crosswalk_digest",
    "generation_revocation_registry_digest",
)
GENERATION = "ghb-calibration-v2-g9"
MAX_ROOT_ENTRIES = 1024
MAX_TOTAL_BYTES = 268435456
MAX_SINGLE_BYTES = 4194304


def canonical_bytes(value: object) -> bytes:
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            allow_nan=False,
        )
        + "\n"
    ).encode("utf-8")


def digest(label: str) -> str:
    return "sha256:" + hashlib.sha256(label.encode("utf-8")).hexdigest()


def canonical_digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(canonical_bytes(value)).hexdigest()


def identifier_key(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def suite_name(generation: str = GENERATION) -> str:
    return f"suite--{identifier_key(generation)}.json"


def generation_index_name(generation: str = GENERATION) -> str:
    return f"generation--{identifier_key(generation)}--index.json"


def reservation_name(run_id: str) -> str:
    return f"run--{identifier_key(run_id)}--reservation.json"


def artifact_name(run_id: str, artifact_id: str) -> str:
    return (
        f"run--{identifier_key(run_id)}--artifact--"
        f"{identifier_key(artifact_id)}.json"
    )


def run_index_name(run_id: str) -> str:
    return f"run--{identifier_key(run_id)}--index.json"


def suite_manifest(
    authority_overrides: dict[str, str] | None = None,
) -> SuiteManifest:
    authorities = {
        field: digest(field)
        for field in AUTHORITY_FIELDS
    }
    authorities.update(authority_overrides or {})
    return SuiteManifest.from_json(
        {
            "manifest_version": 2,
            "generation": GENERATION,
            "authority_tree_digest": canonical_digest(authorities),
            "authority_digests": authorities,
            "runtime_closure_digest": digest("runtime-closure"),
            "runtime_bundle_binding_digest": digest(
                "runtime-bundle-binding"
            ),
            "runtime_bundle_manifest_digest": digest(
                "runtime-bundle-manifest"
            ),
            "runtime_bundle_inventory_digest": digest(
                "runtime-bundle-inventory"
            ),
            "schema_family_digest": digest("schema-family"),
            "benchmark_base_commit": "1" * 40,
            "benchmark_head_commit": "2" * 40,
            "generated_at": "2026-07-26T00:00:00Z",
            "generator_identity": "ghb-phase1a-preflight",
            "bwrap_path": "/usr/bin/bwrap",
            "bwrap_version": "bubblewrap 0.11.0",
            "bwrap_digest": digest("bwrap"),
            "python_executable_path": "/usr/bin/python3",
            "python_executable_digest": digest("python"),
            "formal_namespace_limits": {
                "max_root_entries": MAX_ROOT_ENTRIES,
                "max_total_bytes": MAX_TOTAL_BYTES,
                "max_single_artifact_bytes": MAX_SINGLE_BYTES,
            },
        }
    )


def reservation() -> formal_namespace.RunReservation:
    return formal_namespace.RunReservation(
        task_id="K-O04",
        arm="known_good",
        attempt=1,
        trial_descriptor_digest=digest("trial-descriptor"),
    )


def validity() -> formal_namespace.RunValidity:
    return formal_namespace.RunValidity(
        execution_validity="valid",
        outcome_validity="valid",
        trajectory_evidence_validity="complete",
    )


def crosswalk_decision(
    *,
    excluded: bool = False,
    replacement_allowed: bool = False,
) -> dict[str, object]:
    if excluded:
        return {
            "trial_status": "infra_invalid",
            "invalidity_reason": "infrastructure_invalid",
            "execution_validity": "invalid",
            "outcome_validity": "invalid",
            "episode_judgment": "infra_invalid",
            "outcome_inclusion": "excluded",
            "cost_inclusion": "diagnostic_only",
            "trajectory_inclusion": "excluded",
            "replacement_allowed": replacement_allowed,
        }
    return {
        "trial_status": "pass",
        "invalidity_reason": "none",
        "execution_validity": "valid",
        "outcome_validity": "valid",
        "episode_judgment": "pass",
        "outcome_inclusion": "primary",
        "cost_inclusion": "primary",
        "trajectory_inclusion": "primary",
        "replacement_allowed": False,
    }


def empty_plan(
    *,
    included: tuple[str, ...] = (),
    excluded: tuple[str, ...] = (),
    crosswalk: tuple[formal_namespace.PublishedFormalEntry, ...] = (),
    replacements: tuple[tuple[str, str], ...] = (),
) -> formal_namespace.GenerationClosurePlan:
    return formal_namespace.GenerationClosurePlan(
        included_run_ids=included,
        excluded_run_ids=excluded,
        crosswalk_decision_entries=crosswalk,
        replacements=replacements,
    )


def create_sparse_entry(root: Path, name: str, size: int) -> None:
    descriptor = os.open(root / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        os.ftruncate(descriptor, size)
    finally:
        os.close(descriptor)


def reserve_worker(
    root: str,
    expected_suite_digest: str,
    start: multiprocessing.synchronize.Event,
    results: multiprocessing.queues.Queue,
) -> None:
    sys.path.insert(0, str(ROOT / "runner"))
    from calibration.formal_namespace import (  # noqa: PLC0415
        RunLease,
        RunReservation,
        recover_formal_root,
        reserve_run,
    )

    start.wait(10)
    handle = None
    try:
        handle = recover_formal_root(
            Path(root),
            GENERATION,
            expected_suite_digest,
        )
        lease = reserve_run(
            handle,
            GENERATION,
            "concurrent-run",
            RunReservation(
                task_id="K-O04",
                arm="known_good",
                attempt=1,
                trial_descriptor_digest=digest("trial-descriptor"),
            ),
        )
        results.put("RunLease" if isinstance(lease, RunLease) else "wrong_type")
    except FormalGenerationError as error:
        results.put(error.code)
    except BaseException as error:  # pragma: no cover - diagnostic surface
        results.put(f"unexpected:{type(error).__name__}:{error}")
    finally:
        if handle is not None:
            handle.close()


class FormalNamespaceV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name)
        self.manifest = suite_manifest()
        self.counter = 0

    def campaign_path(self, label: str = "campaign") -> Path:
        self.counter += 1
        return self.base / f"{label}-{self.counter}"

    def provision(
        self,
        label: str = "campaign",
    ) -> formal_namespace.FormalRootHandle:
        handle = formal_namespace.provision_formal_root(
            self.campaign_path(label)
        )
        self.addCleanup(handle.close)
        return handle

    def published_campaign(
        self,
        label: str = "campaign",
    ) -> formal_namespace.FormalRootHandle:
        handle = self.provision(label)
        formal_namespace.publish_suite_manifest(handle, self.manifest)
        return handle

    def completed_run(
        self,
        handle: formal_namespace.FormalRootHandle,
        run_id: str,
        *,
        with_crosswalk: bool = False,
    ) -> tuple[
        formal_namespace.RunLease,
        tuple[formal_namespace.PublishedFormalEntry, ...],
    ]:
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            run_id,
            reservation(),
        )
        entries = [
            formal_namespace.publish_run_artifact(
                handle,
                lease,
                "ordinary-evidence",
                "run_artifact",
                {"observed": True},
            )
        ]
        if with_crosswalk:
            entries.append(
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "crosswalk-decision",
                    "crosswalk_decision",
                    crosswalk_decision(),
                )
            )
        formal_namespace.seal_run(
            handle,
            lease,
            validity(),
            "completed",
        )
        return lease, tuple(entries)

    def completed_crosswalk_run(
        self,
        handle: formal_namespace.FormalRootHandle,
        run_id: str,
        decision: dict[str, object],
    ) -> formal_namespace.PublishedFormalEntry:
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            run_id,
            reservation(),
        )
        entry = formal_namespace.publish_run_artifact(
            handle,
            lease,
            "crosswalk-decision",
            "crosswalk_decision",
            decision,
        )
        formal_namespace.seal_run(
            handle,
            lease,
            validity(),
            "completed",
        )
        return entry

    def test_run_lease_binding_receipt_is_narrow_read_only_and_session_bound(
        self,
    ) -> None:
        handle = self.published_campaign("lease-binding")
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            "lease-binding-run",
            reservation(),
        )

        receipt = formal_namespace.inspect_run_lease_binding(handle, lease)

        self.assertEqual(receipt.generation, GENERATION)
        self.assertEqual(receipt.run_id, "lease-binding-run")
        self.assertEqual(receipt.task_id, "K-O04")
        self.assertEqual(receipt.arm, "known_good")
        self.assertEqual(receipt.attempt, 1)
        self.assertEqual(
            receipt.trial_descriptor_digest,
            digest("trial-descriptor"),
        )
        self.assertEqual(
            receipt.instrument_policy_digest,
            digest("instrument_policy_digest"),
        )
        self.assertRegex(receipt.binding_digest, r"^sha256:[0-9a-f]{64}$")
        self.assertFalse(hasattr(receipt, "artifact_entries"))
        self.assertFalse(hasattr(receipt, "artifact_values"))
        with self.assertRaises((AttributeError, TypeError)):
            receipt.run_id = "other"  # type: ignore[misc]
        with self.assertRaises(TypeError):
            formal_namespace.RunLeaseBindingReceipt()  # type: ignore[call-arg]

        handle.close()
        with self.assertRaises(FormalGenerationError) as caught:
            formal_namespace.inspect_run_lease_binding(handle, lease)
        self.assertEqual(caught.exception.code, "handle_closed")

    def test_campaign_publisher_enforces_semantic_cap_before_formal_write(
        self,
    ) -> None:
        handle = self.published_campaign("semantic-cap")
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            "semantic-cap-run",
            reservation(),
        )
        cap = preflight_v2.CAMPAIGN_CANONICAL_VALUE_CAPS[
            "crosswalk_decision"
        ]
        with self.assertRaisesRegex(
            campaign_contracts.CampaignContractError,
            "artifact_value_overflow",
        ):
            campaign_contracts.publish_capped_run_artifact(
                handle=handle,
                lease=lease,
                artifact_id="oversized-crosswalk",
                artifact_role="run_artifact",
                semantic_role="crosswalk_decision",
                value={"payload": "x" * cap},
                artifact_value_limits=preflight_v2.ARTIFACT_VALUE_LIMITS,
            )
        self.assertNotIn(
            artifact_name("semantic-cap-run", "oversized-crosswalk"),
            {path.name for path in handle.report_path.iterdir()},
        )
        with self.assertRaisesRegex(
            FormalGenerationError,
            "artifact_value_overflow",
        ) as caught:
            formal_namespace.publish_run_artifact(
                handle,
                lease,
                "direct-oversized",
                "run_artifact",
                {"payload": "x" * 524_288},
            )
        self.assertEqual(caught.exception.code, "artifact_value_overflow")

    def test_mutation_sink_binds_active_lease_and_is_one_use(self) -> None:
        campaign = v2_lane.compile_phase1a_campaign(
            ROOT / "calibration/v2"
        )
        policy = {
            "schema_version": 2,
            "suite_generation": GENERATION,
            "campaign_requirements": campaign,
            "gates": [],
        }
        self.manifest = suite_manifest(
            {"instrument_policy_digest": digest_value(policy)}
        )
        handle = self.published_campaign("mutation-sink")
        slot = next(
            row
            for row in campaign["logical_slots"]
            if row["slot_id"]
            == "mutation-single-fd-broker-secret-dataflow"
        )
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            "mutation-sink-run",
            formal_namespace.RunReservation(
                task_id=slot["task_id"],
                arm=slot["arm"],
                attempt=slot["primary_attempt"],
                trial_descriptor_digest=slot[
                    "trial_descriptor_digest"
                ],
            ),
        )
        catalog = json.loads(
            (ROOT / "calibration/v2/critical-mutations.json").read_text(
                encoding="utf-8"
            )
        )
        receipts = campaign_contracts_b.issue_catalog_vector_receipts(
            handle,
            lease,
            catalog,
            policy,
        )
        self.assertEqual(
            tuple(receipt.vector_id for receipt in receipts),
            (
                "single-fd-broker-secret-dataflow--policy-import-hidden",
                (
                    "single-fd-broker-secret-dataflow--"
                    "interpreter-capture-canary"
                ),
                (
                    "single-fd-broker-secret-dataflow--"
                    "response-return-hidden"
                ),
            ),
        )

        def inputs_for(
            receipt: campaign_contracts_b.CatalogVectorReceipt,
        ) -> tuple[
            campaign_contracts_b.VectorApplicationReceipt,
            dict[str, object],
            object,
        ]:
            application_receipt = (
                campaign_contracts_b.issue_vector_application_receipt(
                    receipt,
                    ROOT / "calibration/v2",
                )
            )
            observed = mutation_observer.observe(
                application_receipt
            )
            payload = campaign_contracts.mutation_input_payload(
                category=application_receipt.category,
                mutation_id=application_receipt.mutation_id,
                vector_id=application_receipt.vector_id,
                target_role=application_receipt.target_role,
                target_envelope=json.loads(
                    application_receipt.target_envelope_bytes
                ),
                sut_implementation_digest=observed.sut_implementation_digest,
            )
            return application_receipt, payload, observed

        first_receipt = receipts[0]
        first_application, mutation_input, rejection = inputs_for(
            first_receipt
        )
        second_receipt = receipts[1]
        second_application, second_input, second_rejection = inputs_for(
            second_receipt
        )
        second = campaign_contracts_b.open_mutation_sink(
            handle,
            lease,
            second_application,
        )
        before_cross_vector = {
            path.name for path in handle.report_path.iterdir()
        }
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            second.consume(
                mutation_input=second_input,
                rejection=rejection,
            )
        self.assertEqual(
            {path.name for path in handle.report_path.iterdir()},
            before_cross_vector,
        )
        sink = campaign_contracts_b.open_mutation_sink(
            handle,
            lease,
            first_application,
        )
        fact = sink.consume(
            mutation_input=mutation_input,
            rejection=rejection,
        )
        self.assertEqual(
            fact["run_lease_digest"],
            formal_namespace.inspect_run_lease_binding(
                handle,
                lease,
            ).binding_digest,
        )
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            sink.consume(
                mutation_input=mutation_input,
                rejection=rejection,
            )

        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.open_mutation_sink(
                handle,
                lease,
                first_application,
            )
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.issue_vector_application_receipt(
                copy.copy(receipts[1]),
                ROOT / "calibration/v2",
            )

        second_fact = second.consume(
            mutation_input=second_input,
            rejection=second_rejection,
        )
        self.assertEqual(second_fact["vector_id"], second_receipt.vector_id)
        published_names = {
            path.name for path in handle.report_path.iterdir()
        }
        self.assertEqual(
            len(
                [
                    name
                    for name in published_names
                    if "--artifact--" in name
                ]
            ),
            4,
        )
        atomic_receipt = receipts[2]
        (
            atomic_application,
            atomic_input,
            atomic_rejection,
        ) = inputs_for(atomic_receipt)
        atomic_key = digest_value(
            {
                "vector_id": atomic_receipt.vector_id,
                "vector_ordinal": atomic_receipt.vector_ordinal,
            }
        )[7:31]
        formal_namespace.publish_run_artifact(
            handle,
            lease,
            (
                "mutation-"
                f"{atomic_receipt.vector_ordinal:03d}-rejection-{atomic_key}"
            ),
            "run_artifact",
            {"leaf_kind": "preexisting-conflict"},
        )
        before_atomic = {
            path.name for path in handle.report_path.iterdir()
        }
        atomic_sink = campaign_contracts_b.open_mutation_sink(
            handle,
            lease,
            atomic_application,
        )
        with self.assertRaises(FormalGenerationError):
            atomic_sink.consume(
                mutation_input=atomic_input,
                rejection=atomic_rejection,
            )
        self.assertEqual(
            {path.name for path in handle.report_path.iterdir()},
            before_atomic,
        )
        handle.close()
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.open_mutation_sink(
                handle,
                lease,
                atomic_application,
            )

    def test_catalog_receipts_map_exactly_to_fifty_mutation_runs(self) -> None:
        campaign = v2_lane.compile_phase1a_campaign(
            ROOT / "calibration/v2"
        )
        policy = {
            "schema_version": 2,
            "suite_generation": GENERATION,
            "campaign_requirements": campaign,
            "gates": [],
        }
        self.manifest = suite_manifest(
            {"instrument_policy_digest": digest_value(policy)}
        )
        handle = self.published_campaign("mutation-slot-mapping")
        catalog = json.loads(
            (ROOT / "calibration/v2/critical-mutations.json").read_text(
                encoding="utf-8"
            )
        )
        mutation_slots = [
            slot
            for slot in campaign["logical_slots"]
            if slot["cohort"] == "critical_mutation"
        ]
        self.assertEqual(len(mutation_slots), 50)
        total_vectors = 0
        for index, slot in enumerate(mutation_slots):
            lease = formal_namespace.reserve_run(
                handle,
                GENERATION,
                f"mutation-mapping-{index:02d}",
                formal_namespace.RunReservation(
                    task_id=slot["task_id"],
                    arm=slot["arm"],
                    attempt=slot["primary_attempt"],
                    trial_descriptor_digest=slot[
                        "trial_descriptor_digest"
                    ],
                ),
            )
            receipts = (
                campaign_contracts_b.issue_catalog_vector_receipts(
                    handle,
                    lease,
                    catalog,
                    policy,
                )
            )
            mutation_id = slot["slot_id"].removeprefix("mutation-")
            self.assertEqual(
                {receipt.mutation_id for receipt in receipts},
                {mutation_id},
            )
            total_vectors += len(receipts)
        self.assertEqual(total_vectors, 82)

        selected = mutation_slots[0]
        wrong_lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            "mutation-wrong-task",
            formal_namespace.RunReservation(
                task_id="K-O04"
                if selected["task_id"] != "K-O04"
                else "K-C04",
                arm=selected["arm"],
                attempt=selected["primary_attempt"],
                trial_descriptor_digest=selected[
                    "trial_descriptor_digest"
                ],
            ),
        )
        with self.assertRaises(campaign_contracts_b.CampaignVerifierError):
            campaign_contracts_b.issue_catalog_vector_receipts(
                handle,
                wrong_lease,
                catalog,
                policy,
            )

    def replacement_campaign_entries(
        self,
        handle: formal_namespace.FormalRootHandle,
    ) -> tuple[formal_namespace.PublishedFormalEntry, ...]:
        return (
            self.completed_crosswalk_run(
                handle,
                "replacement-a",
                crosswalk_decision(
                    excluded=True,
                    replacement_allowed=True,
                ),
            ),
            self.completed_crosswalk_run(
                handle,
                "replacement-b",
                crosswalk_decision(
                    excluded=True,
                    replacement_allowed=True,
                ),
            ),
            self.completed_crosswalk_run(
                handle,
                "replacement-z",
                crosswalk_decision(),
            ),
        )

    def assert_error_code(
        self,
        expected: set[str],
        operation: Callable[[], object],
    ) -> FormalGenerationError:
        with self.assertRaises(FormalGenerationError) as caught:
            operation()
        self.assertIn(caught.exception.code, expected)
        return caught.exception

    def test_public_facade_has_exact_exports_owned_by_private_units(self) -> None:
        module_names = (
            "calibration._formal_records",
            "calibration._formal_io",
            "calibration._formal_closure",
        )
        self.assertTrue(
            all(importlib.util.find_spec(name) is not None for name in module_names),
            "approved private ownership modules are missing",
        )
        records = importlib.import_module("calibration._formal_records")
        formal_io = importlib.import_module("calibration._formal_io")
        closure = importlib.import_module("calibration._formal_closure")
        ownership = {
            "PublishedFormalEntry": records,
            "RunReservation": records,
            "RunValidity": records,
            "GenerationClosurePlan": records,
            "RunLease": formal_io,
            "RunLeaseBindingReceipt": formal_io,
            "FormalRootHandle": formal_io,
            "provision_formal_root": formal_io,
            "inspect_run_lease_binding": formal_io,
            "recover_formal_root": closure,
            "publish_suite_manifest": closure,
            "reserve_run": closure,
            "publish_run_artifact": closure,
            "publish_run_artifact_pair": closure,
            "seal_run": closure,
            "seal_generation_index": closure,
        }
        self.assertEqual(
            set(formal_namespace.__all__),
            set(ownership),
        )
        self.assertEqual(
            {
                name
                for name in vars(formal_namespace)
                if not name.startswith("_")
            },
            set(ownership),
        )
        for name, owner in ownership.items():
            with self.subTest(name=name):
                self.assertIs(
                    getattr(formal_namespace, name),
                    getattr(owner, name),
                )

    def test_formal_kernel_never_creates_generation_or_run_directories(self) -> None:
        handle = self.provision("no-dynamic-directories")

        with patch.object(
            _formal_io.os,
            "mkdir",
            side_effect=AssertionError("formal writer attempted mkdir"),
        ):
            formal_namespace.publish_suite_manifest(handle, self.manifest)
            lease = formal_namespace.reserve_run(
                handle,
                GENERATION,
                "run-1",
                reservation(),
            )
            formal_namespace.publish_run_artifact(
                handle,
                lease,
                "evidence-1",
                "run_artifact",
                {"value": 1},
            )
            formal_namespace.seal_run(
                handle,
                lease,
                validity(),
                "completed",
            )

        self.assertEqual(
            [entry for entry in handle.report_path.iterdir() if entry.is_dir()],
            [],
        )

    def test_every_formal_role_rejects_same_content_duplicate(self) -> None:
        handle = self.published_campaign("duplicates")
        self.assert_error_code(
            {"formal_name_exists"},
            lambda: formal_namespace.publish_suite_manifest(
                handle,
                self.manifest,
            ),
        )
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            "run-duplicate",
            reservation(),
        )
        self.assert_error_code(
            {"formal_name_exists"},
            lambda: formal_namespace.reserve_run(
                handle,
                GENERATION,
                "run-duplicate",
                reservation(),
            ),
        )
        formal_namespace.publish_run_artifact(
            handle,
            lease,
            "artifact-duplicate",
            "run_artifact",
            {"value": 1},
        )
        self.assert_error_code(
            {"formal_name_exists"},
            lambda: formal_namespace.publish_run_artifact(
                handle,
                lease,
                "artifact-duplicate",
                "run_artifact",
                {"value": 1},
            ),
        )
        crosswalk = formal_namespace.publish_run_artifact(
            handle,
            lease,
            "crosswalk-duplicate",
            "crosswalk_decision",
            crosswalk_decision(),
        )
        self.assert_error_code(
            {"formal_name_exists"},
            lambda: formal_namespace.publish_run_artifact(
                handle,
                lease,
                "crosswalk-duplicate",
                "crosswalk_decision",
                crosswalk_decision(),
            ),
        )
        with self.assertRaises(FormalGenerationError):
            formal_namespace.publish_run_artifact(
                handle,
                lease,
                "not-an-exact-crosswalk",
                "crosswalk_decision",
                {"replacement_allowed": False},
            )
        with self.assertRaises(FormalGenerationError):
            formal_namespace.publish_run_artifact(
                handle,
                lease,
                "arbitrary-role",
                "producer_status",  # type: ignore[arg-type]
                {"value": 1},
            )
        formal_namespace.seal_run(
            handle,
            lease,
            validity(),
            "completed",
        )
        with self.assertRaises(FormalGenerationError):
            formal_namespace.seal_run(
                handle,
                lease,
                validity(),
                "completed",
            )
        plan = empty_plan(
            included=("run-duplicate",),
            crosswalk=(crosswalk,),
        )
        formal_namespace.seal_generation_index(handle, plan)
        self.assert_error_code(
            {"generation_sealed"},
            lambda: formal_namespace.seal_generation_index(handle, plan),
        )

    def test_crosswalk_value_is_snapshotted_and_validated_after_lock_wait(
        self,
    ) -> None:
        handle = self.published_campaign("crosswalk-lock-snapshot")
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            "crosswalk-lock-run",
            reservation(),
        )
        decision = crosswalk_decision()
        lock_attempted = threading.Event()
        errors: list[BaseException] = []
        real_exclusive = _formal_io._exclusive_handle

        @contextmanager
        def barrier_exclusive(
            selected: formal_namespace.FormalRootHandle,
        ):
            lock_attempted.set()
            with real_exclusive(selected):
                yield

        def publish() -> None:
            try:
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "mutable-crosswalk",
                    "crosswalk_decision",
                    decision,
                )
            except BaseException as error:
                errors.append(error)

        handle.process_mutex.acquire()
        mutex_released = False
        try:
            with patch.object(
                _formal_io,
                "_exclusive_handle",
                barrier_exclusive,
            ):
                worker = threading.Thread(target=publish)
                worker.start()
                reached_barrier = lock_attempted.wait(5)
                decision["replacement_allowed"] = True
                handle.process_mutex.release()
                mutex_released = True
                worker.join(5)
        finally:
            if not mutex_released:
                handle.process_mutex.release()

        self.assertTrue(reached_barrier)
        self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], FormalGenerationError)
        self.assertEqual(
            errors[0].code,  # type: ignore[union-attr]
            "invalid_crosswalk_decision",
        )
        self.assertFalse(
            (
                handle.report_path
                / artifact_name("crosswalk-lock-run", "mutable-crosswalk")
            ).exists()
        )

    def test_two_processes_cannot_both_reserve_the_same_run(self) -> None:
        handle = self.published_campaign("concurrent")
        root = handle.report_path
        suite_digest = self.manifest.digest
        handle.close()
        context = multiprocessing.get_context("fork")
        start = context.Event()
        results = context.Queue()
        workers = [
            context.Process(
                target=reserve_worker,
                args=(str(root), suite_digest, start, results),
            )
            for _ in range(2)
        ]
        for worker in workers:
            worker.start()
        start.set()
        for worker in workers:
            worker.join(10)
        self.assertTrue(all(not worker.is_alive() for worker in workers))
        observed: list[str] = []
        for _ in workers:
            try:
                observed.append(results.get(timeout=2))
            except queue.Empty:
                self.fail("reservation worker returned no result")
        self.assertEqual(observed.count("RunLease"), 1)
        loser = next(item for item in observed if item != "RunLease")
        self.assertIn(loser, {"formal_root_busy", "formal_name_exists"})

    def test_created_fd_and_final_name_must_keep_the_same_inode(self) -> None:
        handle = self.published_campaign("inode-drift")
        run_id = "inode-target"
        target = handle.report_path / reservation_name(run_id)
        displaced = handle.report_path / "host-displaced"
        opened = threading.Event()
        proceed = threading.Event()
        errors: list[BaseException] = []
        real_write = os.write

        def pause_first_write(descriptor: int, value: bytes) -> int:
            if not opened.is_set():
                opened.set()
                if not proceed.wait(5):
                    raise RuntimeError("inode replacement barrier timed out")
            return real_write(descriptor, value)

        def publish() -> None:
            try:
                formal_namespace.reserve_run(
                    handle,
                    GENERATION,
                    run_id,
                    reservation(),
                )
            except BaseException as error:
                errors.append(error)

        with patch.object(
            _formal_io.os,
            "write",
            side_effect=pause_first_write,
        ):
            worker = threading.Thread(target=publish)
            worker.start()
            self.assertTrue(opened.wait(5), "final-name openat was not reached")
            target.rename(displaced)
            target.write_bytes(b"{}\n")
            target.chmod(0o600)
            proceed.set()
            worker.join(5)

        self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], FormalGenerationError)
        self.assert_error_code(
            {"campaign_invalid"},
            lambda: formal_namespace.reserve_run(
                handle,
                GENERATION,
                "later-run",
                reservation(),
            ),
        )

    def test_root_or_lock_binding_drift_invalidates_the_campaign(self) -> None:
        root_handle = self.published_campaign("root-binding")
        root_path = root_handle.report_path
        displaced_root = root_path.with_name(root_path.name + "-displaced")
        root_path.rename(displaced_root)
        root_path.mkdir(mode=0o700)
        self.assert_error_code(
            {"campaign_invalid"},
            lambda: formal_namespace.reserve_run(
                root_handle,
                GENERATION,
                "root-drift",
                reservation(),
            ),
        )

        lock_handle = self.published_campaign("lock-binding")
        lock_path = lock_handle.report_path / "formal-root.lock"
        displaced_lock = lock_handle.report_path / "formal-root.lock.displaced"
        lock_path.rename(displaced_lock)
        lock_path.write_bytes(b"")
        lock_path.chmod(0o600)
        self.assert_error_code(
            {"campaign_invalid"},
            lambda: formal_namespace.reserve_run(
                lock_handle,
                GENERATION,
                "lock-drift",
                reservation(),
            ),
        )

    def test_suite_structural_drift_permanently_invalidates_handle(self) -> None:
        for drift, operation in (
            ("mode", "reserve"),
            ("inode", "reserve"),
            ("name_unavailable", "seal"),
            ("link_metadata", "reserve"),
            ("size_limit", "reserve"),
        ):
            with self.subTest(drift=drift, operation=operation):
                handle = self.published_campaign(f"suite-{drift}")
                active_lease = formal_namespace.reserve_run(
                    handle,
                    GENERATION,
                    f"active-{drift}",
                    reservation(),
                )
                suite_path = handle.report_path / suite_name()
                original_bytes = suite_path.read_bytes()
                displaced = self.base / f"{drift}-displaced-suite"
                alias = self.base / f"{drift}-suite-alias"

                if drift == "mode":
                    suite_path.chmod(0o640)

                    def restore() -> None:
                        suite_path.chmod(0o600)

                elif drift == "inode":
                    suite_path.rename(displaced)
                    suite_path.write_bytes(original_bytes)
                    suite_path.chmod(0o600)

                    def restore() -> None:
                        suite_path.unlink()
                        displaced.rename(suite_path)

                elif drift == "name_unavailable":
                    suite_path.rename(displaced)

                    def restore() -> None:
                        displaced.rename(suite_path)

                elif drift == "link_metadata":
                    os.link(suite_path, alias)

                    def restore() -> None:
                        alias.unlink()

                else:
                    descriptor = os.open(suite_path, os.O_WRONLY)
                    try:
                        os.ftruncate(descriptor, MAX_SINGLE_BYTES + 1)
                    finally:
                        os.close(descriptor)

                    def restore() -> None:
                        suite_path.write_bytes(original_bytes)

                try:
                    with self.assertRaises(FormalGenerationError):
                        if operation == "seal":
                            formal_namespace.seal_generation_index(
                                handle,
                                empty_plan(),
                            )
                        else:
                            formal_namespace.reserve_run(
                                handle,
                                GENERATION,
                                f"probe-{drift}",
                                reservation(),
                            )
                finally:
                    restore()

                blocked_operations = (
                    (
                        "reserve",
                        lambda: formal_namespace.reserve_run(
                            handle,
                            GENERATION,
                            f"after-{drift}",
                            reservation(),
                        ),
                    ),
                    (
                        "publish",
                        lambda: formal_namespace.publish_run_artifact(
                            handle,
                            active_lease,
                            f"after-{drift}",
                            "run_artifact",
                            {"unexpected": True},
                        ),
                    ),
                    (
                        "seal_run",
                        lambda: formal_namespace.seal_run(
                            handle,
                            active_lease,
                            validity(),
                            "completed",
                        ),
                    ),
                    (
                        "seal_generation",
                        lambda: formal_namespace.seal_generation_index(
                            handle,
                            empty_plan(),
                        ),
                    ),
                )
                for blocked_name, blocked in blocked_operations:
                    with self.subTest(
                        drift=drift,
                        blocked_operation=blocked_name,
                    ):
                        self.assert_error_code(
                            {"campaign_invalid"},
                            blocked,
                        )

    def test_close_waits_for_inflight_publication_before_revoking_leases(
        self,
    ) -> None:
        handle = self.published_campaign("close-publication-race")
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            "close-race-run",
            reservation(),
        )
        write_started = threading.Event()
        allow_write = threading.Event()
        close_started = threading.Event()
        close_returned = threading.Event()
        publications: list[formal_namespace.PublishedFormalEntry] = []
        errors: list[BaseException] = []
        real_write = os.write

        def blocked_write(descriptor: int, value: bytes) -> int:
            if not write_started.is_set():
                write_started.set()
                if not allow_write.wait(5):
                    raise RuntimeError("close/publication barrier timed out")
            return real_write(descriptor, value)

        def publish() -> None:
            try:
                publications.append(
                    formal_namespace.publish_run_artifact(
                        handle,
                        lease,
                        "close-race-artifact",
                        "run_artifact",
                        {"observed": True},
                    )
                )
            except BaseException as error:
                errors.append(error)

        def close() -> None:
            close_started.set()
            handle.close()
            close_returned.set()

        with patch.object(
            _formal_io.os,
            "write",
            side_effect=blocked_write,
        ):
            publisher = threading.Thread(target=publish)
            publisher.start()
            self.assertTrue(write_started.wait(5))
            closer = threading.Thread(target=close)
            closer.start()
            self.assertTrue(close_started.wait(5))
            closed_before_publication_finished = close_returned.wait(0.25)
            allow_write.set()
            publisher.join(5)
            closer.join(5)

        self.assertFalse(publisher.is_alive())
        self.assertFalse(closer.is_alive())
        self.assertFalse(closed_before_publication_finished)
        self.assertEqual(errors, [])
        self.assertEqual(len(publications), 1)
        self.assertTrue(close_returned.is_set())
        self.assert_error_code(
            {"handle_closed"},
            lambda: formal_namespace.publish_run_artifact(
                handle,
                lease,
                "after-close",
                "run_artifact",
                {"observed": False},
            ),
        )

    def test_unlock_failure_after_publication_cannot_return_success(self) -> None:
        handle = self.published_campaign("unlock-failure")
        real_flock = _formal_io.fcntl.flock

        def fail_unlock(descriptor: int, operation: int) -> object:
            if operation == _formal_io.fcntl.LOCK_UN:
                raise OSError(errno.EIO, "injected unlock failure")
            return real_flock(descriptor, operation)

        with patch.object(
            _formal_io.fcntl,
            "flock",
            side_effect=fail_unlock,
        ):
            with self.assertRaises(FormalGenerationError) as caught:
                formal_namespace.reserve_run(
                    handle,
                    GENERATION,
                    "unlock-failure-run",
                    reservation(),
                )

        self.assertEqual(caught.exception.code, "campaign_invalid")
        self.assert_error_code(
            {"campaign_invalid"},
            lambda: formal_namespace.reserve_run(
                handle,
                GENERATION,
                "after-unlock-failure",
                reservation(),
            ),
        )

    def test_lock_is_regular_host_owned_mode_0600_single_link(self) -> None:
        def recover(path: Path) -> object:
            return formal_namespace.recover_formal_root(
                path,
                GENERATION,
                self.manifest.digest,
            )

        mode_handle = self.published_campaign("lock-mode")
        mode_path = mode_handle.report_path
        mode_handle.close()
        (mode_path / "formal-root.lock").chmod(0o640)
        with self.assertRaises(FormalGenerationError):
            recover(mode_path)

        type_handle = self.published_campaign("lock-type")
        type_path = type_handle.report_path
        type_handle.close()
        (type_path / "formal-root.lock").unlink()
        (type_path / "formal-root.lock").mkdir()
        with self.assertRaises(FormalGenerationError):
            recover(type_path)

        link_handle = self.published_campaign("lock-link")
        link_path = link_handle.report_path
        link_handle.close()
        os.link(
            link_path / "formal-root.lock",
            link_path / "formal-root.lock.alias",
        )
        with self.assertRaises(FormalGenerationError):
            recover(link_path)

        owner_handle = self.published_campaign("lock-owner")
        owner_path = owner_handle.report_path
        owner_handle.close()
        with patch.object(
            _formal_io.os,
            "getuid",
            return_value=os.getuid() + 1,
        ):
            with self.assertRaises(FormalGenerationError):
                recover(owner_path)

    def test_identifier_keys_are_unambiguous_and_fit_name_max(self) -> None:
        handle = self.published_campaign("identifier-keys")
        first_id = "run.with_every-_delimiter"
        second_id = "run-with_every.delimiter"
        first = formal_namespace.reserve_run(
            handle,
            GENERATION,
            first_id,
            reservation(),
        )
        second = formal_namespace.reserve_run(
            handle,
            GENERATION,
            second_id,
            reservation(),
        )
        first_artifact = formal_namespace.publish_run_artifact(
            handle,
            first,
            "artifact.with_every-_delimiter",
            "run_artifact",
            {"value": 1},
        )
        second_artifact = formal_namespace.publish_run_artifact(
            handle,
            second,
            "artifact-with_every.delimiter",
            "run_artifact",
            {"value": 2},
        )

        self.assertNotEqual(first_artifact.name, second_artifact.name)
        self.assertEqual(
            first_artifact.name,
            artifact_name(first_id, "artifact.with_every-_delimiter"),
        )
        self.assertEqual(
            len(("run--" + "a" * 64 + "--artifact--" + "b" * 64 + ".json").encode()),
            150,
        )
        self.assertGreaterEqual(handle.name_max, 150)

    def test_name_max_or_root_limits_unavailable_fail_closed(self) -> None:
        with patch.object(_formal_io.os, "fpathconf", return_value=149):
            with self.assertRaises(FormalGenerationError):
                formal_namespace.provision_formal_root(
                    self.campaign_path("name-max")
                )
        with patch.object(
            _formal_io.os,
            "fpathconf",
            side_effect=OSError("unavailable"),
        ):
            with self.assertRaises(FormalGenerationError):
                formal_namespace.provision_formal_root(
                    self.campaign_path("name-max-unavailable")
                )

        entry_handle = self.published_campaign("entry-over")
        for index in range(1022):
            create_sparse_entry(
                entry_handle.report_path,
                artifact_name(f"poison-{index}", "partial"),
                0,
            )
        self.assert_error_code(
            {"root_entry_limit_exceeded"},
            lambda: formal_namespace.reserve_run(
                entry_handle,
                GENERATION,
                "entry-overflow",
                reservation(),
            ),
        )

        total_handle = self.published_campaign("total-over")
        for index in range(64):
            create_sparse_entry(
                total_handle.report_path,
                artifact_name(f"large-{index}", "partial"),
                MAX_SINGLE_BYTES,
            )
        self.assert_error_code(
            {"root_total_bytes_exceeded"},
            lambda: formal_namespace.reserve_run(
                total_handle,
                GENERATION,
                "total-overflow",
                reservation(),
            ),
        )

        single_handle = self.published_campaign("single-over")
        create_sparse_entry(
            single_handle.report_path,
            reservation_name("oversized"),
            MAX_SINGLE_BYTES + 1,
        )
        self.assert_error_code(
            {"single_file_limit_exceeded"},
            lambda: formal_namespace.reserve_run(
                single_handle,
                GENERATION,
                "another-run",
                reservation(),
            ),
        )

    def test_entry_limit_counts_lock_and_generation_index(self) -> None:
        accepted = self.published_campaign("entry-boundary")
        for index in range(1021):
            create_sparse_entry(
                accepted.report_path,
                artifact_name(f"accepted-{index}", "partial"),
                0,
            )
        formal_namespace.seal_generation_index(accepted, empty_plan())
        self.assertEqual(len(list(accepted.report_path.iterdir())), 1024)

        rejected = self.published_campaign("entry-boundary-over")
        for index in range(1022):
            create_sparse_entry(
                rejected.report_path,
                artifact_name(f"rejected-{index}", "partial"),
                0,
            )
        self.assert_error_code(
            {"root_entry_limit_exceeded"},
            lambda: formal_namespace.seal_generation_index(
                rejected,
                empty_plan(),
            ),
        )

    def test_total_bytes_excludes_only_lock_and_external_attestation(self) -> None:
        handle = self.published_campaign("byte-accounting")
        before = _formal_io._root_usage(handle)
        lock_path = handle.report_path / "formal-root.lock"
        lock_path.write_bytes(b"L" * 8192)
        external_report = handle.report_path.with_suffix(".report.json")
        external_report.write_bytes(b"R" * 16384)
        after_external = _formal_io._root_usage(handle)
        self.assertEqual(after_external.business_bytes, before.business_bytes)

        partial_name = artifact_name("poisoned", "partial")
        create_sparse_entry(handle.report_path, partial_name, 257)
        after_business = _formal_io._root_usage(handle)
        self.assertEqual(
            after_business.business_bytes,
            before.business_bytes + 257,
        )
        generation_entry = formal_namespace.seal_generation_index(
            handle,
            empty_plan(),
        )
        sealed_usage = _formal_io._root_usage(handle)
        self.assertEqual(
            sealed_usage.business_bytes,
            before.business_bytes + 257 + generation_entry.size,
        )

    def test_total_byte_limit_accepts_exact_boundary_and_rejects_next_byte(
        self,
    ) -> None:
        handle = self.published_campaign("exact-total-byte-boundary")
        suite_size = (
            handle.report_path / suite_name()
        ).stat().st_size
        full_entry_count = 63
        remaining = (
            MAX_TOTAL_BYTES
            - suite_size
            - full_entry_count * MAX_SINGLE_BYTES
        )
        self.assertGreater(remaining, 0)
        self.assertLessEqual(remaining, MAX_SINGLE_BYTES)
        for index in range(full_entry_count):
            create_sparse_entry(
                handle.report_path,
                artifact_name(f"exact-total-{index}", "partial"),
                MAX_SINGLE_BYTES,
            )
        remainder_path = (
            handle.report_path
            / artifact_name("exact-total-remainder", "partial")
        )
        create_sparse_entry(
            handle.report_path,
            remainder_path.name,
            remaining,
        )
        business_total = sum(
            path.stat().st_size
            for path in handle.report_path.iterdir()
            if path.name != "formal-root.lock"
        )
        self.assertEqual(business_total, MAX_TOTAL_BYTES)
        root = handle.report_path
        handle.close()

        accepted = formal_namespace.recover_formal_root(
            root,
            GENERATION,
            self.manifest.digest,
        )
        accepted.close()

        descriptor = os.open(remainder_path, os.O_WRONLY)
        try:
            os.ftruncate(descriptor, remaining + 1)
        finally:
            os.close(descriptor)
        with self.assertRaises(FormalGenerationError) as caught:
            formal_namespace.recover_formal_root(
                root,
                GENERATION,
                self.manifest.digest,
            )
        self.assertEqual(
            caught.exception.code,
            "root_total_bytes_exceeded",
        )

    def test_single_file_limit_applies_to_every_business_role(self) -> None:
        for role in (
            "suite_manifest",
            "run_reservation",
            "run_artifact",
            "crosswalk_decision",
            "run_index",
            "generation_index",
        ):
            with self.subTest(role=role, boundary="accepted"):
                accepted = self.provision(f"{role}-single-exact")
                accepted_intent = _formal_records._PublicationIntent(
                    role=role,
                    generation=GENERATION,
                    run_id=(
                        f"{role}-exact-run"
                        if role
                        in {
                            "run_reservation",
                            "run_artifact",
                            "crosswalk_decision",
                            "run_index",
                        }
                        else None
                    ),
                    artifact_id=(
                        f"{role}-exact-artifact"
                        if role in {"run_artifact", "crosswalk_decision"}
                        else None
                    ),
                    value="x" * (MAX_SINGLE_BYTES - 3),
                )
                with _formal_io._exclusive_handle(accepted):
                    entry = _formal_io._publish_direct_final_locked(
                        accepted,
                        accepted_intent,
                    )
                self.assertEqual(entry.role, role)
                self.assertEqual(entry.size, MAX_SINGLE_BYTES)
            with self.subTest(role=role, boundary="rejected"):
                rejected = self.provision(f"{role}-single-over")
                rejected_intent = _formal_records._PublicationIntent(
                    role=role,
                    generation=GENERATION,
                    run_id=(
                        f"{role}-over-run"
                        if role
                        in {
                            "run_reservation",
                            "run_artifact",
                            "crosswalk_decision",
                            "run_index",
                        }
                        else None
                    ),
                    artifact_id=(
                        f"{role}-over-artifact"
                        if role in {"run_artifact", "crosswalk_decision"}
                        else None
                    ),
                    value="x" * (MAX_SINGLE_BYTES - 2),
                )
                with _formal_io._exclusive_handle(rejected):
                    with self.assertRaises(FormalGenerationError) as caught:
                        _formal_io._publish_direct_final_locked(
                            rejected,
                            rejected_intent,
                        )
                self.assertEqual(
                    caught.exception.code,
                    "single_file_limit_exceeded",
                )
                self.assertEqual(
                    set(path.name for path in rejected.report_path.iterdir()),
                    {"formal-root.lock"},
                )

    def test_partial_suite_or_generation_index_invalidates_campaign(self) -> None:
        partial_suite = self.provision("partial-suite")
        suite_root = partial_suite.report_path
        partial_suite.close()
        create_sparse_entry(suite_root, suite_name(), 0)
        with self.assertRaises(FormalGenerationError):
            formal_namespace.recover_formal_root(
                suite_root,
                GENERATION,
                self.manifest.digest,
            )

        partial_generation = self.published_campaign("partial-generation")
        generation_root = partial_generation.report_path
        partial_generation.close()
        create_sparse_entry(
            generation_root,
            generation_index_name(),
            17,
        )
        with self.assertRaises(FormalGenerationError):
            formal_namespace.recover_formal_root(
                generation_root,
                GENERATION,
                self.manifest.digest,
            )

        foreign_generation = self.published_campaign("foreign-generation")
        foreign_root = foreign_generation.report_path
        foreign_generation.close()
        create_sparse_entry(
            foreign_root,
            "generation--" + ("f" * 64) + "--index.json",
            0,
        )
        with self.assertRaises(FormalGenerationError):
            formal_namespace.recover_formal_root(
                foreign_root,
                GENERATION,
                self.manifest.digest,
            )

    def test_partial_reservation_artifact_or_run_index_is_poisoned(self) -> None:
        for role, name_factory in (
            ("reservation", lambda run: reservation_name(run)),
            ("artifact", lambda run: artifact_name(run, "partial")),
            ("run_index", lambda run: run_index_name(run)),
        ):
            handle = self.published_campaign(f"partial-{role}")
            run_id = f"poisoned-{role}"
            create_sparse_entry(handle.report_path, name_factory(run_id), 13)
            with self.subTest(role=role):
                self.assert_error_code(
                    {"run_poisoned", "formal_name_exists"},
                    lambda: formal_namespace.reserve_run(
                        handle,
                        GENERATION,
                        run_id,
                        reservation(),
                    ),
                )
                with self.assertRaises(FormalGenerationError):
                    formal_namespace.seal_generation_index(
                        handle,
                        empty_plan(included=(run_id,)),
                    )
                formal_namespace.seal_generation_index(
                    handle,
                    empty_plan(),
                )

    def test_structural_drift_during_closure_read_invalidates_campaign(
        self,
    ) -> None:
        handle = self.published_campaign("closure-structural-drift")
        run_id = "drifting-run"
        self.completed_run(handle, run_id)
        target = handle.report_path / reservation_name(run_id)
        displaced = self.base / "displaced-reservation"
        target_inode = target.stat().st_ino
        read_started = threading.Event()
        allow_read = threading.Event()
        errors: list[BaseException] = []
        real_read = os.read

        def blocked_read(descriptor: int, size: int) -> bytes:
            if (
                os.fstat(descriptor).st_ino == target_inode
                and not read_started.is_set()
            ):
                read_started.set()
                if not allow_read.wait(5):
                    raise RuntimeError("closure read barrier timed out")
            return real_read(descriptor, size)

        def seal() -> None:
            try:
                formal_namespace.seal_generation_index(
                    handle,
                    empty_plan(),
                )
            except BaseException as error:
                errors.append(error)

        with patch.object(
            _formal_io.os,
            "read",
            side_effect=blocked_read,
        ):
            worker = threading.Thread(target=seal)
            worker.start()
            self.assertTrue(read_started.wait(5))
            target.rename(displaced)
            target.write_bytes(canonical_bytes({"host": "replacement"}))
            target.chmod(0o600)
            allow_read.set()
            worker.join(5)

        self.assertFalse(worker.is_alive())
        self.assertEqual(len(errors), 1)
        self.assertIsInstance(errors[0], FormalGenerationError)
        self.assertFalse(
            (handle.report_path / generation_index_name()).exists()
        )
        self.assert_error_code(
            {"campaign_invalid"},
            lambda: formal_namespace.reserve_run(
                handle,
                GENERATION,
                "after-structural-drift",
                reservation(),
            ),
        )

    def test_recovered_handle_cannot_rebuild_an_old_run_lease(self) -> None:
        original = self.published_campaign("old-lease")
        root = original.report_path
        lease = formal_namespace.reserve_run(
            original,
            GENERATION,
            "old-run",
            reservation(),
        )
        original.close()
        recovered = formal_namespace.recover_formal_root(
            root,
            GENERATION,
            self.manifest.digest,
        )
        self.addCleanup(recovered.close)

        self.assert_error_code(
            {"invalid_run_lease"},
            lambda: formal_namespace.publish_run_artifact(
                recovered,
                lease,
                "late-artifact",
                "run_artifact",
                {"value": 1},
            ),
        )
        self.assert_error_code(
            {"invalid_run_lease"},
            lambda: formal_namespace.seal_run(
                recovered,
                lease,
                validity(),
                "completed",
            ),
        )
        self.assert_error_code(
            {"formal_name_exists", "run_poisoned"},
            lambda: formal_namespace.reserve_run(
                recovered,
                GENERATION,
                "old-run",
                reservation(),
            ),
        )

    def test_forked_process_must_recover_instead_of_using_inherited_lease(
        self,
    ) -> None:
        if not hasattr(os, "fork"):
            self.skipTest("requires fork")
        handle = self.published_campaign("forked-lease")
        lease = formal_namespace.reserve_run(
            handle,
            GENERATION,
            "parent-run",
            reservation(),
        )
        read_fd, write_fd = os.pipe()
        child_pid = os.fork()
        if child_pid == 0:
            os.close(read_fd)
            outcome: list[str] = []
            try:
                formal_namespace.publish_run_artifact(
                    handle,
                    lease,
                    "forked-artifact",
                    "run_artifact",
                    {"child": True},
                )
                outcome.append("inherited-published")
            except FormalGenerationError as error:
                outcome.append(error.code)
                recovered = None
                try:
                    recovered = formal_namespace.recover_formal_root(
                        handle.report_path,
                        GENERATION,
                        self.manifest.digest,
                    )
                    child_lease = formal_namespace.reserve_run(
                        recovered,
                        GENERATION,
                        "child-recovered-run",
                        reservation(),
                    )
                    outcome.append(
                        "recovered"
                        if isinstance(child_lease, formal_namespace.RunLease)
                        else "wrong-lease-type"
                    )
                except FormalGenerationError as recovery_error:
                    outcome.append("recovery-" + recovery_error.code)
                finally:
                    if recovered is not None:
                        recovered.close()
            try:
                os.write(write_fd, "|".join(outcome).encode("utf-8"))
            finally:
                os.close(write_fd)
            os._exit(0)

        os.close(write_fd)
        _, status = os.waitpid(child_pid, 0)
        encoded = os.read(read_fd, 4096)
        os.close(read_fd)

        self.assertTrue(os.WIFEXITED(status))
        self.assertEqual(os.WEXITSTATUS(status), 0)
        self.assertEqual(
            encoded.decode("utf-8"),
            "process_identity_mismatch|recovered",
        )
        self.assertFalse(
            (handle.report_path / artifact_name(
                "parent-run",
                "forked-artifact",
            )).exists()
        )

    def test_fork_recovery_rebuilds_registry_when_parent_mutex_is_locked(
        self,
    ) -> None:
        if not hasattr(os, "fork"):
            self.skipTest("requires fork")
        handle = self.published_campaign("forked-locked-mutex")
        same_process = formal_namespace.recover_formal_root(
            handle.report_path,
            GENERATION,
            self.manifest.digest,
        )
        self.assertIs(same_process.process_mutex, handle.process_mutex)
        same_process.close()

        mutex_held = threading.Event()
        release_mutex = threading.Event()

        def hold_mutex() -> None:
            with handle.process_mutex:
                mutex_held.set()
                release_mutex.wait(10)

        holder = threading.Thread(target=hold_mutex)
        holder.start()
        self.assertTrue(mutex_held.wait(5))

        read_fd, write_fd = os.pipe()
        with warnings.catch_warnings():
            warnings.filterwarnings(
                "ignore",
                message=r"This process .* is multi-threaded, use of fork",
                category=DeprecationWarning,
            )
            child_pid = os.fork()
        if child_pid == 0:
            os.close(read_fd)
            try:
                recovered = formal_namespace.recover_formal_root(
                    handle.report_path,
                    GENERATION,
                    self.manifest.digest,
                )
                outcome = (
                    "process-local"
                    if recovered.process_mutex is not handle.process_mutex
                    else "inherited-mutex"
                )
            except BaseException as error:
                outcome = f"error:{type(error).__name__}:{error}"
            try:
                os.write(write_fd, outcome.encode("utf-8"))
            finally:
                os.close(write_fd)
            os._exit(0)

        os.close(write_fd)
        child_reaped = False
        try:
            readable, _, _ = select.select([read_fd], [], [], 5)
            completed_in_time = bool(readable)
            if completed_in_time:
                encoded = os.read(read_fd, 4096)
            else:
                encoded = b""
                os.kill(child_pid, signal.SIGKILL)
            _, status = os.waitpid(child_pid, 0)
            child_reaped = True
        finally:
            if not child_reaped:
                try:
                    os.kill(child_pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                os.waitpid(child_pid, 0)
            os.close(read_fd)
            release_mutex.set()
            holder.join(5)

        self.assertFalse(holder.is_alive())
        self.assertTrue(
            completed_in_time,
            "child recovery blocked on the inherited locked mutex",
        )
        self.assertTrue(os.WIFEXITED(status))
        self.assertEqual(os.WEXITSTATUS(status), 0)
        self.assertEqual(encoded.decode("utf-8"), "process-local")

    def test_run_index_binds_reservation_and_complete_artifact_set(self) -> None:
        def completed(label: str) -> tuple[
            formal_namespace.FormalRootHandle,
            str,
        ]:
            handle = self.published_campaign(label)
            run_id = "bound-run"
            self.completed_run(handle, run_id)
            return handle, run_id

        removed, removed_run = completed("run-index-remove")
        (removed.report_path / artifact_name(removed_run, "ordinary-evidence")).unlink()
        with self.assertRaises(FormalGenerationError):
            formal_namespace.seal_generation_index(
                removed,
                empty_plan(included=(removed_run,)),
            )

        added, added_run = completed("run-index-add")
        create_sparse_entry(
            added.report_path,
            artifact_name(added_run, "host-extra"),
            0,
        )
        with self.assertRaises(FormalGenerationError):
            formal_namespace.seal_generation_index(
                added,
                empty_plan(included=(added_run,)),
            )

        changed, changed_run = completed("run-index-change")
        changed_path = (
            changed.report_path
            / artifact_name(changed_run, "ordinary-evidence")
        )
        changed_path.write_bytes(canonical_bytes({"host": "changed"}))
        changed_path.chmod(0o600)
        with self.assertRaises(FormalGenerationError):
            formal_namespace.seal_generation_index(
                changed,
                empty_plan(included=(changed_run,)),
            )

    def test_generation_index_rejects_missing_extra_or_self_reference(self) -> None:
        def sealed(
            label: str,
            *,
            with_crosswalk: bool = False,
        ) -> tuple[Path, dict[str, object]]:
            handle = self.published_campaign(label)
            if with_crosswalk:
                excluded_lease = formal_namespace.reserve_run(
                    handle,
                    GENERATION,
                    "excluded-run",
                    reservation(),
                )
                crosswalk = formal_namespace.publish_run_artifact(
                    handle,
                    excluded_lease,
                    "crosswalk-decision",
                    "crosswalk_decision",
                    crosswalk_decision(excluded=True),
                )
                formal_namespace.seal_run(
                    handle,
                    excluded_lease,
                    validity(),
                    "completed",
                )
                self.completed_run(handle, "included-run")
                plan = empty_plan(
                    included=("included-run",),
                    excluded=("excluded-run",),
                    crosswalk=(crosswalk,),
                )
            else:
                self.completed_run(handle, "sealed-run")
                plan = empty_plan(included=("sealed-run",))
            formal_namespace.seal_generation_index(
                handle,
                plan,
            )
            root = handle.report_path
            handle.close()
            path = root / generation_index_name()
            return root, json.loads(path.read_text(encoding="utf-8"))

        for relation in ("missing", "extra", "self", "crosswalk"):
            root, payload = sealed(
                f"generation-relation-{relation}",
                with_crosswalk=relation == "crosswalk",
            )
            index_path = root / generation_index_name()
            if relation == "missing":
                payload["closure_entries"].pop()  # type: ignore[union-attr]
            elif relation == "extra":
                payload["closure_names"].append("run--" + "f" * 64 + "--index.json")  # type: ignore[union-attr]
            elif relation == "self":
                payload["closure_names"].append(generation_index_name())  # type: ignore[union-attr]
            else:
                payload["crosswalk_decision_entries"] = []
            index_path.write_bytes(canonical_bytes(payload))
            index_path.chmod(0o600)
            with self.subTest(relation=relation):
                with self.assertRaises(FormalGenerationError):
                    formal_namespace.recover_formal_root(
                        root,
                        GENERATION,
                        self.manifest.digest,
                    )

    def test_generation_seal_rejects_duplicate_replacement_source_edges(
        self,
    ) -> None:
        handle = self.published_campaign("duplicate-replacement-source")
        crosswalk_entries = self.replacement_campaign_entries(handle)
        plan = empty_plan(
            included=("replacement-z",),
            excluded=("replacement-a", "replacement-b"),
            crosswalk=crosswalk_entries,
            replacements=(
                ("replacement-a", "replacement-b"),
                ("replacement-a", "replacement-z"),
                ("replacement-b", "replacement-a"),
            ),
        )

        self.assert_error_code(
            {"invalid_closure_plan"},
            lambda: formal_namespace.seal_generation_index(handle, plan),
        )
        self.assertFalse(
            (handle.report_path / generation_index_name()).exists()
        )

    def test_generation_recovery_rejects_duplicate_replacement_source_edges(
        self,
    ) -> None:
        handle = self.published_campaign(
            "duplicate-replacement-source-recovery"
        )
        crosswalk_entries = self.replacement_campaign_entries(handle)
        valid_plan = empty_plan(
            included=("replacement-z",),
            excluded=("replacement-a", "replacement-b"),
            crosswalk=crosswalk_entries,
            replacements=(
                ("replacement-a", "replacement-z"),
                ("replacement-b", "replacement-z"),
            ),
        )
        generation_entry = formal_namespace.seal_generation_index(
            handle,
            valid_plan,
        )
        root = handle.report_path
        index_path = root / generation_entry.name
        payload = json.loads(index_path.read_text(encoding="utf-8"))
        payload["replacements"] = [
            {
                "source_run_id": "replacement-a",
                "replacement_run_id": "replacement-b",
            },
            {
                "source_run_id": "replacement-a",
                "replacement_run_id": "replacement-z",
            },
            {
                "source_run_id": "replacement-b",
                "replacement_run_id": "replacement-a",
            },
        ]
        index_path.write_bytes(canonical_bytes(payload))
        index_path.chmod(0o600)
        handle.close()

        with self.assertRaises(FormalGenerationError) as caught:
            formal_namespace.recover_formal_root(
                root,
                GENERATION,
                self.manifest.digest,
            )
        self.assertEqual(caught.exception.code, "invalid_closure_plan")

    def test_generation_index_closure_formula_excludes_lock_and_itself(self) -> None:
        handle = self.published_campaign("closure-formula")
        self.completed_run(handle, "valid-run")
        self.completed_run(handle, "another-valid-run")
        poisoned_name = reservation_name("poisoned-run")
        create_sparse_entry(handle.report_path, poisoned_name, 11)

        generation_entry = formal_namespace.seal_generation_index(
            handle,
            empty_plan(included=("another-valid-run", "valid-run")),
        )
        payload = json.loads(
            (handle.report_path / generation_entry.name).read_text(
                encoding="utf-8"
            )
        )
        actual_names = {entry.name for entry in handle.report_path.iterdir()}
        closure_names = set(payload["closure_names"])

        self.assertEqual(
            actual_names,
            {"formal-root.lock", generation_entry.name} | closure_names,
        )
        self.assertNotIn("formal-root.lock", closure_names)
        self.assertNotIn(generation_entry.name, closure_names)
        self.assertIn(suite_name(), closure_names)
        self.assertIn(poisoned_name, closure_names)
        root = handle.report_path
        handle.close()
        recovered = formal_namespace.recover_formal_root(
            root,
            GENERATION,
            self.manifest.digest,
        )
        recovered.close()

    def test_generation_index_prevents_all_later_writes(self) -> None:
        handle = self.published_campaign("sealed-writers")
        lease, _ = self.completed_run(handle, "sealed-run")
        plan = empty_plan(included=("sealed-run",))
        formal_namespace.seal_generation_index(handle, plan)

        writers = (
            lambda: formal_namespace.publish_suite_manifest(
                handle,
                self.manifest,
            ),
            lambda: formal_namespace.reserve_run(
                handle,
                GENERATION,
                "later-run",
                reservation(),
            ),
            lambda: formal_namespace.publish_run_artifact(
                handle,
                lease,
                "late-artifact",
                "run_artifact",
                {"value": 1},
            ),
            lambda: formal_namespace.seal_run(
                handle,
                lease,
                validity(),
                "completed",
            ),
            lambda: formal_namespace.seal_generation_index(handle, plan),
        )
        for writer in writers:
            with self.subTest(writer=writer):
                self.assert_error_code({"generation_sealed"}, writer)


if __name__ == "__main__":
    unittest.main()
