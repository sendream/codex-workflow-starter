from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from calibration import runtime_bundle_v2
from shared.canonical import canonical_bytes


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


if __name__ == "__main__":
    unittest.main()
