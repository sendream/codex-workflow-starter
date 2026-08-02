from __future__ import annotations

import importlib
import json
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path


sys.dont_write_bytecode = True
SOURCE_ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = SOURCE_ROOT / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from calibration.claims import verify_attestation  # noqa: E402
from calibration.contract_io import (  # noqa: E402
    digest_file,
    digest_value,
    load_object,
)
from calibration.deterministic import run_episode  # noqa: E402
from calibration.revocation import GenerationRevoked  # noqa: E402


G6_DESIGN_COMMIT = "20e5ce4bc9f05e1286305a15733031d90bfede80"
G7_DESIGN_COMMIT = "87054aecfe41b5ae3d52572fcd88bc9d231bf333"
G8_DESIGN_COMMIT = "1f21df827b8c979ee27a032fd0650f093235f31f"
G9_DESIGN_COMMIT = "0e66452921fd9f77611e8f1a6f9f089756414dea"
G10_DESIGN_COMMIT = "6eb4e3288fbccc37ca48773a63b82a032734beda"


REVOCATION_REGISTRY = {
    "records": [
        {
            "evidence_commit": "f0934225dedd4c81fc31d838187a02e26861f4ab",
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "hidden_oracle_not_os_isolated",
                "attestation_self_proof",
                "fixture_oracle_common_authority",
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2",
            "revoked_generation": "ghb-calibration-v1",
            "status": "revoked",
        },
        {
            "evidence_commit": "57fc6ab70b9e6ef702d7e049e87cead164c1cfaa",
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "suite_source_binding_drift_and_oracle_construct_failure"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g2",
            "revoked_generation": "ghb-calibration-v2",
            "status": "stale",
        },
        {
            "evidence_commit": "635814124e41236e84a26b937cd99c61c3e620eb",
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "host_fact_and_verifier_binding_remediation"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g3",
            "revoked_generation": "ghb-calibration-v2-g2",
            "status": "stale",
        },
        {
            "evidence_commit": "ea0fe5e3ef28406c62c72fe13c5d09cfe4a03876",
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "verifier_b_host_event_order_replay"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g4",
            "revoked_generation": "ghb-calibration-v2-g3",
            "status": "stale",
        },
        {
            "evidence_commit": "1c738baf2daec3ebf4a5a60a8b9b389f079519b6",
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "independent_i2_construct_and_replay_failure"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g5",
            "revoked_generation": "ghb-calibration-v2-g4",
            "status": "stale",
        },
        {
            "evidence_commit": G6_DESIGN_COMMIT,
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "i2_measurement_language_and_runtime_binding_failure"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g6",
            "revoked_generation": "ghb-calibration-v2-g5",
            "status": "stale",
        },
        {
            "evidence_commit": G7_DESIGN_COMMIT,
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "i2_raw_evidence_closure_failed"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g7",
            "revoked_generation": "ghb-calibration-v2-g6",
            "status": "stale",
        },
        {
            "evidence_commit": G8_DESIGN_COMMIT,
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "i2_exact_contract_closure_failed"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g8",
            "revoked_generation": "ghb-calibration-v2-g7",
            "status": "stale",
        },
        {
            "evidence_commit": G9_DESIGN_COMMIT,
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "i2_runtime_provenance_and_evidence_io_failed"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g9",
            "revoked_generation": "ghb-calibration-v2-g8",
            "status": "stale",
        },
        {
            "evidence_commit": G10_DESIGN_COMMIT,
            "issuer_identity": "codex-workflow-local-governance",
            "reason_codes": [
                "global_m0_contract_and_independent_review_gate"
            ],
            "record_type": "calibration_generation_revocation",
            "replacement_generation": "ghb-calibration-v2-g10",
            "revoked_generation": "ghb-calibration-v2-g9",
            "status": "stale",
        },
    ],
    "registry_version": 1,
}


def run_cli(command: str, source_root: Path, state_root: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [
            sys.executable,
            str(SOURCE_ROOT / "runner" / "calibration" / "cli.py"),
            command,
            "--source-root",
            str(source_root),
            "--state-root",
            str(state_root),
        ],
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )


def write_registry(source_root: Path, payload: object) -> None:
    path = (
        source_root
        / "calibration"
        / "governance"
        / "generation-revocations.json"
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n",
        encoding="utf-8",
    )


class RevocationV2Tests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.source_root = SOURCE_ROOT
        self.state_root = self.root / "state"

    def test_tracked_registry_loads_a_canonical_local_revocation(self) -> None:
        revocation = importlib.import_module("calibration.revocation")

        records = revocation.load_revocations(self.source_root)

        self.assertEqual(
            set(records),
            {
                "ghb-calibration-v1",
                "ghb-calibration-v2",
                "ghb-calibration-v2-g2",
                "ghb-calibration-v2-g3",
                "ghb-calibration-v2-g4",
                "ghb-calibration-v2-g5",
                "ghb-calibration-v2-g6",
                "ghb-calibration-v2-g7",
                "ghb-calibration-v2-g8",
                "ghb-calibration-v2-g9",
            },
        )
        record = records["ghb-calibration-v1"]
        self.assertEqual(record.revoked_generation, "ghb-calibration-v1")
        self.assertEqual(record.replacement_generation, "ghb-calibration-v2")
        self.assertEqual(
            record.reason_codes,
            (
                "hidden_oracle_not_os_isolated",
                "attestation_self_proof",
                "fixture_oracle_common_authority",
            ),
        )
        self.assertEqual(
            record.evidence_commit,
            "f0934225dedd4c81fc31d838187a02e26861f4ab",
        )
        self.assertEqual(
            record.record_digest,
            "sha256:127f3e0f02090f52cacd5aa7fa670724b89e250e209a75c36652fdefd1194548",
        )
        stale = records["ghb-calibration-v2"]
        self.assertEqual(stale.status, "stale")
        self.assertEqual(
            stale.replacement_generation,
            "ghb-calibration-v2-g2",
        )
        self.assertEqual(
            stale.reason_codes,
            ("suite_source_binding_drift_and_oracle_construct_failure",),
        )
        successor_stale = records["ghb-calibration-v2-g2"]
        self.assertEqual(successor_stale.status, "stale")
        self.assertEqual(
            successor_stale.replacement_generation,
            "ghb-calibration-v2-g3",
        )
        self.assertEqual(
            successor_stale.reason_codes,
            ("host_fact_and_verifier_binding_remediation",),
        )
        verifier_stale = records["ghb-calibration-v2-g3"]
        self.assertEqual(verifier_stale.status, "stale")
        self.assertEqual(
            verifier_stale.replacement_generation,
            "ghb-calibration-v2-g4",
        )
        self.assertEqual(
            verifier_stale.reason_codes,
            ("verifier_b_host_event_order_replay",),
        )
        rejected = records["ghb-calibration-v2-g4"]
        self.assertEqual(rejected.status, "stale")
        self.assertEqual(
            rejected.replacement_generation,
            "ghb-calibration-v2-g5",
        )
        self.assertEqual(
            rejected.reason_codes,
            ("independent_i2_construct_and_replay_failure",),
        )
        g5 = records["ghb-calibration-v2-g5"]
        self.assertEqual(g5.status, "stale")
        self.assertEqual(
            g5.replacement_generation,
            "ghb-calibration-v2-g6",
        )
        self.assertEqual(g5.evidence_commit, G6_DESIGN_COMMIT)
        self.assertEqual(
            g5.issuer_identity,
            "codex-workflow-local-governance",
        )

    def test_g5_is_stale_and_replaced_by_g6(self) -> None:
        revocation = importlib.import_module("calibration.revocation")

        records = revocation.load_revocations(self.source_root)
        verified = revocation.verify_registry_evidence(
            self.source_root,
            repo_root=SOURCE_ROOT.parents[1],
            implementation_commit=subprocess.run(
                [
                    "git",
                    "-C",
                    str(SOURCE_ROOT.parents[1]),
                    "rev-parse",
                    "HEAD",
                ],
                check=True,
                text=True,
                stdout=subprocess.PIPE,
            ).stdout.strip(),
        )

        self.assertEqual(
            records["ghb-calibration-v2-g5"].replacement_generation,
            "ghb-calibration-v2-g6",
        )
        self.assertEqual(len(verified), len(records))
        with self.assertRaises(revocation.GenerationRevoked):
            revocation.require_generation_active(
                "ghb-calibration-v2-g5",
                purpose="phase1a-v2-hardening",
                source_root=self.source_root,
            )

    def test_g6_is_stale_and_replaced_by_g7(self) -> None:
        revocation = importlib.import_module("calibration.revocation")

        records = revocation.load_revocations(self.source_root)
        self.assertEqual(
            records["ghb-calibration-v2-g6"].replacement_generation,
            "ghb-calibration-v2-g7",
        )
        self.assertEqual(
            records["ghb-calibration-v2-g6"].reason_codes,
            ("i2_raw_evidence_closure_failed",),
        )
        self.assertEqual(
            records["ghb-calibration-v2-g6"].evidence_commit,
            G7_DESIGN_COMMIT,
        )
        with self.assertRaises(revocation.GenerationRevoked):
            revocation.require_generation_active(
                "ghb-calibration-v2-g6",
                purpose="phase1a-v2-hardening",
                source_root=self.source_root,
            )
        with self.assertRaises(revocation.GenerationRevoked):
            revocation.require_generation_active(
                "ghb-calibration-v2-g7",
                purpose="phase1a-v2-hardening",
                source_root=self.source_root,
            )

    def test_g7_is_stale_and_replaced_by_g8(self) -> None:
        revocation = importlib.import_module("calibration.revocation")

        records = revocation.load_revocations(self.source_root)
        record = records["ghb-calibration-v2-g7"]
        self.assertEqual(
            record.replacement_generation,
            "ghb-calibration-v2-g8",
        )
        self.assertEqual(
            record.reason_codes,
            ("i2_exact_contract_closure_failed",),
        )
        self.assertEqual(record.evidence_commit, G8_DESIGN_COMMIT)
        with self.assertRaises(revocation.GenerationRevoked):
            revocation.require_generation_active(
                "ghb-calibration-v2-g7",
                purpose="phase1a-v2-hardening",
                source_root=self.source_root,
            )

    def test_g9_is_stale_and_replaced_by_g10(self) -> None:
        revocation = importlib.import_module("calibration.revocation")

        records = revocation.load_revocations(self.source_root)
        record = records["ghb-calibration-v2-g9"]
        self.assertEqual(record.replacement_generation, "ghb-calibration-v2-g10")
        self.assertEqual(
            record.reason_codes,
            ("global_m0_contract_and_independent_review_gate",),
        )
        self.assertEqual(record.evidence_commit, G10_DESIGN_COMMIT)
        revocation.require_generation_active(
            "ghb-calibration-v2-g10",
            purpose="phase1a-v2-hardening",
            source_root=self.source_root,
        )
        with self.assertRaises(revocation.GenerationRevoked):
            revocation.require_generation_active(
                "ghb-calibration-v2-g9",
                purpose="phase1a-v2-hardening",
                source_root=self.source_root,
            )

    def test_unresolvable_evidence_commit_is_rejected(self) -> None:
        revocation = importlib.import_module("calibration.revocation")

        with self.assertRaises(revocation.RevocationContractError):
            revocation.verify_evidence_commit(
                SOURCE_ROOT.parents[1],
                "0" * 40,
                G6_DESIGN_COMMIT,
            )

    def test_non_commit_evidence_object_is_rejected(self) -> None:
        revocation = importlib.import_module("calibration.revocation")
        blob = subprocess.run(
            [
                "git",
                "-C",
                str(SOURCE_ROOT.parents[1]),
                "rev-parse",
                "HEAD:task_plan.md",
            ],
            check=True,
            text=True,
            stdout=subprocess.PIPE,
        ).stdout.strip()

        with self.assertRaises(revocation.RevocationContractError):
            revocation.verify_evidence_commit(
                SOURCE_ROOT.parents[1],
                blob,
                G6_DESIGN_COMMIT,
            )

    def test_evidence_commit_must_be_ancestor_or_explicitly_related(self) -> None:
        revocation = importlib.import_module("calibration.revocation")
        head = subprocess.run(
            ["git", "-C", str(SOURCE_ROOT.parents[1]), "rev-parse", "HEAD"],
            check=True,
            text=True,
            stdout=subprocess.PIPE,
        ).stdout.strip()

        with self.assertRaises(revocation.RevocationContractError):
            revocation.verify_evidence_commit(
                SOURCE_ROOT.parents[1],
                head,
                G6_DESIGN_COMMIT,
            )

    def test_formal_revocation_authority_retains_complete_record(self) -> None:
        revocation = importlib.import_module("calibration.revocation")

        authority = revocation.project_revocation_authority(
            self.source_root,
            active_generation="ghb-calibration-v2-g10",
        )

        self.assertEqual(
            set(authority),
            {
                "active_generation",
                "records",
                "registry_digest",
                "registry_version",
            },
        )
        self.assertEqual(
            authority["registry_digest"],
            digest_value(REVOCATION_REGISTRY),
        )
        g9 = next(
            row
            for row in authority["records"]
            if row["revoked_generation"] == "ghb-calibration-v2-g9"
        )
        self.assertEqual(g9, REVOCATION_REGISTRY["records"][-1])

    def test_parser_rejects_unknown_keys_and_producer_digests(self) -> None:
        revocation = importlib.import_module("calibration.revocation")
        for location, field in (
            ("registry", "unexpected"),
            ("record", "record_digest"),
        ):
            with self.subTest(location=location):
                payload = deepcopy(REVOCATION_REGISTRY)
                if location == "registry":
                    payload[field] = True
                else:
                    payload["records"][0][field] = "sha256:" + ("0" * 64)
                source_root = self.root / location
                write_registry(source_root, payload)
                with self.assertRaises(revocation.RevocationContractError):
                    revocation.load_revocations(source_root)

    def test_parser_rejects_duplicate_generations_and_invalid_reason_codes(self) -> None:
        revocation = importlib.import_module("calibration.revocation")
        for case in ("duplicate", "invalid-reason"):
            with self.subTest(case=case):
                payload = deepcopy(REVOCATION_REGISTRY)
                if case == "duplicate":
                    payload["records"].append(deepcopy(payload["records"][0]))
                else:
                    payload["records"][0]["reason_codes"] = ["not valid"]
                source_root = self.root / case
                write_registry(source_root, payload)
                with self.assertRaises(revocation.RevocationContractError):
                    revocation.load_revocations(source_root)

    def test_active_generation_is_allowed_and_revoked_generation_has_a_stable_report(self) -> None:
        revocation = importlib.import_module("calibration.revocation")
        revocation.require_generation_active(
            "ghb-calibration-v2-g10",
            purpose="phase1a",
            source_root=self.source_root,
        )

        for inactive_generation in (
            "ghb-calibration-v1",
            "ghb-calibration-v2",
            "ghb-calibration-v2-g2",
            "ghb-calibration-v2-g3",
            "ghb-calibration-v2-g4",
            "ghb-calibration-v2-g5",
            "ghb-calibration-v2-g6",
            "ghb-calibration-v2-g7",
            "ghb-calibration-v2-g8",
            "ghb-calibration-v2-g9",
        ):
            with self.subTest(generation=inactive_generation):
                with self.assertRaises(revocation.GenerationRevoked):
                    revocation.require_generation_active(
                        inactive_generation,
                        purpose="phase1a",
                        source_root=self.source_root,
                    )

        with self.assertRaises(revocation.GenerationRevoked) as raised:
            revocation.require_generation_active(
                "ghb-calibration-v1",
                purpose="phase1a",
                source_root=self.source_root,
            )

        self.assertEqual(
            raised.exception.as_report(),
            {
                "evidence_commit": "f0934225dedd4c81fc31d838187a02e26861f4ab",
                "generation": "ghb-calibration-v1",
                "purpose": "phase1a",
                "reason_code": "generation_revoked",
                "reason_codes": [
                    "hidden_oracle_not_os_isolated",
                    "attestation_self_proof",
                    "fixture_oracle_common_authority",
                ],
                "record_digest": (
                    "sha256:"
                    "127f3e0f02090f52cacd5aa7fa670724b89e250e209a75c36652fdefd1194548"
                ),
                "replacement_generation": "ghb-calibration-v2",
            },
        )

    def test_v1_phase1a_and_attestation_are_rejected_by_current_entrypoints(self) -> None:
        for command in ("phase1a", "verify-attestation"):
            with self.subTest(command=command):
                completed = run_cli(
                    command,
                    self.source_root,
                    self.state_root / command,
                )
                self.assertEqual(completed.returncode, 1, completed.stderr)
                payload = json.loads(completed.stdout)
                self.assertEqual(payload["reason_code"], "generation_revoked")
                self.assertEqual(payload["purpose"], command)

    def test_ambiguous_preflight_is_rejected_before_state_is_read(self) -> None:
        state_root = self.state_root / "preflight"
        completed = run_cli("preflight", self.source_root, state_root)

        self.assertEqual(completed.returncode, 1, completed.stderr)
        self.assertEqual(
            json.loads(completed.stdout)["reason_code"],
            "generation_revoked",
        )
        self.assertFalse(state_root.exists())

    def test_copied_v1_attestation_in_v2_directory_remains_revoked(self) -> None:
        legacy_state = self.root / "legacy-v1"
        replay = run_cli("historical-replay", self.source_root, legacy_state)
        self.assertEqual(replay.returncode, 0, replay.stderr)

        attestation_paths = list(
            legacy_state.rglob("instrument-calibration-attestation.json")
        )
        self.assertEqual(len(attestation_paths), 1)
        attestation_root = attestation_paths[0].parent
        with self.subTest(boundary="historical-path"):
            self.assertEqual(
                attestation_root.relative_to(legacy_state).parts[:2],
                ("historical-evidence", "ghb-calibration-v1"),
            )

        copied_state = self.root / "ghb-calibration-v2"
        shutil.copytree(
            attestation_root,
            copied_state / "phase1a" / "attestation",
        )
        copied_root = copied_state / "phase1a" / "attestation"
        attestation = load_object(
            copied_root / "instrument-calibration-attestation.json",
            label="copied historical attestation",
        )
        with self.subTest(boundary="public-verifier"):
            with self.assertRaises(GenerationRevoked):
                verify_attestation(attestation, copied_root)

        completed = run_cli(
            "verify-attestation",
            self.source_root,
            copied_state,
        )

        self.assertEqual(completed.returncode, 1, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["reason_code"], "generation_revoked")
        self.assertEqual(payload["generation"], "ghb-calibration-v1")

    def test_public_episode_api_is_revoked_before_creating_state(self) -> None:
        state_root = self.root / "public-episode"
        with self.assertRaises(GenerationRevoked):
            run_episode(
                "K-C02",
                "known_good",
                source_root=self.source_root,
                state_root=state_root,
            )
        self.assertFalse(state_root.exists())

    def test_historical_replay_cannot_recover_qualification_semantics(self) -> None:
        revocation = importlib.import_module("calibration.revocation")
        report = {
            "phase1b_eligible": True,
            "claim_level": "M0",
            "m0_attestation_rebuild": {
                "valid": True,
                "bundle_validity": "valid",
            },
            "scope_statement": "This report supports local M0 integrity.",
        }

        result = revocation.historical_replay_report(report)

        self.assertEqual(result["generation_status"], "revoked")
        self.assertFalse(result["attestation_allowed"])
        self.assertEqual(result["phase1b_readiness"], "blocked")
        self.assertFalse(result["m0_independent_established"])
        for field in (
            "phase1b_eligible",
            "claim_level",
            "m0_attestation_rebuild",
            "scope_statement",
            "bundle_validity",
        ):
            with self.subTest(field=field):
                self.assertNotIn(field, result)
        self.assertTrue(report["phase1b_eligible"])

    def test_historical_measurements_cannot_smuggle_claim_semantics(self) -> None:
        revocation = importlib.import_module("calibration.revocation")
        with self.assertRaises(revocation.RevocationContractError):
            revocation.historical_replay_report(
                {
                    "primary_episode_count": {
                        "claim_level": "M0",
                        "bundle_validity": "valid",
                    }
                }
            )

    def test_historical_replay_publishes_only_a_revocation_bound_envelope(self) -> None:
        state_root = self.root / "historical-envelope"
        replay = run_cli("historical-replay", self.source_root, state_root)
        self.assertEqual(replay.returncode, 0, replay.stderr)
        report = json.loads(replay.stdout)

        for field in (
            "suite_generation",
            "claim_level",
            "m0_attestation_rebuild",
            "scope_statement",
            "phase1b_eligible",
            "bundle_validity",
        ):
            with self.subTest(surface="stdout", field=field):
                self.assertNotIn(field, report)
        self.assertEqual(
            report.get("artifact_type"),
            "revoked_generation_historical_replay",
        )
        self.assertEqual(report.get("revoked_generation"), "ghb-calibration-v1")

        envelope_path = state_root / "historical-replay" / "report.json"
        with self.subTest(surface="persisted-envelope"):
            self.assertTrue(envelope_path.is_file())
        with self.subTest(surface="current-attestation-path"):
            self.assertFalse((state_root / "phase1a" / "attestation").exists())
        if not envelope_path.is_file():
            return

        persisted = load_object(
            envelope_path,
            label="historical replay envelope",
        )
        self.assertEqual(persisted, report)
        binding = persisted["revocation"]
        self.assertEqual(
            binding,
            {
                "evidence_commit": "f0934225dedd4c81fc31d838187a02e26861f4ab",
                "reason_codes": [
                    "hidden_oracle_not_os_isolated",
                    "attestation_self_proof",
                    "fixture_oracle_common_authority",
                ],
                "record_digest": (
                    "sha256:"
                    "127f3e0f02090f52cacd5aa7fa670724b89e250e209a75c36652fdefd1194548"
                ),
                "replacement_generation": "ghb-calibration-v2",
                "revoked_generation": "ghb-calibration-v1",
            },
        )

        historical = persisted["historical_evidence"]
        self.assertEqual(
            historical["path"],
            "historical-evidence/ghb-calibration-v1",
        )
        historical_root = state_root / historical["path"]
        entries = [
            {
                "path": path.relative_to(historical_root).as_posix(),
                "digest": digest_file(path),
                "mode": stat.S_IMODE(path.lstat().st_mode),
            }
            for path in sorted(historical_root.rglob("*"))
            if path.is_file()
        ]
        self.assertEqual(historical["tree_digest"], digest_value(entries))


if __name__ == "__main__":
    unittest.main()
