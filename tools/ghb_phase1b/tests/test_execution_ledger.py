from __future__ import annotations

import importlib
import tempfile
import unittest
from pathlib import Path


E4 = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
DIGEST = "sha256:" + "a" * 64
OTHER_DIGEST = "sha256:" + "b" * 64


class ExecutionLedgerTests(unittest.TestCase):
    def _module(self):
        try:
            return importlib.import_module("tools.ghb_phase1b.execution_ledger")
        except ModuleNotFoundError:
            self.fail("execution ledger module is missing")

    def _create(self, raw: str, *, slots: tuple[str, ...] = ("slot-001", "slot-002")):
        ledger = self._module()
        root = Path(raw) / "ledger"
        root.mkdir(mode=0o700)
        snapshot = ledger.create_execution_ledger(
            root=root,
            experiment_generation=E4,
            authorization_phase="screen",
            schedule_slots=slots,
            schedule_digest=DIGEST,
            permit_digest=OTHER_DIGEST,
            generation_call_count_before_phase=1,
        )
        ledger.open_execution_phase(root=root, experiment_generation=E4, authorization_phase="screen")
        return ledger, root, snapshot

    def test_attempt_records_and_conservative_calls_are_distinct_and_persistent(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            first = ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            self.assertEqual(first["attempt_ordinal"], 1)
            state = ledger.load_execution_ledger(root=root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["attempt_record_count"], 1)
            self.assertEqual(state["conservative_model_call_count"], 0)
            self.assertEqual(state["generation_conservative_model_call_count"], 1)

            ledger.commit_attempt(
                root=root,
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
            state = ledger.load_execution_ledger(root=root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["attempt_record_count"], 1)
            self.assertEqual(state["conservative_model_call_count"], 0)
            self.assertEqual(state["attempts"][0]["outcome"], "infrastructure_failure")

    def test_phase_identity_fixes_the_generation_count_before_phase(self) -> None:
        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            root.mkdir(mode=0o700)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.create_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    schedule_slots=("slot-001",),
                    schedule_digest=DIGEST,
                    permit_digest=OTHER_DIGEST,
                    generation_call_count_before_phase=0,
                )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            root.mkdir(mode=0o700)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.create_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="canary",
                    schedule_slots=("canary-001",),
                    schedule_digest=DIGEST,
                    permit_digest=OTHER_DIGEST,
                    generation_call_count_before_phase=1,
                )

    def test_reserved_orphan_is_conservatively_counted_and_closed_after_restart(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )

            recovered = ledger.recover_orphan_attempts(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(recovered, (1,))
            state = ledger.load_execution_ledger(root=root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["conservative_model_call_count"], 1)
            self.assertEqual(state["generation_conservative_model_call_count"], 2)
            self.assertTrue(state["attempts"][0]["invocation_started"])
            self.assertEqual(state["attempts"][0]["state"], "committed")
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "2" * 64,
                    replacement_of=1,
                )

    def test_only_proven_pre_popen_failure_gets_one_replacement_and_never_a_third_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=("slot-001",))
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            ledger.commit_attempt(
                root=root,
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
            replacement = ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "4" * 64,
                replacement_of=1,
            )
            self.assertEqual(replacement["attempt_ordinal"], 2)
            self.assertEqual(replacement["replacement_of"], 1)
            ledger.commit_attempt(
                root=root,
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
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "7" * 64,
                    replacement_of=1,
                )

    def test_canary_ledger_never_allows_a_replacement(self) -> None:
        ledger = self._module()
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "ledger"
            root.mkdir(mode=0o700)
            ledger.create_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
                schedule_slots=("canary-001",),
                schedule_digest=DIGEST,
                permit_digest=OTHER_DIGEST,
                generation_call_count_before_phase=0,
            )
            ledger.open_execution_phase(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
            )
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
                slot_id="canary-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            ledger.commit_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="canary",
                attempt_ordinal=1,
                outcome="infrastructure_failure",
                invocation_started=False,
                popen_attempted=False,
                failure_stage="pre-popen",
                proof_digest="sha256:" + "2" * 64,
                receipt_digest=None,
                diagnostic_digest="sha256:" + "3" * 64,
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="canary",
                    slot_id="canary-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "4" * 64,
                    replacement_of=1,
                )

    def test_validation_failure_is_retained_but_never_replacement_eligible(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=("slot-001",))
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            ledger.commit_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=1,
                outcome="validation_failure",
                invocation_started=False,
                popen_attempted=False,
                failure_stage="pre-popen",
                proof_digest="sha256:" + "2" * 64,
                receipt_digest=None,
                diagnostic_digest="sha256:" + "3" * 64,
            )
            state = ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(state["attempts"][0]["outcome"], "validation_failure")
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-001",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "4" * 64,
                    replacement_of=1,
                )

    def test_started_failure_outcome_must_be_from_closed_taxonomy(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=("slot-001",))
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            ledger.mark_invocation_started(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                attempt_ordinal=1,
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.commit_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=1,
                    outcome="invented_failure",
                    invocation_started=True,
                    popen_attempted=True,
                    failure_stage="provider",
                    proof_digest=None,
                    receipt_digest=None,
                    diagnostic_digest="sha256:" + "3" * 64,
                )

    def test_screen_40_and_generation_41_caps_reject_the_next_counted_call(self) -> None:
        slots = tuple(f"slot-{index:03d}" for index in range(1, 42))
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=slots)
            for index in range(1, 41):
                record = ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id=f"slot-{index:03d}",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + f"{index:064x}",
                )
                ledger.mark_invocation_started(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=record["attempt_ordinal"],
                )
                ledger.commit_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    attempt_ordinal=record["attempt_ordinal"],
                    outcome="success",
                    invocation_started=True,
                    popen_attempted=True,
                    failure_stage=None,
                    proof_digest=None,
                    receipt_digest="sha256:" + "c" * 64,
                    diagnostic_digest="sha256:" + "d" * 64,
                )
            state = ledger.load_execution_ledger(root=root, experiment_generation=E4, authorization_phase="screen")
            self.assertEqual(state["attempt_record_count"], 40)
            self.assertEqual(state["conservative_model_call_count"], 40)
            self.assertEqual(state["generation_conservative_model_call_count"], 41)
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-041",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "e" * 64,
                )

    def test_outstanding_reservations_cannot_overbook_crash_recovery_capacity(self) -> None:
        slots = tuple(f"slot-{index:03d}" for index in range(1, 42))
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw, slots=slots)
            for index in range(1, 41):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id=f"slot-{index:03d}",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + f"{index:064x}",
                )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-041",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "e" * 64,
                )
            recovered = ledger.recover_orphan_attempts(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(len(recovered), 40)
            state = ledger.load_execution_ledger(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            self.assertEqual(state["conservative_model_call_count"], 40)
            self.assertEqual(state["generation_conservative_model_call_count"], 41)

    def test_cross_permit_duplicate_root_and_closed_reopen_fail_across_reload(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger, root, _snapshot = self._create(raw)
            ledger.reserve_attempt(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
                slot_id="slot-001",
                permit_digest=OTHER_DIGEST,
                evidence_root_digest="sha256:" + "1" * 64,
            )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-002",
                    permit_digest=DIGEST,
                    evidence_root_digest="sha256:" + "2" * 64,
                )
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.reserve_attempt(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    slot_id="slot-002",
                    permit_digest=OTHER_DIGEST,
                    evidence_root_digest="sha256:" + "1" * 64,
                )
            ledger.recover_orphan_attempts(
                root=root,
                experiment_generation=E4,
                authorization_phase="screen",
            )
            ledger.close_execution_phase(root=root, experiment_generation=E4, authorization_phase="screen")
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.open_execution_phase(root=root, experiment_generation=E4, authorization_phase="screen")
            with self.assertRaises(ledger.ExecutionLedgerError):
                ledger.create_execution_ledger(
                    root=root,
                    experiment_generation=E4,
                    authorization_phase="screen",
                    schedule_slots=("slot-001",),
                    schedule_digest=DIGEST,
                    permit_digest=OTHER_DIGEST,
                    generation_call_count_before_phase=1,
                )


if __name__ == "__main__":
    unittest.main()
