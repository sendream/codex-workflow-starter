from __future__ import annotations

import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest import mock

from calibration import runtime_bundle_v2
from calibration import runtime_closure
from calibration import sandbox
from shared.canonical import canonical_bytes, digest_value
from verifier import verifier_b


BENCHMARK_ROOT = Path(__file__).resolve().parents[1]
CLOSURE_PATH = (
    BENCHMARK_ROOT / "calibration" / "v2" / "sandbox-runtime-closure.yaml"
)


class RuntimeBundleV2Tests(unittest.TestCase):
    def test_campaign_projection_materializes_only_verified_bundle_bytes(
        self,
    ) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = root / "runtime-bundle"
            manifest = runtime_bundle_v2.build_runtime_bundle(
                closure,
                bundle,
            )
            identity = runtime_bundle_v2.runtime_bundle_identity(manifest)

            with mock.patch.object(
                runtime_closure,
                "discover_runtime_closure",
                side_effect=AssertionError("live Host discovery is forbidden"),
            ):
                projection = (
                    runtime_bundle_v2.build_campaign_runtime_projection(
                        closure=closure,
                        bundle_root=bundle,
                        projection_root=root / "campaign-projection",
                        expected_manifest_digest=identity[
                            "runtime_bundle_manifest_digest"
                        ],
                        expected_inventory_digest=identity[
                            "runtime_bundle_inventory_digest"
                        ],
                    )
                )

            self.assertTrue(projection.root.is_dir())
            self.assertTrue(
                projection.bwrap_path.is_relative_to(projection.root)
            )
            self.assertTrue(
                projection.systemd_run_path.is_relative_to(projection.root)
            )
            self.assertTrue(
                projection.python_path.is_relative_to(projection.root)
            )
            self.assertEqual(
                projection.manifest_digest,
                identity["runtime_bundle_manifest_digest"],
            )
            self.assertEqual(
                projection.inventory_digest,
                identity["runtime_bundle_inventory_digest"],
            )
            for path in projection.materialized_paths:
                metadata = path.stat()
                self.assertEqual(metadata.st_nlink, 1)
                self.assertEqual(metadata.st_mode & 0o222, 0)
                self.assertTrue(path.is_relative_to(projection.root))
            with runtime_closure.use_runtime_projection(projection):
                selected = runtime_closure.validate_runtime_closure(
                    CLOSURE_PATH
                )
                argv = runtime_closure.build_bwrap_argv(selected)
                copied_argv = runtime_closure.build_bwrap_argv(
                    json.loads(json.dumps(selected))
                )
                self.assertEqual(copied_argv, argv)
                self.assertEqual(Path(argv[0]), projection.bwrap_path)
                self.assertEqual(
                    sandbox._runtime_tool_path(
                        selected,
                        "systemd-run",
                    ),
                    projection.systemd_run_path,
                )
                self.assertEqual(
                    Path(argv[-1]),
                    Path("/usr/bin/python3.12"),
                )
                for index, argument in enumerate(argv[:-2]):
                    if argument == "--ro-bind":
                        self.assertTrue(
                            Path(argv[index + 1]).is_relative_to(
                                projection.root
                            )
                        )

    def test_projection_rejects_existing_or_unsafe_destination(self) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = root / "runtime-bundle"
            manifest = runtime_bundle_v2.build_runtime_bundle(
                closure,
                bundle,
            )
            identity = runtime_bundle_v2.runtime_bundle_identity(manifest)
            projection_root = root / "projection"
            projection_root.mkdir()

            with self.assertRaisesRegex(
                runtime_bundle_v2.RuntimeBundleError,
                "destination",
            ):
                runtime_bundle_v2.build_campaign_runtime_projection(
                    closure=closure,
                    bundle_root=bundle,
                    projection_root=projection_root,
                    expected_manifest_digest=identity[
                        "runtime_bundle_manifest_digest"
                    ],
                    expected_inventory_digest=identity[
                        "runtime_bundle_inventory_digest"
                    ],
                )

    def test_projection_rejects_suite_bundle_identity_mismatch(self) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = root / "runtime-bundle"
            runtime_bundle_v2.build_runtime_bundle(closure, bundle)

            with self.assertRaisesRegex(
                runtime_bundle_v2.RuntimeBundleError,
                "Suite binding",
            ):
                runtime_bundle_v2.build_campaign_runtime_projection(
                    closure=closure,
                    bundle_root=bundle,
                    projection_root=root / "projection",
                    expected_manifest_digest="sha256:" + ("a" * 64),
                    expected_inventory_digest="sha256:" + ("b" * 64),
                )

    def test_campaign_rejects_executable_or_mount_outside_projection(
        self,
    ) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = root / "runtime-bundle"
            manifest = runtime_bundle_v2.build_runtime_bundle(
                closure,
                bundle,
            )
            identity = runtime_bundle_v2.runtime_bundle_identity(manifest)
            projection = (
                runtime_bundle_v2.build_campaign_runtime_projection(
                    closure=closure,
                    bundle_root=bundle,
                    projection_root=root / "projection",
                    expected_manifest_digest=identity[
                        "runtime_bundle_manifest_digest"
                    ],
                    expected_inventory_digest=identity[
                        "runtime_bundle_inventory_digest"
                    ],
                )
            )
            for mutation in ("executable", "mount"):
                changed = json.loads(json.dumps(projection.closure))
                if mutation == "executable":
                    changed["bwrap_argv"][0] = "/usr/bin/bwrap"
                else:
                    first_bound = next(
                        row
                        for row in changed["mounts"]
                        if row["source"] is not None
                    )
                    first_bound["source"] = "/usr/lib/host-leak.so"
                forged = runtime_bundle_v2.RuntimeProjection(
                    root=projection.root,
                    closure=changed,
                    bwrap_path=projection.bwrap_path,
                    systemd_run_path=projection.systemd_run_path,
                    python_path=projection.python_path,
                    manifest_digest=projection.manifest_digest,
                    inventory_digest=projection.inventory_digest,
                    materialized_paths=projection.materialized_paths,
                )
                with self.subTest(mutation=mutation):
                    with self.assertRaisesRegex(
                        runtime_closure.RuntimeClosureError,
                        "projection",
                    ):
                        with runtime_closure.use_runtime_projection(forged):
                            pass

    def test_verifier_projection_does_not_call_campaign_builder(
        self,
    ) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            bundle = root / "runtime-bundle"
            manifest = runtime_bundle_v2.build_runtime_bundle(
                closure,
                bundle,
            )
            identity = runtime_bundle_v2.runtime_bundle_identity(manifest)
            with mock.patch.object(
                runtime_bundle_v2,
                "build_campaign_runtime_projection",
                side_effect=AssertionError(
                    "Verifier B must not call the campaign builder"
                ),
            ):
                projection = verifier_b.build_verifier_runtime_projection(
                    closure=closure,
                    bundle_root=bundle,
                    projection_root=root / "verifier-projection",
                    expected_manifest_digest=identity[
                        "runtime_bundle_manifest_digest"
                    ],
                    expected_inventory_digest=identity[
                        "runtime_bundle_inventory_digest"
                    ],
                )
            self.assertTrue(
                projection.bwrap_path.is_relative_to(projection.root)
            )

    def test_verifier_rejects_missing_extra_or_changed_tool_rows(
        self,
    ) -> None:
        closure = json.loads(CLOSURE_PATH.read_bytes())
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            original = root / "runtime-bundle"
            manifest = runtime_bundle_v2.build_runtime_bundle(
                closure,
                original,
            )
            identity = runtime_bundle_v2.runtime_bundle_identity(manifest)
            mutations = {
                "missing": lambda value: value["tools"].pop(),
                "extra": lambda value: value["tools"].append(
                    {
                        "digest": value["tools"][0]["digest"],
                        "name": "extra-tool",
                        "source": "/usr/bin/extra-tool",
                    }
                ),
                "changed": lambda value: value["tools"][0].__setitem__(
                    "name",
                    "renamed-tool",
                ),
            }
            for name, mutate in mutations.items():
                selected = root / f"bundle-{name}"
                shutil.copytree(original, selected)
                changed = json.loads(
                    (selected / "manifest.json").read_bytes()
                )
                mutate(changed)
                (selected / "manifest.json").write_bytes(
                    canonical_bytes(changed)
                )
                with self.subTest(mutation=name):
                    with self.assertRaisesRegex(
                        verifier_b.VerifierContractError,
                        "tool",
                    ):
                        verifier_b.build_verifier_runtime_projection(
                            closure=closure,
                            bundle_root=selected,
                            projection_root=root / f"projection-{name}",
                            expected_manifest_digest=identity[
                                "runtime_bundle_manifest_digest"
                            ],
                            expected_inventory_digest=identity[
                                "runtime_bundle_inventory_digest"
                            ],
                        )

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
