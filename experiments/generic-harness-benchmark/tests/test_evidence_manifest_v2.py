from __future__ import annotations

import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest import mock

from calibration import evidence_manifest_v2
from shared import canonical
from shared.canonical import canonical_bytes, digest_file


_COMMIT = "1" * 40
_GENERATION = "ghb-calibration-v2-g8"
_PURPOSE_FILES = {
    "full_aggregate": "full-aggregate-final.log",
    "campaign": "campaign-result.json",
    "verifier": "verifier-result.json",
    "phase1a_report": "phase1a-hardening-report.json",
}


class EvidenceManifestV2Tests(unittest.TestCase):
    def _fixture(
        self,
        root: Path,
    ) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        for purpose, name in _PURPOSE_FILES.items():
            path = root / name
            path.write_text(f"{purpose}\n", encoding="utf-8")
            rows.append(
                {
                    "artifact_path": name,
                    "artifact_digest": digest_file(path),
                    "command": ["python3", "-m", purpose],
                    "exit_code": 0,
                    "status": "authoritative",
                    "purpose": purpose,
                    "implementation_commit": _COMMIT,
                    "suite_generation": _GENERATION,
                }
            )
        return rows

    def _build(
        self,
        root: Path,
        rows: list[dict[str, object]],
    ) -> dict[str, object]:
        return evidence_manifest_v2.build_evidence_manifest(
            evidence_root=root,
            implementation_commit=_COMMIT,
            suite_generation=_GENERATION,
            artifacts=rows,
        )

    def test_builds_four_exact_authoritative_purposes(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = self._build(root, self._fixture(root))

        self.assertEqual(manifest["manifest_version"], 2)
        self.assertEqual(len(manifest["artifacts"]), 4)
        self.assertEqual(
            {
                row["purpose"]
                for row in manifest["artifacts"]
                if row["status"] == "authoritative"
            },
            set(_PURPOSE_FILES),
        )

    def test_superseded_rows_do_not_compete_with_authorities(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows = self._fixture(root)
            superseded = root / "campaign-superseded.json"
            superseded.write_text("old\n", encoding="utf-8")
            rows.append(
                {
                    **rows[1],
                    "artifact_path": superseded.name,
                    "artifact_digest": digest_file(superseded),
                    "status": "superseded",
                }
            )

            manifest = self._build(root, rows)

        self.assertEqual(len(manifest["artifacts"]), 5)

    def test_rejects_authoritative_or_superseded_lexical_symlink(
        self,
    ) -> None:
        for status in ("authoritative", "superseded"):
            with (
                self.subTest(status=status),
                tempfile.TemporaryDirectory() as temporary,
            ):
                root = Path(temporary)
                rows = self._fixture(root)
                payload = root / f"{status}-payload.bin"
                payload.write_bytes(b"reviewer-controlled\n")
                if status == "authoritative":
                    row = rows[0]
                    (root / str(row["artifact_path"])).unlink()
                else:
                    row = {
                        **rows[1],
                        "artifact_path": "campaign-superseded.json",
                        "status": "superseded",
                    }
                    rows.append(row)
                link = root / str(row["artifact_path"])
                link.symlink_to(payload.name)
                row["artifact_digest"] = digest_file(payload)

                with self.assertRaises(
                    evidence_manifest_v2.EvidenceManifestError
                ):
                    self._build(root, rows)

    def test_rejects_symlink_root_hardlink_fifo_and_nested_path(self) -> None:
        for mutation in ("root_symlink", "hardlink", "fifo", "nested"):
            with (
                self.subTest(mutation=mutation),
                tempfile.TemporaryDirectory() as temporary,
            ):
                base = Path(temporary)
                root = base / "evidence"
                root.mkdir()
                rows = self._fixture(root)
                evidence_root = root
                row = rows[0]
                selected = root / str(row["artifact_path"])
                if mutation == "root_symlink":
                    evidence_root = base / "evidence-alias"
                    evidence_root.symlink_to(root, target_is_directory=True)
                elif mutation == "hardlink":
                    payload = root / "hardlink-payload.bin"
                    payload.write_bytes(selected.read_bytes())
                    selected.unlink()
                    os.link(payload, selected)
                elif mutation == "fifo":
                    selected.unlink()
                    os.mkfifo(selected)
                else:
                    nested = root / "nested"
                    nested.mkdir()
                    moved = nested / selected.name
                    selected.rename(moved)
                    row["artifact_path"] = f"nested/{selected.name}"
                    row["artifact_digest"] = digest_file(moved)

                with self.assertRaises(
                    evidence_manifest_v2.EvidenceManifestError
                ):
                    self._build(evidence_root, rows)

    def test_rejects_leaf_replacement_before_descriptor_hash(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows = self._fixture(root)
            selected = root / str(rows[0]["artifact_path"])
            displaced = root / "displaced.bin"
            real_digest_at = canonical.digest_file_at

            def replace_then_hash(directory_fd: int, name: str) -> str:
                if name == selected.name and not displaced.exists():
                    selected.rename(displaced)
                    selected.write_bytes(b"replacement\n")
                return real_digest_at(directory_fd, name)

            with mock.patch.object(
                evidence_manifest_v2,
                "digest_file_at",
                side_effect=replace_then_hash,
                create=True,
            ) as hashing:
                with self.assertRaises(
                    evidence_manifest_v2.EvidenceManifestError
                ):
                    self._build(root, rows)
            self.assertTrue(hashing.called)

    def test_rejects_parent_entry_replacement_after_root_open(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            base = Path(temporary)
            root = base / "evidence"
            root.mkdir()
            rows = self._fixture(root)
            displaced = base / "evidence-original"
            real_digest_at = canonical.digest_file_at
            replaced = False

            def replace_parent_then_hash(
                directory_fd: int,
                name: str,
            ) -> str:
                nonlocal replaced
                if not replaced:
                    root.rename(displaced)
                    root.mkdir()
                    (root / "forged-extra.log").write_text(
                        "forged\n",
                        encoding="utf-8",
                    )
                    replaced = True
                return real_digest_at(directory_fd, name)

            with mock.patch.object(
                evidence_manifest_v2,
                "digest_file_at",
                side_effect=replace_parent_then_hash,
                create=True,
            ) as hashing:
                with self.assertRaises(
                    evidence_manifest_v2.EvidenceManifestError
                ):
                    self._build(root, rows)
            self.assertTrue(hashing.called)

    def test_writer_emits_exactly_one_canonical_representation(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "evidence-manifest.json"
            manifest = {
                "manifest_content_digest": "sha256:" + ("0" * 64),
                "manifest_version": 2,
            }

            evidence_manifest_v2.write_evidence_manifest(path, manifest)

            self.assertEqual(path.read_bytes(), canonical_bytes(manifest))

    def test_rejects_ambiguous_drifted_or_unlisted_evidence(self) -> None:
        mutations = (
            "missing-purpose",
            "duplicate-authority",
            "fifth-authority",
            "superseded-only",
            "empty-command",
            "string-command",
            "unknown-field",
            "missing-field",
            "implementation-drift",
            "generation-drift",
            "digest",
            "unlisted",
            "nonzero",
        )
        for mutation in mutations:
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                rows = self._fixture(root)
                changed = copy.deepcopy(rows)
                if mutation == "missing-purpose":
                    removed = changed.pop()
                    (root / str(removed["artifact_path"])).unlink()
                elif mutation == "duplicate-authority":
                    changed[1]["purpose"] = "full_aggregate"
                elif mutation == "fifth-authority":
                    extra = root / "extra-authority.json"
                    extra.write_text("extra\n", encoding="utf-8")
                    changed.append(
                        {
                            **changed[1],
                            "artifact_path": extra.name,
                            "artifact_digest": digest_file(extra),
                        }
                    )
                elif mutation == "superseded-only":
                    changed[0]["status"] = "superseded"
                elif mutation == "empty-command":
                    changed[0]["command"] = []
                elif mutation == "string-command":
                    changed[0]["command"] = "python3 aggregate"
                elif mutation == "unknown-field":
                    changed[0]["unexpected"] = True
                elif mutation == "missing-field":
                    changed[0].pop("purpose")
                elif mutation == "implementation-drift":
                    changed[0]["implementation_commit"] = "2" * 40
                elif mutation == "generation-drift":
                    changed[0]["suite_generation"] = (
                        "ghb-calibration-v2-g7"
                    )
                elif mutation == "digest":
                    changed[0]["artifact_digest"] = "sha256:" + ("0" * 64)
                elif mutation == "unlisted":
                    (root / "extra.log").write_text(
                        "hidden\n",
                        encoding="utf-8",
                    )
                else:
                    changed[0]["exit_code"] = 1
                with self.assertRaises(
                    evidence_manifest_v2.EvidenceManifestError
                ):
                    self._build(root, changed)


if __name__ == "__main__":
    unittest.main()
