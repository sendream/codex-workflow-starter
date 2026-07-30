from __future__ import annotations

import json
import os
from pathlib import Path
import tempfile
import unittest

from calibration import runtime_binding_v2
from shared.canonical import canonical_bytes, digest_value


_G8 = "ghb-calibration-v2-g8"
_G9 = "ghb-calibration-v2-g9"
_G8_COMMIT = "8" * 40
_G9_COMMIT = "9" * 40
_CLOSURE_DIGEST = "sha256:" + ("1" * 64)
_MANIFEST_DIGEST = "sha256:" + ("2" * 64)
_INVENTORY_DIGEST = "sha256:" + ("3" * 64)


class RuntimeBindingV2Tests(unittest.TestCase):
    def _binding(
        self,
        *,
        generation: str = _G9,
        implementation_commit: str = _G9_COMMIT,
    ) -> dict[str, object]:
        return runtime_binding_v2.build_runtime_binding(
            suite_generation=generation,
            implementation_commit=implementation_commit,
            runtime_closure_digest=_CLOSURE_DIGEST,
            runtime_bundle_manifest_digest=_MANIFEST_DIGEST,
            runtime_bundle_inventory_digest=_INVENTORY_DIGEST,
        )

    def _verify(self, bundle_root: Path) -> dict[str, str]:
        return runtime_binding_v2.verify_runtime_binding(
            bundle_root=bundle_root,
            expected_generation=_G9,
            expected_implementation_commit=_G9_COMMIT,
            expected_runtime_closure_digest=_CLOSURE_DIGEST,
            expected_manifest_digest=_MANIFEST_DIGEST,
            expected_inventory_digest=_INVENTORY_DIGEST,
        )

    def test_exact_g9_binding_round_trips_as_canonical_bytes(self) -> None:
        binding = self._binding()
        with tempfile.TemporaryDirectory() as temporary:
            bundle_root = Path(temporary)
            runtime_binding_v2.write_runtime_binding(bundle_root, binding)

            identity = self._verify(bundle_root)

            self.assertEqual(
                (bundle_root / "binding.json").read_bytes(),
                canonical_bytes(binding),
            )
            self.assertEqual(
                identity,
                {
                    "runtime_bundle_binding_digest": digest_value(binding),
                    "runtime_bundle_inventory_digest": _INVENTORY_DIGEST,
                    "runtime_bundle_manifest_digest": _MANIFEST_DIGEST,
                    "runtime_closure_digest": _CLOSURE_DIGEST,
                },
            )

    def test_identical_payload_with_g8_provenance_is_rejected_as_g9(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            bundle_root = Path(temporary)
            runtime_binding_v2.write_runtime_binding(
                bundle_root,
                self._binding(
                    generation=_G8,
                    implementation_commit=_G8_COMMIT,
                ),
            )

            with self.assertRaisesRegex(
                runtime_binding_v2.RuntimeBindingError,
                "generation",
            ):
                self._verify(bundle_root)

    def test_missing_or_noncanonical_binding_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            bundle_root = Path(temporary)
            with self.assertRaisesRegex(
                runtime_binding_v2.RuntimeBindingError,
                "unavailable",
            ):
                self._verify(bundle_root)

            binding = self._binding()
            (bundle_root / "binding.json").write_bytes(
                json.dumps(binding, indent=2).encode("utf-8")
            )
            with self.assertRaisesRegex(
                runtime_binding_v2.RuntimeBindingError,
                "canonical",
            ):
                self._verify(bundle_root)

    def test_unknown_missing_and_drifted_fields_are_rejected(self) -> None:
        mutations = {
            "unknown": lambda value: value.__setitem__("extra", True),
            "missing": lambda value: value.pop("artifact_role"),
            "role": lambda value: value.__setitem__(
                "artifact_role",
                "untrusted_runtime",
            ),
            "generation": lambda value: value.__setitem__(
                "suite_generation",
                _G8,
            ),
            "commit": lambda value: value.__setitem__(
                "implementation_commit",
                _G8_COMMIT,
            ),
            "closure": lambda value: value.__setitem__(
                "runtime_closure_digest",
                "sha256:" + ("a" * 64),
            ),
            "manifest": lambda value: value.__setitem__(
                "runtime_bundle_manifest_digest",
                "sha256:" + ("b" * 64),
            ),
            "inventory": lambda value: value.__setitem__(
                "runtime_bundle_inventory_digest",
                "sha256:" + ("c" * 64),
            ),
        }
        for name, mutate in mutations.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                bundle_root = Path(temporary)
                binding = self._binding()
                mutate(binding)
                (bundle_root / "binding.json").write_bytes(
                    canonical_bytes(binding)
                )
                with self.assertRaises(
                    runtime_binding_v2.RuntimeBindingError
                ):
                    self._verify(bundle_root)

    def test_symlink_hardlink_and_fifo_binding_are_rejected(self) -> None:
        for kind in ("symlink", "hardlink", "fifo"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                bundle_root = Path(temporary)
                payload = bundle_root / "payload.json"
                payload.write_bytes(canonical_bytes(self._binding()))
                binding_path = bundle_root / "binding.json"
                if kind == "symlink":
                    binding_path.symlink_to(payload.name)
                elif kind == "hardlink":
                    os.link(payload, binding_path)
                else:
                    os.mkfifo(binding_path)

                with self.assertRaises(
                    runtime_binding_v2.RuntimeBindingError
                ):
                    self._verify(bundle_root)

    def test_writer_refuses_to_replace_existing_binding(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            bundle_root = Path(temporary)
            runtime_binding_v2.write_runtime_binding(
                bundle_root,
                self._binding(),
            )

            with self.assertRaises(
                runtime_binding_v2.RuntimeBindingError
            ):
                runtime_binding_v2.write_runtime_binding(
                    bundle_root,
                    self._binding(
                        generation=_G8,
                        implementation_commit=_G8_COMMIT,
                    ),
                )


if __name__ == "__main__":
    unittest.main()
