from __future__ import annotations

import hashlib
import json
import multiprocessing
import os
import queue
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from typing import Callable
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration import formal_namespace  # noqa: E402
from calibration.generation import (  # noqa: E402
    FormalGenerationError,
    SuiteManifest,
)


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
GENERATION = "ghb-calibration-v2"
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


def suite_manifest() -> SuiteManifest:
    authorities = {
        field: digest(field)
        for field in AUTHORITY_FIELDS
    }
    return SuiteManifest.from_json(
        {
            "manifest_version": 2,
            "generation": GENERATION,
            "authority_tree_digest": canonical_digest(authorities),
            "authority_digests": authorities,
            "runtime_closure_digest": digest("runtime-closure"),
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

    def assert_error_code(
        self,
        expected: set[str],
        operation: Callable[[], object],
    ) -> FormalGenerationError:
        with self.assertRaises(FormalGenerationError) as caught:
            operation()
        self.assertIn(caught.exception.code, expected)
        return caught.exception

    def test_formal_kernel_never_creates_generation_or_run_directories(self) -> None:
        handle = self.provision("no-dynamic-directories")

        with patch.object(
            formal_namespace.os,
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
            formal_namespace.os,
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
            formal_namespace.os,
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
        with patch.object(formal_namespace.os, "fpathconf", return_value=149):
            with self.assertRaises(FormalGenerationError):
                formal_namespace.provision_formal_root(
                    self.campaign_path("name-max")
                )
        with patch.object(
            formal_namespace.os,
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
        before = formal_namespace._root_usage(handle)
        lock_path = handle.report_path / "formal-root.lock"
        lock_path.write_bytes(b"L" * 8192)
        external_report = handle.report_path.with_suffix(".report.json")
        external_report.write_bytes(b"R" * 16384)
        after_external = formal_namespace._root_usage(handle)
        self.assertEqual(after_external.business_bytes, before.business_bytes)

        partial_name = artifact_name("poisoned", "partial")
        create_sparse_entry(handle.report_path, partial_name, 257)
        after_business = formal_namespace._root_usage(handle)
        self.assertEqual(
            after_business.business_bytes,
            before.business_bytes + 257,
        )
        generation_entry = formal_namespace.seal_generation_index(
            handle,
            empty_plan(),
        )
        sealed_usage = formal_namespace._root_usage(handle)
        self.assertEqual(
            sealed_usage.business_bytes,
            before.business_bytes + 257 + generation_entry.size,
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
                formal_namespace._validate_business_size(
                    role,
                    MAX_SINGLE_BYTES,
                )
            with self.subTest(role=role, boundary="rejected"):
                with self.assertRaises(FormalGenerationError) as caught:
                    formal_namespace._validate_business_size(
                        role,
                        MAX_SINGLE_BYTES + 1,
                    )
                self.assertEqual(
                    caught.exception.code,
                    "single_file_limit_exceeded",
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
