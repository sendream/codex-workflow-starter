from __future__ import annotations

import hashlib
import json
import unittest

from tools.ghb_phase1b.readiness_manifest import (
    READINESS_MANIFEST_FIELDS,
    ReadinessManifestError,
    canonical_readiness_manifest_digest,
    validate_readiness_manifest,
)


def _manifest() -> dict[str, object]:
    body: dict[str, object] = {
        "record_type": "stage-d-readiness-manifest-v1",
        "schema_version": 1,
        "implementation_head": "a" * 40,
        "runtime_commit": "b" * 40,
        "source_digest": "sha256:" + "1" * 64,
        "test_count": 274,
        "test_command": "python3 -m unittest discover -s tools/ghb_phase1b/tests -t .",
        "route_readiness_path": "docs/evidence/20260805-ghb-stage-d-e2-route-readiness.json",
        "route_readiness_digest": "sha256:" + "2" * 64,
        "run_manifest_path": "docs/evidence/20260805-ghb-stage-d-pre-canary-hardening-run-manifest.json",
        "run_manifest_digest": "sha256:" + "3" * 64,
        "credential_boundary": True,
        "status": "prepared-not-authorized",
        "provider_calls": 0,
        "credentials_read": False,
        "canary_authorized": False,
        "screen_authorized": False,
        "formal_authorized": False,
    }
    body["digest"] = canonical_readiness_manifest_digest(body)
    return body


class ReadinessManifestTests(unittest.TestCase):
    def test_tracked_e2_readiness_manifest_is_closed(self) -> None:
        path = (
            __import__("pathlib").Path(__file__).parents[2]
            / ".."
            / "docs"
            / "evidence"
            / "20260805-ghb-stage-d-e2-readiness-manifest.json"
        ).resolve()
        value = json.loads(path.read_text(encoding="utf-8"))
        validate_readiness_manifest(value, root=path.parents[2])

    def test_valid_manifest_is_closed_and_recomputable(self) -> None:
        value = _manifest()
        self.assertEqual(set(value), READINESS_MANIFEST_FIELDS)
        validate_readiness_manifest(value, expected_implementation_head="a" * 40)

    def test_missing_run_manifest_binding_is_rejected(self) -> None:
        value = _manifest()
        value.pop("run_manifest_digest")
        with self.assertRaises(ReadinessManifestError):
            validate_readiness_manifest(value)

    def test_authorizing_state_is_rejected(self) -> None:
        value = _manifest()
        value["canary_authorized"] = True
        value["digest"] = canonical_readiness_manifest_digest(
            {key: item for key, item in value.items() if key != "digest"}
        )
        with self.assertRaises(ReadinessManifestError):
            validate_readiness_manifest(value)

    def test_head_drift_is_rejected(self) -> None:
        value = _manifest()
        with self.assertRaises(ReadinessManifestError):
            validate_readiness_manifest(value, expected_implementation_head="c" * 40)


if __name__ == "__main__":
    unittest.main()
