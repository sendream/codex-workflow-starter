from __future__ import annotations

import json
import os
import shutil
import stat
import tempfile
import unittest
from pathlib import Path

from tools.ghb_phase1b import sandbox_runtime
from tools.ghb_phase1b.sandbox_runtime import SandboxError, sandbox_available


class CredentialBoundaryTests(unittest.TestCase):
    def test_probe_fails_closed_when_nested_candidate_can_read_fake_auth(self) -> None:
        probe = getattr(sandbox_runtime, "run_credential_boundary_probe", None)
        self.assertTrue(callable(probe), "credential-boundary probe is required")
        assert probe is not None
        with tempfile.TemporaryDirectory() as raw:
            executable = Path(raw) / "unsafe-codex"
            executable.write_text(
                "#!/usr/bin/python3\n"
                "import json\n"
                "print(json.dumps({"
                "'credential_readable': True, 'workspace_readable': True"
                "}, sort_keys=True, separators=(',', ':')))\n",
                encoding="utf-8",
            )
            executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            with self.assertRaises(SandboxError):
                probe(executable, timeout_seconds=2)

    @unittest.skipUnless(
        sandbox_available() and shutil.which("codex") is not None,
        "installed Codex and bubblewrap are required",
    )
    def test_real_codex_nested_probe_denies_temporary_fake_auth_without_model_call(self) -> None:
        probe = getattr(sandbox_runtime, "run_credential_boundary_probe", None)
        self.assertTrue(callable(probe), "credential-boundary probe is required")
        assert probe is not None
        executable = Path(os.path.realpath(shutil.which("codex") or ""))

        result = probe(executable, timeout_seconds=10)

        self.assertTrue(result.passed)
        self.assertEqual(
            dict(result.observations),
            {"credential_readable": False, "workspace_readable": True},
        )
        self.assertRegex(result.digest, r"^sha256:[0-9a-f]{64}$")
        json.dumps(dict(result.observations), allow_nan=False)


if __name__ == "__main__":
    unittest.main()
