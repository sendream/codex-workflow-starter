from __future__ import annotations

import json
import hashlib
import shutil
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
RUNNER_ROOT = ROOT / "runner"
if str(RUNNER_ROOT) not in sys.path:
    sys.path.insert(0, str(RUNNER_ROOT))

from calibration import preflight_v2, revocation  # noqa: E402


G8 = "ghb-calibration-v2-g8"
G9 = "ghb-calibration-v2-g9"
G10 = "ghb-calibration-v2-g10"
V2_ROOT = ROOT / "calibration" / "v2"
SCHEMA_ROOT = ROOT / "schemas" / "v2"


def load_json(path: Path) -> dict[str, object]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise AssertionError(f"{path} must contain an object")
    return value


def generation_authority_paths(root: Path) -> tuple[Path, ...]:
    return (
        root / "critical-mutations.json",
        root / "trial-crosswalk.yaml",
        *sorted((root / "public-specs").glob("*.json")),
        *sorted((root / "arm-treatments").glob("*.json")),
        *sorted((root / "independent-oracles").glob("*.json")),
    )


class GenerationMigrationG9Tests(unittest.TestCase):
    def test_g9_is_stale_and_g10_is_the_only_active_generation(self) -> None:
        records = revocation.load_revocations(ROOT)

        self.assertIn(G8, records)
        self.assertEqual(records[G8].status, "stale")
        self.assertEqual(records[G8].replacement_generation, G9)
        self.assertIn(G9, records)
        self.assertEqual(records[G9].status, "stale")
        self.assertEqual(records[G9].replacement_generation, G10)
        with self.assertRaises(revocation.GenerationRevoked):
            revocation.require_generation_active(
                G8,
                purpose="phase1a-v2-hardening",
                source_root=ROOT,
            )
        with self.assertRaises(revocation.GenerationRevoked):
            revocation.require_generation_active(
                G9,
                purpose="phase1a-v2-hardening",
                source_root=ROOT,
            )
        revocation.require_generation_active(
            G10,
            purpose="phase1a-v2-hardening",
            source_root=ROOT,
        )

        replacements = {
            record.replacement_generation for record in records.values()
        }
        active = replacements - set(records)
        self.assertEqual(active, {G10})

    def test_every_frozen_authority_and_schema_uses_g10(self) -> None:
        for path in generation_authority_paths(V2_ROOT):
            with self.subTest(path=path.relative_to(ROOT)):
                self.assertEqual(load_json(path)["suite_generation"], G10)

        for path, property_name in (
            (SCHEMA_ROOT / "task-manifest.schema.json", "suite_generation"),
            (SCHEMA_ROOT / "trial-evidence.schema.json", "suite_generation"),
            (SCHEMA_ROOT / "gate-claim-result.schema.json", "suite_generation"),
            (
                SCHEMA_ROOT
                / "instrument-calibration-attestation.schema.json",
                "generation",
            ),
        ):
            with self.subTest(path=path.relative_to(ROOT)):
                schema = load_json(path)
                properties = schema["properties"]
                self.assertIsInstance(properties, dict)
                if path.name == "instrument-calibration-attestation.schema.json":
                    self.assertIn(G10, properties[property_name]["enum"])
                    pairs = {
                        branch["properties"]["generation"]["const"]:
                        branch["properties"]["generation_index_name"]["const"]
                        for branch in schema["oneOf"]
                    }
                    self.assertEqual(
                        pairs[G10],
                        "generation--"
                        + hashlib.sha256(G10.encode("utf-8")).hexdigest()
                        + "--index.json",
                    )
                else:
                    self.assertEqual(properties[property_name]["const"], G10)

    def test_g10_authorities_compile_and_one_g9_authority_is_rejected(
        self,
    ) -> None:
        contract = preflight_v2.compile_campaign_contract(
            authority_root=V2_ROOT,
            mutation_catalog_path=V2_ROOT / "critical-mutations.json",
        )
        for aggregate in contract.source_authorities.values():
            for entry in aggregate["entries"]:
                content = entry["content"]
                if (
                    isinstance(content, dict)
                    and "suite_generation" in content
                ):
                    self.assertEqual(content["suite_generation"], G10)

        with tempfile.TemporaryDirectory() as temporary:
            copied = Path(temporary) / "v2"
            shutil.copytree(V2_ROOT, copied)
            stale = copied / "public-specs" / "K-O01.json"
            payload = load_json(stale)
            payload["suite_generation"] = G9
            stale.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )

            with self.assertRaises(preflight_v2.PreflightV2Error):
                preflight_v2.compile_campaign_contract(
                    authority_root=copied,
                    mutation_catalog_path=copied / "critical-mutations.json",
                )


if __name__ == "__main__":
    unittest.main()
