from __future__ import annotations

import json
from pathlib import Path
import shutil
import tempfile
import unittest

from calibration import runtime_bundle_v2
from shared.canonical import canonical_bytes, digest_value


BENCHMARK_ROOT = Path(__file__).resolve().parents[1]
CLOSURE_PATH = (
    BENCHMARK_ROOT / "calibration" / "v2" / "sandbox-runtime-closure.yaml"
)


class RuntimeBundleV2Tests(unittest.TestCase):
    def test_content_addressed_bundle_captures_and_reverifies_runtime(
        self,
    ) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / "runtime-bundle"
            manifest = runtime_bundle_v2.build_runtime_bundle(
                closure,
                bundle,
            )
            rebuilt = runtime_bundle_v2.verify_runtime_bundle(
                closure,
                bundle,
            )

            self.assertEqual(rebuilt, manifest)
            self.assertEqual(
                (bundle / "manifest.json").read_bytes(),
                canonical_bytes(manifest),
            )
            self.assertGreater(len(manifest["objects"]), 100)
            self.assertEqual(
                {tool["name"] for tool in manifest["tools"]},
                {"bubblewrap", "ldd", "systemd-run"},
            )
            identity = runtime_bundle_v2.runtime_bundle_identity(manifest)
            self.assertEqual(
                set(identity),
                {
                    "runtime_bundle_inventory_digest",
                    "runtime_bundle_manifest_digest",
                },
            )
            self.assertEqual(
                identity["runtime_bundle_manifest_digest"],
                digest_value(runtime_bundle_v2.logical_manifest(manifest)),
            )
            self.assertEqual(
                identity["runtime_bundle_inventory_digest"],
                digest_value(runtime_bundle_v2.logical_inventory(manifest)),
            )

    def test_changed_object_is_rejected(self) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            bundle = Path(temporary) / "runtime-bundle"
            manifest = runtime_bundle_v2.build_runtime_bundle(
                closure,
                bundle,
            )
            first = bundle / "objects" / manifest["objects"][0]["digest"][7:]
            first.chmod(0o600)
            first.write_bytes(b"forged")

            with self.assertRaisesRegex(
                runtime_bundle_v2.RuntimeBundleError,
                "digest",
            ):
                runtime_bundle_v2.verify_runtime_bundle(closure, bundle)

    def test_bundle_identity_ignores_host_source_paths(self) -> None:
        original_closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            copied_sources = root / "relocated"
            copied_sources.mkdir()
            relocated_closure = json.loads(CLOSURE_PATH.read_bytes())

            rows = [
                *relocated_closure["tools"],
                relocated_closure["runtime"]["python"],
                relocated_closure["runtime"]["elf_loader"],
                *relocated_closure["runtime"]["libraries"],
            ]
            for index, row in enumerate(rows):
                destination = copied_sources / f"object-{index:04d}"
                shutil.copyfile(row["source"], destination)
                row["source"] = str(destination)

            stdlib = relocated_closure["runtime"]["stdlib"]
            stdlib_source = Path(stdlib["source"])
            relocated_stdlib = copied_sources / "stdlib"
            for file_row in stdlib["files"]:
                relative = Path(file_row["path"])
                destination = relocated_stdlib / relative
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(stdlib_source / relative, destination)
            stdlib["source"] = str(relocated_stdlib)

            first = runtime_bundle_v2.build_runtime_bundle(
                original_closure,
                root / "first-bundle",
            )
            second = runtime_bundle_v2.build_runtime_bundle(
                relocated_closure,
                root / "second-bundle",
            )

            self.assertNotEqual(first["sources"], second["sources"])
            self.assertNotEqual(
                first["runtime_closure_digest"],
                second["runtime_closure_digest"],
            )
            self.assertEqual(
                runtime_bundle_v2.runtime_bundle_identity(first),
                runtime_bundle_v2.runtime_bundle_identity(second),
            )

    def test_logical_identity_rejects_missing_extra_or_changed_bundle_rows(
        self,
    ) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            manifest = runtime_bundle_v2.build_runtime_bundle(
                closure,
                Path(temporary) / "runtime-bundle",
            )

            mutations = (
                ("missing", lambda value: value["objects"].pop()),
                (
                    "extra",
                    lambda value: value["objects"].append(
                        {
                            "digest": "sha256:" + ("f" * 64),
                            "size": 1,
                        }
                    ),
                ),
                (
                    "changed",
                    lambda value: value["sources"][0].__setitem__(
                        "digest",
                        "sha256:" + ("e" * 64),
                    ),
                ),
            )
            for name, mutate in mutations:
                changed = json.loads(json.dumps(manifest))
                mutate(changed)
                with self.subTest(mutation=name):
                    with self.assertRaises(
                        runtime_bundle_v2.RuntimeBundleError
                    ):
                        runtime_bundle_v2.runtime_bundle_identity(changed)


if __name__ == "__main__":
    unittest.main()
