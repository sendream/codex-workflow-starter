from __future__ import annotations

import importlib
import json
import tempfile
import unittest
import os
import stat
from pathlib import Path
from unittest import mock


E4 = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
DIGEST = "sha256:" + "a" * 64


def _limits() -> dict[str, int]:
    return {
        "max_connections": 1,
        "max_concurrent_connections": 1,
        "max_bytes_per_connection": 1024,
        "max_total_bytes": 1024,
        "max_connection_seconds": 60,
        "shutdown_grace_seconds": 5,
    }


def _counters() -> dict[str, int]:
    return {
        "connections_admitted": 0,
        "connections_completed": 0,
        "active_connections": 0,
        "peak_active_connections": 0,
        "connections_rejected": 0,
        "total_connection_rejections": 0,
        "concurrency_rejections": 0,
        "total_byte_rejections": 0,
        "shutdown_rejections": 0,
        "requests_denied": 0,
        "tunnels_established": 0,
        "upstream_failures": 0,
        "bytes_client_to_upstream": 0,
        "bytes_upstream_to_client": 0,
        "bytes_total": 0,
        "max_connection_bytes": 0,
        "per_connection_byte_terminations": 0,
        "total_byte_terminations": 0,
        "connection_duration_terminations": 0,
        "shutdown_terminations": 0,
        "workers_alive": 0,
    }


class EgressReceiptV3Tests(unittest.TestCase):
    def _symbols(self):
        module = importlib.import_module("tools.ghb_phase1b.egress_receipt")
        required = (
            "EGRESS_RECEIPT_V3_RECORD_TYPE",
            "EgressAttemptBindingV3",
            "persist_egress_receipt_v3",
            "validate_egress_receipt_v3",
            "validate_e4_egress_receipt_v3",
        )
        for name in required:
            self.assertTrue(hasattr(module, name), f"{name} is missing")
        return module

    def _binding(self, module):
        return module.EgressAttemptBindingV3(
            experiment_generation=E4,
            authorization_id="screen-authorization",
            authorization_scope_digest=DIGEST,
            single_use_nonce_digest="sha256:" + "b" * 64,
            boundary_digest="sha256:" + "c" * 64,
            auth_route_contract_digest="sha256:" + "d" * 64,
            authorization_phase="screen",
            trial_id_digest="sha256:" + "e" * 64,
            call_index=1,
            schedule_digest="sha256:" + "f" * 64,
            ledger_attempt_ordinal=7,
            evidence_root_digest="sha256:" + "1" * 64,
            reserved_generation_phase_ledger_digest="sha256:" + "7" * 64,
        )

    def _receipt(self, module, binding) -> dict[str, object]:
        value = {
            "record_type": module.EGRESS_RECEIPT_V3_RECORD_TYPE,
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
            "reserved_generation_phase_ledger_digest": (
                binding.reserved_generation_phase_ledger_digest
            ),
            "policy_digest": "sha256:" + "3" * 64,
            "state": "closed",
            "limits": _limits(),
            "counters": _counters(),
            "self_digest": "",
        }
        value["self_digest"] = module.egress_receipt_self_digest(value)
        return value

    def test_v3_parser_binds_phase_trial_index_schedule_attempt_and_root(self) -> None:
        module = self._symbols()
        binding = self._binding(module)
        receipt = self._receipt(module, binding)
        validation = module.validate_egress_receipt_v3(
            receipt,
            expected_binding=binding,
            expected_policy_digest="sha256:" + "3" * 64,
            expected_limits=_limits(),
        )
        self.assertEqual(validation.status, "no_connection")
        for field, replacement in (
            ("authorization_phase", "canary"),
            ("trial_id_digest", "sha256:" + "4" * 64),
            ("call_index", 2),
            ("schedule_digest", "sha256:" + "5" * 64),
            ("ledger_attempt_ordinal", 8),
            ("evidence_root_digest", "sha256:" + "6" * 64),
            (
                "reserved_generation_phase_ledger_digest",
                "sha256:" + "8" * 64,
            ),
        ):
            mutated = json.loads(json.dumps(receipt))
            mutated[field] = replacement
            mutated["self_digest"] = module.egress_receipt_self_digest(mutated)
            with self.subTest(field=field), self.assertRaises(module.EgressReceiptError):
                module.validate_egress_receipt_v3(
                    mutated,
                    expected_binding=binding,
                    expected_policy_digest="sha256:" + "3" * 64,
                    expected_limits=_limits(),
                )

    def test_v3_persistence_is_canonical_no_clobber_and_does_not_change_v2(self) -> None:
        module = self._symbols()
        binding = self._binding(module)
        receipt = self._receipt(module, binding)
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            path, digest = module.persist_egress_receipt_v3(root, receipt)
            self.assertEqual(path.name, "guard-receipt-v3.json")
            self.assertEqual(path.read_bytes(), json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode())
            self.assertRegex(digest, r"^sha256:[0-9a-f]{64}$")
            with self.assertRaises(module.EgressReceiptError):
                module.persist_egress_receipt_v3(root, receipt)
        self.assertEqual(module.EGRESS_RECEIPT_RECORD_TYPE, "stage_d_egress_guard_receipt_v2")

    def test_v3_first_egress_directory_creation_syncs_trial_root_first(self) -> None:
        module = self._symbols()
        binding = self._binding(module)
        receipt = self._receipt(module, binding)
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            root_identity = (root.stat().st_dev, root.stat().st_ino)
            syncs: list[tuple[int, int, int]] = []
            real_fsync = os.fsync

            def record_sync(fd: int) -> None:
                info = os.fstat(fd)
                syncs.append((info.st_dev, info.st_ino, stat.S_IFMT(info.st_mode)))
                real_fsync(fd)

            with mock.patch.object(module.os, "fsync", side_effect=record_sync):
                module.persist_egress_receipt_v3(root, receipt)
            self.assertGreaterEqual(len(syncs), 3)
            self.assertEqual(syncs[0][:2], root_identity)
            self.assertEqual(syncs[0][2], stat.S_IFDIR)


if __name__ == "__main__":
    unittest.main()
