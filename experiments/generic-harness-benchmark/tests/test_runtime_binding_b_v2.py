from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from shared.canonical import canonical_bytes, digest_value
from verifier import runtime_binding_b_v2


_G8 = "ghb-calibration-v2-g8"
_G9 = "ghb-calibration-v2-g9"
_COMMIT = "9" * 40
_CLOSURE = "sha256:" + ("1" * 64)
_MANIFEST = "sha256:" + ("2" * 64)
_INVENTORY = "sha256:" + ("3" * 64)


def _binding(generation: str = _G9) -> dict[str, object]:
    return {
        "artifact_role": "phase1a_runtime_bundle",
        "binding_type": "ghb_runtime_bundle_binding",
        "binding_version": 1,
        "implementation_commit": _COMMIT,
        "runtime_bundle_inventory_digest": _INVENTORY,
        "runtime_bundle_manifest_digest": _MANIFEST,
        "runtime_closure_digest": _CLOSURE,
        "suite_generation": generation,
    }


class RuntimeBindingBTests(unittest.TestCase):
    def _verify(self, root: Path) -> dict[str, str]:
        return runtime_binding_b_v2.verify_runtime_binding(
            bundle_root=root,
            expected_generation=_G9,
            expected_implementation_commit=_COMMIT,
            expected_runtime_closure_digest=_CLOSURE,
            expected_manifest_digest=_MANIFEST,
            expected_inventory_digest=_INVENTORY,
        )

    def test_verifier_recomputes_exact_binding_identity(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            binding = _binding()
            (root / "binding.json").write_bytes(canonical_bytes(binding))

            self.assertEqual(
                self._verify(root),
                {
                    "runtime_bundle_binding_digest": digest_value(binding),
                    "runtime_bundle_inventory_digest": _INVENTORY,
                    "runtime_bundle_manifest_digest": _MANIFEST,
                    "runtime_closure_digest": _CLOSURE,
                },
            )

    def test_verifier_rejects_stale_or_noncanonical_binding(self) -> None:
        for mutation in ("stale", "pretty"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                binding = _binding(_G8 if mutation == "stale" else _G9)
                encoded = (
                    json.dumps(binding, indent=2).encode("utf-8")
                    if mutation == "pretty"
                    else canonical_bytes(binding)
                )
                (root / "binding.json").write_bytes(encoded)

                with self.assertRaises(
                    runtime_binding_b_v2.RuntimeBindingBError
                ):
                    self._verify(root)

    def test_verifier_does_not_import_campaign_binding_module(self) -> None:
        imported = set(runtime_binding_b_v2.__dict__)
        self.assertNotIn("runtime_binding_v2", imported)


if __name__ == "__main__":
    unittest.main()
