from __future__ import annotations

import copy
from pathlib import Path
import tempfile
import unittest

from calibration import evidence_manifest_v2
from shared.canonical import digest_file


class EvidenceManifestV2Tests(unittest.TestCase):
    def _fixture(
        self, root: Path
    ) -> tuple[list[dict[str, object]], Path]:
        log = root / "full-aggregate-final.log"
        report = root / "phase1a-hardening-report.json"
        log.write_text("all tests passed\n", encoding="utf-8")
        report.write_text('{"valid":true}\n', encoding="utf-8")
        rows = [
            {
                "authority": "authoritative",
                "exit_code": 0,
                "kind": "full_aggregate_log",
                "path": log.name,
                "sha256": digest_file(log),
            },
            {
                "authority": "authoritative",
                "exit_code": 0,
                "kind": "phase1a_report",
                "path": report.name,
                "sha256": digest_file(report),
            },
        ]
        return rows, report

    def test_builds_one_exact_authoritative_inventory(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            rows, _ = self._fixture(root)
            manifest = evidence_manifest_v2.build_evidence_manifest(
                evidence_root=root,
                implementation_commit="1" * 40,
                suite_generation="ghb-calibration-v2-g7",
                artifacts=rows,
            )
        self.assertEqual(manifest["manifest_version"], 1)
        self.assertEqual(len(manifest["artifacts"]), 2)

    def test_rejects_ambiguous_drifted_or_unlisted_evidence(self) -> None:
        for mutation in (
            "two-aggregate",
            "digest",
            "unlisted",
            "nonzero",
            "superseded-final",
        ):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                rows, report = self._fixture(root)
                changed = copy.deepcopy(rows)
                if mutation == "two-aggregate":
                    changed[1]["kind"] = "full_aggregate_log"
                elif mutation == "digest":
                    changed[0]["sha256"] = "sha256:" + ("0" * 64)
                elif mutation == "unlisted":
                    (root / "extra.log").write_text("hidden\n", encoding="utf-8")
                elif mutation == "nonzero":
                    changed[0]["exit_code"] = 1
                else:
                    changed[0]["authority"] = "superseded"
                with self.assertRaises(
                    evidence_manifest_v2.EvidenceManifestError
                ):
                    evidence_manifest_v2.build_evidence_manifest(
                        evidence_root=root,
                        implementation_commit="1" * 40,
                        suite_generation="ghb-calibration-v2-g7",
                        artifacts=changed,
                    )


if __name__ == "__main__":
    unittest.main()
