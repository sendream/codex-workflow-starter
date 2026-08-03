from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from tools.ghb_phase1b.adapter import AdapterError, AgentRequest, AuthorizedCommandAdapter, CommandAdapter


SCRIPT = r'''
import json, os, sys, time
payload = json.loads(sys.stdin.buffer.read() or b"{}")
if payload.get("mode") == "sleep":
    time.sleep(5)
if payload.get("mode") == "large":
    sys.stdout.write("x" * 10000)
    sys.stdout.flush()
print(json.dumps({"stage_d_usage": {"input_tokens": 4, "output_tokens": 6},
                  "env_value": os.environ.get("VISIBLE"),
                  "cwd": os.getcwd()}))
'''


class AdapterTests(unittest.TestCase):
    def _script(self, root: Path) -> Path:
        path = root / "child.py"
        path.write_text(SCRIPT, encoding="utf-8")
        path.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
        return path

    def test_no_shell_exact_cwd_stdin_and_environment_allowlist(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = self._script(root)
            adapter = CommandAdapter(
                (sys.executable, str(script)),
                allowed_environment=frozenset({"VISIBLE"}),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
            )
            result = adapter.run(
                AgentRequest(
                    trial_id="t1",
                    workspace=root,
                    prompt=b'{"mode":"normal"}',
                    timeout_seconds=2,
                    environment={"VISIBLE": "yes", "SECRET": "no"},
                )
            )
        self.assertEqual(result.return_code, 0)
        payload = json.loads(result.stdout)
        self.assertEqual(payload["env_value"], "yes")
        self.assertEqual(Path(payload["cwd"]), root)
        self.assertEqual(result.token_usage, 10)
        self.assertIsNone(result.failure_domain)

    def test_authorized_adapter_rejects_shape_only_fake_permit(self) -> None:
        delegate = CommandAdapter(
            ("/usr/bin/true",),
            allowed_environment=frozenset(),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
        )
        fake_permit = SimpleNamespace(
            boundary={"approved_argv": ["/usr/bin/true"]},
            boundary_digest="sha256:" + "a" * 64,
        )
        with self.assertRaises(AdapterError):
            AuthorizedCommandAdapter(delegate, fake_permit)

    def test_timeout_is_candidate_failure_and_cleans_process_group(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = self._script(root)
            adapter = CommandAdapter((sys.executable, str(script)), allowed_environment=frozenset(), max_stdout_bytes=4096, max_stderr_bytes=4096)
            result = adapter.run(AgentRequest("t2", root, b'{"mode":"sleep"}', 0.1, {}))
        self.assertIsNone(result.return_code)
        self.assertTrue(result.timed_out)
        self.assertEqual(result.failure_domain, "candidate")

    def test_output_limit_is_candidate_failure_and_tokens_are_not_inferred(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = self._script(root)
            adapter = CommandAdapter((sys.executable, str(script)), allowed_environment=frozenset(), max_stdout_bytes=32, max_stderr_bytes=32)
            result = adapter.run(AgentRequest("t3", root, b'{"mode":"large"}', 2, {}))
        self.assertEqual(result.failure_domain, "candidate")
        self.assertIsNone(result.token_usage)
        self.assertLessEqual(len(result.stdout), 32)

    def test_output_limit_terminates_streaming_child_without_buffering_all_output(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = root / "flood.py"
            script.write_text(
                "import sys\n"
                "sys.stdout.write('x' * (32 * 1024 * 1024))\n"
                "sys.stdout.flush()\n",
                encoding="utf-8",
            )
            adapter = CommandAdapter(
                (sys.executable, str(script)),
                allowed_environment=frozenset(),
                max_stdout_bytes=32,
                max_stderr_bytes=32,
            )
            result = adapter.run(AgentRequest("t4", root, b"{}", 2, {}))
        self.assertEqual(result.failure_domain, "candidate")
        self.assertLessEqual(len(result.stdout), 32)


if __name__ == "__main__":
    unittest.main()
