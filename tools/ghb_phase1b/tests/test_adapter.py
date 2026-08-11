from __future__ import annotations

import json
import hashlib
import os
import stat
import sys
import tempfile
import time
import unittest
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from types import MappingProxyType
from unittest import mock

from tools.ghb_phase1b import adapter as adapter_module
from tools.ghb_phase1b.adapter import (
    AdapterError,
    AgentRequest,
    AgentRun,
    AuthorizedCommandAdapter,
    CommandAdapter,
    _run_dormant_e4_locked_adapter,
    run_e4_locked_adapter_v3,
)
from tools.ghb_phase1b.auth_route import build_historical_e3_auth_route_contract_v1
from tools.ghb_phase1b.egress_guard import EgressGuardError, HostEgressGuard
from tools.ghb_phase1b.egress_guard import build_e4_guard_receipt_v3
from tools.ghb_phase1b.egress_receipt import (
    EgressAttemptBinding,
    EgressAttemptBindingV3,
    EgressReceiptError,
    validate_e4_egress_receipt_v3,
)
from tools.ghb_phase1b.live_boundary import LiveRunPermit
from tools.ghb_phase1b.tests.test_authorization_packet import _dormant_e4_route_contract
from tools.ghb_phase1b.trial_evidence import allocate_trial_evidence_root
from tools.ghb_phase1b import process_supervisor
from tools.ghb_phase1b import authority_deployment, completion_authority_service
from tools.ghb_phase1b.sandbox_runtime import (
    SandboxError,
    build_sandbox_argv,
    run_read_scope_probe,
    sandbox_available,
)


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


def _valid_auth_route() -> dict[str, object]:
    return build_historical_e3_auth_route_contract_v1(
        provider_id="openai",
        endpoint_contract_digest="sha256:" + "1" * 64,
        auth_metadata={
            "record_type": "stage_d_codex_auth_metadata_v1",
            "auth_contract_id": "codex-cli-0.146.0-chatgpt",
            "auth_mode": "chatgpt",
            "auth_metadata_digest": "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87",
        },
        provider_home_digest="sha256:" + "2" * 64,
    )


def _e4_test_permit(
    root: Path, *, authorization_record_digest: str, schedule_digest: str
):
    authority_root = root / "authority"
    authority_root.mkdir(mode=0o700)
    authority = authority_deployment._TestCompletionAuthority(authority_root)
    head = authority.execution_anchor_current()["current_external_monotonic_head"]
    with mock.patch.object(
        completion_authority_service,
        "_utc_now",
        return_value=datetime(2026, 8, 11, 0, 0, tzinfo=timezone.utc),
    ):
        return authority_deployment._issue_e4_phase_permit_for_test(
            authority_contract_digest="sha256:" + "1" * 64,
            authority_current_head=head,
            authorization_phase="canary",
            authorization_record_digest=authorization_record_digest,
            expires_at_utc="2026-08-11T00:15:00Z",
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
            host_binding_digest="sha256:" + "2" * 64,
            ledger_header_digest="sha256:" + "3" * 64,
            schedule_digest=schedule_digest,
            authority=authority,
            allow_test_seam=True,
        )


def _live_bridge_command(bridge: Path, executable: Path, home: Path) -> tuple[str, ...]:
    route = _valid_auth_route()
    return (
        sys.executable,
        str(bridge),
        "--codex-executable", str(executable),
        "--codex-home", str(home),
        "--codex-binary-digest", "sha256:" + "3" * 64,
        "--codex-home-digest", "sha256:" + "2" * 64,
        "--timeout-seconds", "120",
        "--model", "gpt-5.6-sol",
        "--reasoning-effort", "high",
        "--experiment-generation", str(route["experiment_generation"]),
        "--provider-id", str(route["provider_id"]),
        "--endpoint-contract-digest", str(route["endpoint_contract_digest"]),
        "--auth-mode", str(route["auth_mode"]),
        "--auth-metadata-digest", str(route["auth_metadata_digest"]),
        "--provider-home-digest", str(route["provider_home_digest"]),
        "--connect-host", str(route["connect_host"]),
        "--connect-port", str(route["connect_port"]),
        "--sni-host", str(route["sni_host"]),
        "--path-observation", str(route["path_observation"]),
        "--path-enforced", "false",
        "--credential-material", str(route["credential_material"]),
        "--auth-route-contract-digest", str(route["self_digest"]),
    )


def _attempt_binding(
    *, auth_route_contract_digest: str | None = None
) -> EgressAttemptBinding:
    return EgressAttemptBinding(
        experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
        authorization_id="user-approval-1",
        authorization_scope_digest="sha256:" + "4" * 64,
        single_use_nonce_digest=(
            "sha256:" + hashlib.sha256(b"sensitive-nonce-value").hexdigest()
        ),
        boundary_digest="sha256:" + "5" * 64,
        auth_route_contract_digest=(
            auth_route_contract_digest or str(_valid_auth_route()["self_digest"])
        ),
    )


def _forged_binding(
    source: EgressAttemptBinding | None = None,
    **changes: str,
) -> EgressAttemptBinding:
    source = source or _attempt_binding()
    candidate = object.__new__(EgressAttemptBinding)
    for field in (
        "experiment_generation",
        "authorization_id",
        "authorization_scope_digest",
        "single_use_nonce_digest",
        "boundary_digest",
        "auth_route_contract_digest",
    ):
        object.__setattr__(candidate, field, changes.get(field, getattr(source, field)))
    return candidate


class AdapterTests(unittest.TestCase):
    def test_historical_adapter_fixture_ignores_public_route_builder_poison(self) -> None:
        from tools.ghb_phase1b import auth_route as route_module

        historical = getattr(
            route_module, "build_historical_e3_auth_route_contract_v1", None
        )
        self.assertTrue(callable(historical), "missing exact historical route builder")
        with mock.patch.dict(
            _valid_auth_route.__globals__,
            {
                "build_auth_route_contract": mock.Mock(
                    side_effect=AssertionError("historical adapter fixture called public route builder")
                ),
                "build_historical_e3_auth_route_contract_v1": historical,
            },
        ):
            route = _valid_auth_route()
        self.assertEqual(route["experiment_generation"], "ghb-stage-d-g10-gpt-5p6-sol-high-e3")

    def test_agent_run_new_fields_are_exact_and_historical_defaults_are_compatible(self) -> None:
        historical = AgentRun(0, False, b"", b"", 0, None, None)
        self.assertFalse(historical.stderr_overflow)
        self.assertIsNone(historical.egress_receipt_path)
        self.assertIsNone(historical.egress_receipt)
        with self.assertRaisesRegex(AdapterError, "stderr overflow flag"):
            AgentRun(0, False, b"", b"", 0, None, None, stderr_overflow=1)  # type: ignore[arg-type]

        class PathSubclass(type(Path())):
            pass

        with self.assertRaisesRegex(AdapterError, "egress receipt path"):
            AgentRun(
                0,
                False,
                b"",
                b"",
                0,
                None,
                None,
                egress_receipt_path=PathSubclass("/tmp/receipt"),
            )

    def test_nonzero_result_carries_typed_redacted_failure_metadata(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = root / "failure.py"
            script.write_text(
                "import sys\n"
                "sys.stderr.write('model gpt-5.6-sol is not available; secret=hidden\\n')\n"
                "raise SystemExit(2)\n",
                encoding="utf-8",
            )
            adapter = CommandAdapter(
                (sys.executable, str(script)),
                allowed_environment=frozenset(),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
            )
            result = adapter.run(AgentRequest("failure", root, b"{}", 2, {}))
        self.assertEqual(result.failure_domain, "candidate")
        self.assertEqual(result.failure_stage, "model_route")
        self.assertEqual(result.failure_code, "model_unavailable")
        self.assertFalse(result.failure_retryable)
        self.assertRegex(result.failure_summary_digest or "", r"^sha256:[0-9a-f]{64}$")

    @unittest.skipUnless(sandbox_available(), "bubblewrap is required for the read-scope probe")
    def test_read_scope_probe_proves_workspace_only_view(self) -> None:
        result = run_read_scope_probe(Path(__file__).parents[3])
        self.assertTrue(result.passed)
        self.assertRegex(result.digest, r"^sha256:[0-9a-f]{64}$")
        self.assertTrue(result.observations["workspace_visible"])
        self.assertFalse(result.observations["repository_root_visible"])
        self.assertFalse(result.observations["benchmark_root_visible"])
        self.assertFalse(result.observations["agent_state_visible"])
        self.assertFalse(result.observations["codex_auth_visible"])

    @mock.patch("tools.ghb_phase1b.process_supervisor.os.path.isdir", return_value=False)
    @mock.patch("tools.ghb_phase1b.process_supervisor._prctl", return_value=True)
    def test_supervisor_fails_before_target_without_proc(
        self, _prctl: mock.Mock, _isdir: mock.Mock
    ) -> None:
        self.assertEqual(process_supervisor.main(["--", "/usr/bin/true"]), 125)

    def _permit(self, argv: tuple[str, ...]) -> LiveRunPermit:
        permit = object.__new__(LiveRunPermit)
        boundary = {
            "approved_argv": argv,
            "authorization_id": "user-approval-1",
            "authorization_scope_digest": "sha256:" + "4" * 64,
            "single_use_nonce": "sensitive-nonce-value",
            "experiment_generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e3",
            "auth_route_contract_digest": str(_valid_auth_route()["self_digest"]),
            "source_root": str(Path.cwd()),
            "approved_executable": argv[0],
            "outer_executable_digest": "sha256:" + "6" * 64,
            "implementation_commit": "0" * 40,
            "runtime_commit": "0" * 40,
            "stage_d_source_digest": "sha256:" + "c" * 64,
        }
        immutable = MappingProxyType(boundary)
        canonical = json.dumps(
            dict(immutable), sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        object.__setattr__(permit, "boundary", immutable)
        object.__setattr__(
            permit,
            "boundary_digest",
            "sha256:" + hashlib.sha256(canonical).hexdigest(),
        )
        object.__setattr__(permit, "manifest_digest", "sha256:" + "b" * 64)
        object.__setattr__(permit, "source_commit", "0" * 40)
        object.__setattr__(permit, "stage_d_source_digest", "sha256:" + "c" * 64)
        object.__setattr__(permit, "preflight_digest", "sha256:" + "d" * 64)
        return permit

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

    def test_non_live_accepts_mapping_proxy_environment(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = CommandAdapter(
                (sys.executable, str(self._script(root))),
                allowed_environment=frozenset({"VISIBLE"}),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
            )
            result = adapter.run(
                AgentRequest(
                    "mapping-proxy",
                    root,
                    b'{}',
                    2,
                    MappingProxyType({"VISIBLE": "proxy", "SECRET": "hidden"}),
                )
            )
        self.assertEqual(result.return_code, 0)
        self.assertEqual(json.loads(result.stdout)["env_value"], "proxy")

    def test_non_live_accepts_plain_agent_request_subclass(self) -> None:
        class PlainRequest(AgentRequest):
            pass

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = CommandAdapter(
                (sys.executable, str(self._script(root))),
                allowed_environment=frozenset({"VISIBLE"}),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
            )
            result = adapter.run(
                PlainRequest("subclass", root, b'{}', 2, {"VISIBLE": "plain"})
            )
        self.assertEqual(result.return_code, 0)
        self.assertEqual(json.loads(result.stdout)["env_value"], "plain")

    def test_non_live_behavior_mapping_uses_items_and_keeps_allowlist(self) -> None:
        callbacks: list[str] = []

        class BehaviorMapping(dict[str, str]):
            def items(self):  # type: ignore[override]
                callbacks.append("items")
                return super().items()

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = root / "environment.py"
            script.write_text(
                "import json, os, sys\n"
                "sys.stdin.buffer.read()\n"
                "print(json.dumps({\n"
                "  'visible': os.environ.get('VISIBLE'),\n"
                "  'secret': os.environ.get('SECRET'),\n"
                "}))\n",
                encoding="utf-8",
            )
            adapter = CommandAdapter(
                (sys.executable, str(script)),
                allowed_environment=frozenset({"VISIBLE"}),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
            )
            result = adapter.run(
                AgentRequest(
                    "behavior-mapping",
                    root,
                    b'{}',
                    2,
                    BehaviorMapping(VISIBLE="allowed", SECRET="blocked"),
                )
            )
        self.assertEqual(result.return_code, 0)
        self.assertEqual(callbacks, ["items"])
        self.assertEqual(
            json.loads(result.stdout),
            {"visible": "allowed", "secret": None},
        )

    def test_sandboxed_adapter_cannot_read_host_paths(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            host_secret = root / "host-secret.txt"
            host_secret.write_text("do-not-expose", encoding="utf-8")
            script = workspace / "probe.py"
            script.write_text(
                "import json, pathlib\n"
                "print(json.dumps({\n"
                "  'workspace': pathlib.Path('/workspace').is_dir(),\n"
                "  'host_secret': pathlib.Path(%r).exists(),\n"
                "  'repo_file': pathlib.Path('/home/lsy/code/codex-workflow/task_plan.md').exists(),\n"
                "  'agent_state': pathlib.Path('/home/lsy/code/codex-workflow/.agent-state').exists(),\n"
                "}))\n" % str(host_secret),
                encoding="utf-8",
            )
            adapter = CommandAdapter(
                (sys.executable, str(script)),
                allowed_environment=frozenset(),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
                sandboxed=True,
            )
            result = adapter.run(
                AgentRequest("sandbox-read-scope", workspace, b"{}", 2, {})
            )
        self.assertEqual(result.return_code, 0)
        self.assertIsNone(result.failure_domain)
        observed = json.loads(result.stdout)
        self.assertTrue(observed["workspace"])
        self.assertFalse(observed["host_secret"])
        self.assertFalse(observed["repo_file"])
        self.assertFalse(observed["agent_state"])

    def test_internal_authorized_live_seam_validates_receipt_against_permit_binding(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bridge = root / "codex_bridge.py"
            bridge.write_text(
                "import sys\n"
                "sys.stdin.buffer.read()\n"
                "print('{}', flush=True)\n",
                encoding="utf-8",
            )
            bridge.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            workspace = root / "workspace"
            workspace.mkdir()
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            command = _live_bridge_command(bridge, executable, home)
            captured_routes: list[dict[str, object]] = []
            permit = self._permit(command)
            expected_binding = EgressAttemptBinding(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                authorization_id="user-approval-1",
                authorization_scope_digest="sha256:" + "4" * 64,
                single_use_nonce_digest=(
                    "sha256:" + hashlib.sha256(b"sensitive-nonce-value").hexdigest()
                ),
                boundary_digest=permit.boundary_digest,
                auth_route_contract_digest=str(_valid_auth_route()["self_digest"]),
            )
            request = AgentRequest(
                "receipt",
                workspace,
                b"{}",
                2,
                {},
                attempt_binding=expected_binding,
                evidence_root=root,
            )

            def guard_factory(
                socket_path: Path,
                *,
                auth_route_contract: dict[str, object],
                attempt_binding: EgressAttemptBinding,
            ) -> HostEgressGuard:
                captured_routes.append(dict(auth_route_contract))
                self.assertEqual(attempt_binding, expected_binding)
                return HostEgressGuard(
                    socket_path,
                    auth_route_contract=auth_route_contract,
                    attempt_binding=attempt_binding,
                )

            def build_sandbox(value: tuple[str, ...], **_: object) -> tuple[str, ...]:
                object.__setattr__(
                    request,
                    "attempt_binding",
                    _forged_binding(authorization_id="caller-drift-after-guard"),
                )
                return tuple(value)

            with mock.patch(
                "tools.ghb_phase1b.adapter.HostEgressGuard",
                side_effect=guard_factory,
            ), mock.patch(
                "tools.ghb_phase1b.adapter.build_sandbox_argv",
                side_effect=build_sandbox,
            ), mock.patch(
                "tools.ghb_phase1b.adapter.assert_live_permit_active"
            ):
                adapter = CommandAdapter(
                    command,
                    allowed_environment=frozenset(),
                    max_stdout_bytes=4096,
                    max_stderr_bytes=4096,
                    sandboxed=True,
                )
                result = adapter._run_authorized(
                    request,
                    permit=permit,
                )
        self.assertEqual(result.return_code, 0)
        self.assertIsNone(result.egress_receipt)
        self.assertIsNone(result.failure_domain)
        self.assertEqual(
            result.egress_receipt_path,
            root / "egress" / "guard-receipt-v2.json",
        )
        self.assertEqual(captured_routes, [_valid_auth_route()])

    def test_every_started_live_exit_persists_before_return(self) -> None:
        rows = (
            ("success", "print('{}')\n", 2, 4096, 4096, 0, False, False),
            ("provider", "import sys\nsys.stderr.write('provider failed')\nraise SystemExit(2)\n", 2, 4096, 4096, 2, False, False),
            ("timeout", "import time\ntime.sleep(2)\n", 0.05, 4096, 4096, None, True, False),
            ("stderr-overflow", "import sys\nsys.stderr.write('x' * 10000)\n", 2, 4096, 32, "nonzero", False, True),
            ("candidate-output", "print('not-candidate-json')\n", 2, 4096, 4096, 0, False, False),
        )
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            for name, source, timeout, stdout_limit, stderr_limit, code, timed_out, stderr_overflow in rows:
                with self.subTest(name=name):
                    root = base / name
                    root.mkdir()
                    workspace = root / "workspace"
                    workspace.mkdir()
                    evidence = root / "evidence"
                    evidence.mkdir(mode=0o700)
                    bridge = root / "codex_bridge.py"
                    bridge.write_text(source, encoding="utf-8")
                    home = root / "home"
                    home.mkdir()
                    executable = root / "codex"
                    executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
                    command = _live_bridge_command(bridge, executable, home)
                    permit = self._permit(command)
                    binding = adapter_module._derive_attempt_binding_from_permit(permit)
                    adapter = CommandAdapter(
                        command,
                        allowed_environment=frozenset(),
                        max_stdout_bytes=stdout_limit,
                        max_stderr_bytes=stderr_limit,
                        sandboxed=True,
                    )
                    request = AgentRequest(
                        name,
                        workspace,
                        b"{}",
                        timeout,
                        {},
                        attempt_binding=binding,
                        evidence_root=evidence,
                    )
                    with mock.patch(
                        "tools.ghb_phase1b.adapter.build_sandbox_argv",
                        side_effect=lambda value, **_: tuple(value),
                    ), mock.patch(
                        "tools.ghb_phase1b.adapter.assert_live_permit_active"
                    ):
                        result = adapter._run_authorized(request, permit=permit)
                    self.assertTrue(result.invocation_started)
                    if code == "nonzero":
                        self.assertNotEqual(result.return_code, 0)
                    else:
                        self.assertEqual(result.return_code, code)
                    self.assertEqual(result.timed_out, timed_out)
                    self.assertIs(result.stderr_overflow, stderr_overflow)
                    self.assertEqual(
                        result.egress_receipt_path,
                        evidence / "egress" / "guard-receipt-v2.json",
                    )
                    self.assertTrue(result.egress_receipt_path.is_file())

    def test_live_missing_or_drifted_evidence_root_never_starts(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bridge = root / "codex_bridge.py"
            bridge.write_text("print('{}')\n", encoding="utf-8")
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            command = _live_bridge_command(bridge, executable, home)
            permit = self._permit(command)
            binding = adapter_module._derive_attempt_binding_from_permit(permit)
            adapter = CommandAdapter(
                command,
                allowed_environment=frozenset(),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
                sandboxed=True,
            )
            for evidence_root in (None, Path("relative"), root / "missing"):
                request = AgentRequest(
                    "invalid-root", root, b"{}", 1, {},
                    attempt_binding=binding,
                    evidence_root=evidence_root,
                )
                with self.subTest(evidence_root=evidence_root), mock.patch(
                    "tools.ghb_phase1b.adapter.HostEgressGuard"
                ) as guard, mock.patch(
                    "tools.ghb_phase1b.adapter.subprocess.Popen"
                ) as popen, mock.patch(
                    "tools.ghb_phase1b.adapter.assert_live_permit_active"
                ):
                    result = adapter._run_authorized(request, permit=permit)
                self.assertFalse(result.invocation_started)
                self.assertEqual(result.failure_code, "egress_evidence_root_invalid")
                self.assertIsNone(result.egress_receipt_path)
                guard.assert_not_called()
                popen.assert_not_called()

    def test_guard_close_failure_still_snapshots_and_persists(self) -> None:
        original_close = HostEgressGuard.close
        events: list[str] = []

        def close_then_fail(guard: HostEgressGuard) -> None:
            original_close(guard)
            events.append("close")
            raise EgressGuardError("sensitive guard detail")

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            evidence = root / "evidence"
            evidence.mkdir(mode=0o700)
            bridge = root / "codex_bridge.py"
            bridge.write_text("print('{}')\n", encoding="utf-8")
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            command = _live_bridge_command(bridge, executable, home)
            permit = self._permit(command)
            binding = adapter_module._derive_attempt_binding_from_permit(permit)
            adapter = CommandAdapter(command, allowed_environment=frozenset(), max_stdout_bytes=4096, max_stderr_bytes=4096, sandboxed=True)
            real_persist = adapter_module.persist_egress_receipt_v2

            def persist(*args: object, **kwargs: object):
                events.append("persist")
                return real_persist(*args, **kwargs)

            with mock.patch.object(HostEgressGuard, "close", autospec=True, side_effect=close_then_fail), mock.patch(
                "tools.ghb_phase1b.adapter.persist_egress_receipt_v2", side_effect=persist
            ), mock.patch(
                "tools.ghb_phase1b.adapter.build_sandbox_argv", side_effect=lambda value, **_: tuple(value)
            ), mock.patch("tools.ghb_phase1b.adapter.assert_live_permit_active"):
                result = adapter._run_authorized(
                    AgentRequest("close", workspace, b"{}", 2, {}, attempt_binding=binding, evidence_root=evidence),
                    permit=permit,
                )
        self.assertTrue(result.invocation_started)
        self.assertEqual(events, ["close", "persist"])
        self.assertEqual(result.failure_code, "process_launch_failed")
        self.assertEqual(
            result.egress_receipt_path,
            evidence / "egress" / "guard-receipt-v2.json",
        )

    def test_receipt_persistence_failure_overrides_started_success_with_fixed_error(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            evidence = root / "evidence"
            evidence.mkdir(mode=0o700)
            bridge = root / "codex_bridge.py"
            bridge.write_text("print('{}')\n", encoding="utf-8")
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            command = _live_bridge_command(bridge, executable, home)
            permit = self._permit(command)
            binding = adapter_module._derive_attempt_binding_from_permit(permit)
            adapter = CommandAdapter(command, allowed_environment=frozenset(), max_stdout_bytes=4096, max_stderr_bytes=4096, sandboxed=True)
            with mock.patch(
                "tools.ghb_phase1b.adapter.persist_egress_receipt_v2",
                side_effect=EgressReceiptError("secret filesystem path"),
            ), mock.patch(
                "tools.ghb_phase1b.adapter.build_sandbox_argv", side_effect=lambda value, **_: tuple(value)
            ), mock.patch("tools.ghb_phase1b.adapter.assert_live_permit_active"):
                result = adapter._run_authorized(
                    AgentRequest("persist-fail", workspace, b"{}", 2, {}, attempt_binding=binding, evidence_root=evidence),
                    permit=permit,
                )
        self.assertTrue(result.invocation_started)
        self.assertEqual(result.failure_domain, "infra")
        self.assertEqual(result.failure_stage, "launch")
        self.assertEqual(result.failure_code, "receipt_persistence_failed")
        self.assertFalse(result.failure_retryable)
        self.assertEqual(result.stderr, b"receipt persistence failed")
        self.assertNotIn(b"secret", result.stderr)
        self.assertIsNone(result.egress_receipt_path)
        self.assertIsNone(result.egress_receipt)

    def test_public_raw_live_fails_even_with_perfect_binding_before_guard_or_launch(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bridge = root / "codex_bridge.py"
            bridge.write_text("raise SystemExit(99)\n", encoding="utf-8")
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            command = _live_bridge_command(bridge, executable, home)
            for sandboxed in (False, True):
                adapter = CommandAdapter(
                    command,
                    allowed_environment=frozenset(),
                    max_stdout_bytes=4096,
                    max_stderr_bytes=4096,
                    sandboxed=sandboxed,
                )
                with self.subTest(sandboxed=sandboxed), mock.patch(
                    "tools.ghb_phase1b.adapter.HostEgressGuard"
                ) as guard, mock.patch(
                    "tools.ghb_phase1b.adapter.subprocess.Popen",
                    side_effect=AssertionError("Popen reached"),
                ) as popen:
                    try:
                        result = adapter.run(
                            AgentRequest(
                                "public-raw-live",
                                root,
                                b"{}",
                                2,
                                {},
                                attempt_binding=_attempt_binding(),
                            )
                        )
                    except AssertionError as error:
                        launch_error = error
                    else:
                        launch_error = None
                self.assertIsNone(launch_error)
                self.assertEqual(result.failure_domain, "infra")
                self.assertEqual(result.failure_code, "egress_live_permit_required")
                self.assertFalse(result.invocation_started)
                guard.assert_not_called()
                popen.assert_not_called()

    def test_internal_authorized_live_requires_sandbox_before_guard_or_launch(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bridge = root / "codex_bridge.py"
            bridge.write_text("raise SystemExit(99)\n", encoding="utf-8")
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            command = _live_bridge_command(bridge, executable, home)
            permit = self._permit(command)
            binding = EgressAttemptBinding(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                authorization_id="user-approval-1",
                authorization_scope_digest="sha256:" + "4" * 64,
                single_use_nonce_digest=(
                    "sha256:" + hashlib.sha256(b"sensitive-nonce-value").hexdigest()
                ),
                boundary_digest=permit.boundary_digest,
                auth_route_contract_digest=str(_valid_auth_route()["self_digest"]),
            )
            adapter = CommandAdapter(
                command,
                allowed_environment=frozenset(),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
                sandboxed=False,
            )
            with mock.patch(
                "tools.ghb_phase1b.adapter.assert_live_permit_active"
            ), mock.patch(
                "tools.ghb_phase1b.adapter.HostEgressGuard"
            ) as guard, mock.patch(
                "tools.ghb_phase1b.adapter.subprocess.Popen"
            ) as popen, self.assertRaisesRegex(
                AdapterError, "^authorized live adapter requires the OS-level sandbox$"
            ):
                adapter._run_authorized(
                    AgentRequest(
                        "internal-unsandboxed",
                        root,
                        b"{}",
                        2,
                        {},
                        attempt_binding=binding,
                    ),
                    permit=permit,
                )
            guard.assert_not_called()
            popen.assert_not_called()

    def test_internal_authorized_live_rejects_route_drift_before_guard_or_launch(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bridge = root / "codex_bridge.py"
            bridge.write_text("raise SystemExit(99)\n", encoding="utf-8")
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            command = _live_bridge_command(bridge, executable, home)
            adapter = CommandAdapter(
                command,
                allowed_environment=frozenset(),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
                sandboxed=True,
            )
            permit = self._permit(command)
            expected_binding = EgressAttemptBinding(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                authorization_id="user-approval-1",
                authorization_scope_digest="sha256:" + "4" * 64,
                single_use_nonce_digest=(
                    "sha256:" + hashlib.sha256(b"sensitive-nonce-value").hexdigest()
                ),
                boundary_digest=permit.boundary_digest,
                auth_route_contract_digest=str(_valid_auth_route()["self_digest"]),
            )
            request = AgentRequest(
                "drifted-binding",
                root,
                b"{}",
                2,
                {},
                attempt_binding=_forged_binding(
                    expected_binding,
                    auth_route_contract_digest="sha256:" + "9" * 64,
                ),
            )
            with mock.patch(
                "tools.ghb_phase1b.adapter.HostEgressGuard"
            ) as guard, mock.patch(
                "tools.ghb_phase1b.adapter.subprocess.Popen"
            ) as popen, mock.patch(
                "tools.ghb_phase1b.adapter.assert_live_permit_active"
            ):
                result = adapter._run_authorized(
                    request,
                    permit=permit,
                )
        self.assertEqual(result.failure_domain, "infra")
        self.assertEqual(result.failure_code, "egress_attempt_binding_invalid")
        self.assertFalse(result.invocation_started)
        guard.assert_not_called()
        popen.assert_not_called()

    def test_internal_authorized_live_rejects_each_same_route_binding_drift(self) -> None:
        drifts = (
            (
                "experiment_generation",
                "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
            ),
            ("authorization_id", "different-approval"),
            ("authorization_scope_digest", "sha256:" + "7" * 64),
            ("single_use_nonce_digest", "sha256:" + "8" * 64),
            ("boundary_digest", "sha256:" + "9" * 64),
        )
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bridge = root / "codex_bridge.py"
            bridge.write_text("raise SystemExit(99)\n", encoding="utf-8")
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            command = _live_bridge_command(bridge, executable, home)
            adapter = CommandAdapter(
                command,
                allowed_environment=frozenset(),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
                sandboxed=True,
            )
            permit = self._permit(command)
            expected_binding = EgressAttemptBinding(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                authorization_id="user-approval-1",
                authorization_scope_digest="sha256:" + "4" * 64,
                single_use_nonce_digest=(
                    "sha256:" + hashlib.sha256(b"sensitive-nonce-value").hexdigest()
                ),
                boundary_digest=permit.boundary_digest,
                auth_route_contract_digest=str(_valid_auth_route()["self_digest"]),
            )
            for field, replacement in drifts:
                with self.subTest(field=field), mock.patch(
                    "tools.ghb_phase1b.adapter.HostEgressGuard"
                ) as guard, mock.patch(
                    "tools.ghb_phase1b.adapter.subprocess.Popen"
                ) as popen, mock.patch(
                    "tools.ghb_phase1b.adapter.assert_live_permit_active"
                ):
                    result = adapter._run_authorized(
                        AgentRequest(
                            f"drift-{field}",
                            root,
                            b"{}",
                            2,
                            {},
                            attempt_binding=_forged_binding(
                                expected_binding,
                                **{field: replacement},
                            ),
                        ),
                        permit=permit,
                    )
                self.assertEqual(result.failure_code, "egress_attempt_binding_invalid")
                self.assertFalse(result.invocation_started)
                guard.assert_not_called()
                popen.assert_not_called()

    def test_internal_authorized_live_requires_exact_valid_active_permit(self) -> None:
        class PermitSubclass(LiveRunPermit):
            pass

        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bridge = root / "codex_bridge.py"
            bridge.write_text("raise SystemExit(99)\n", encoding="utf-8")
            home = root / "home"
            home.mkdir()
            executable = root / "codex"
            executable.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            command = _live_bridge_command(bridge, executable, home)
            adapter = CommandAdapter(
                command,
                allowed_environment=frozenset(),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
                sandboxed=True,
            )
            request = AgentRequest(
                "permit-gate", root, b"{}", 2, {}, attempt_binding=_attempt_binding()
            )
            invalid_permits = (None, object(), object.__new__(PermitSubclass))
            for permit in invalid_permits:
                with self.subTest(permit_type=type(permit).__name__), mock.patch(
                    "tools.ghb_phase1b.adapter.HostEgressGuard"
                ) as guard, mock.patch(
                    "tools.ghb_phase1b.adapter.subprocess.Popen"
                ) as popen, self.assertRaisesRegex(
                    AdapterError, "^a sealed LiveRunPermit is required$"
                ):
                    adapter._run_authorized(request, permit=permit)  # type: ignore[arg-type]
                guard.assert_not_called()
                popen.assert_not_called()

            permit = self._permit(command)
            with mock.patch(
                "tools.ghb_phase1b.adapter.assert_live_permit_active",
                side_effect=RuntimeError("expired"),
            ), mock.patch(
                "tools.ghb_phase1b.adapter.HostEgressGuard"
            ) as guard, mock.patch(
                "tools.ghb_phase1b.adapter.subprocess.Popen"
            ) as popen, self.assertRaisesRegex(
                AdapterError, "^live permit is not active$"
            ):
                adapter._run_authorized(request, permit=permit)
            guard.assert_not_called()
            popen.assert_not_called()

    def test_public_run_rejects_removed_expected_binding_keyword_without_launch(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            adapter = CommandAdapter(
                ("/usr/bin/true",),
                allowed_environment=frozenset(),
                max_stdout_bytes=32,
                max_stderr_bytes=32,
            )
            with mock.patch(
                "tools.ghb_phase1b.adapter.subprocess.Popen"
            ) as popen:
                try:
                    adapter.run(
                        AgentRequest("removed-keyword", root / "missing", b"{}", 1, {}),
                        expected_attempt_binding=None,
                    )
                except Exception as error:
                    observed_error = error
                else:  # pragma: no cover - the old keyword must be rejected
                    observed_error = None
            self.assertIs(type(observed_error), TypeError)
            popen.assert_not_called()

    def test_permit_binding_helper_derives_all_six_fields(self) -> None:
        permit = self._permit(("/usr/bin/true",))
        binding = adapter_module._derive_attempt_binding_from_permit(permit)
        self.assertEqual(
            binding,
            EgressAttemptBinding(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
                authorization_id="user-approval-1",
                authorization_scope_digest="sha256:" + "4" * 64,
                single_use_nonce_digest=(
                    "sha256:" + hashlib.sha256(b"sensitive-nonce-value").hexdigest()
                ),
                boundary_digest=permit.boundary_digest,
                auth_route_contract_digest=str(_valid_auth_route()["self_digest"]),
            ),
        )

    def test_live_public_and_authorized_run_reject_request_subclass_without_callbacks(self) -> None:
        callbacks: list[str] = []

        class BehaviorRequest(AgentRequest):
            def __getattribute__(self, name: str) -> object:
                if name not in {"__class__", "__dict__"}:
                    callbacks.append(name)
                return super().__getattribute__(name)

        raw_request = BehaviorRequest("subclass", Path.cwd(), b"{}", 1, {})
        callbacks.clear()
        raw_live = CommandAdapter(
            (sys.executable, "/tmp/codex_bridge.py"),
            allowed_environment=frozenset(),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
            sandboxed=False,
        )
        with mock.patch("tools.ghb_phase1b.adapter.HostEgressGuard") as guard, mock.patch(
            "tools.ghb_phase1b.adapter.subprocess.Popen"
        ) as popen:
            raw_result = raw_live.run(raw_request)
        self.assertEqual(raw_result.failure_code, "egress_live_permit_required")
        self.assertEqual(callbacks, [])
        guard.assert_not_called()
        popen.assert_not_called()

        delegate = CommandAdapter(
            ("/usr/bin/true",),
            allowed_environment=frozenset(),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
            sandboxed=True,
        )
        authorized = AuthorizedCommandAdapter(delegate, self._permit(delegate.argv))
        callbacks.clear()
        with mock.patch("tools.ghb_phase1b.adapter.HostEgressGuard") as guard, mock.patch(
            "tools.ghb_phase1b.adapter.subprocess.Popen"
        ) as popen, self.assertRaisesRegex(
            AdapterError, "^adapter request must be an exact AgentRequest$"
        ):
            authorized.run(raw_request)
        self.assertEqual(callbacks, [])
        guard.assert_not_called()
        popen.assert_not_called()

    def test_authorized_run_rejects_non_exact_request_fields_before_boundary_or_delegate(self) -> None:
        callbacks: list[str] = []

        class BehaviorPath(type(Path())):
            def is_dir(self) -> bool:
                callbacks.append("path")
                return super().is_dir()

        class BehaviorEnvironment(dict[str, str]):
            def items(self):  # type: ignore[override]
                callbacks.append("environment")
                return super().items()

        class StringValue(str):
            pass

        class BytesValue(bytes):
            pass

        root = Path.cwd()
        invalid_requests = (
            AgentRequest(StringValue("trial"), root, b"{}", 1, {}),
            AgentRequest("trial", BehaviorPath(root), b"{}", 1, {}),
            AgentRequest("trial", root, BytesValue(b"{}"), 1, {}),
            AgentRequest("trial", root, b"{}", True, {}),
            AgentRequest("trial", root, b"{}", 1, BehaviorEnvironment()),
            AgentRequest("trial", root, b"{}", 1, {StringValue("KEY"): "value"}),
        )
        delegate = CommandAdapter(
            ("/usr/bin/true",),
            allowed_environment=frozenset(),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
            sandboxed=True,
        )
        authorized = AuthorizedCommandAdapter(delegate, self._permit(delegate.argv))
        for request in invalid_requests:
            with self.subTest(field_types=tuple(type(value).__name__ for value in (
                request.trial_id,
                request.workspace,
                request.prompt,
                request.timeout_seconds,
                request.environment,
            ))):
                callbacks.clear()
                with mock.patch.object(CommandAdapter, "run", autospec=True) as run:
                    with self.assertRaisesRegex(
                        AdapterError, "^agent request fields are invalid$"
                    ):
                        authorized.run(request)
                run.assert_not_called()
                self.assertEqual(callbacks, [])

    def test_authorized_adapter_derives_attempt_binding_from_sealed_permit(self) -> None:
        argv = ("/usr/bin/true",)
        delegate = CommandAdapter(
            argv,
            allowed_environment=frozenset(),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
            sandboxed=True,
        )
        permit = self._permit(argv)
        adapter = AuthorizedCommandAdapter(delegate, permit)
        object.__setattr__(
            adapter,
            "_execution_state",
            adapter_module._LiveExecutionState(
                armed=True,
                phase="canary",
                max_calls=1,
                source_root=Path.cwd(),
                evidence_root=Path.cwd(),
                evidence_root_identity=(Path.cwd().stat().st_dev, Path.cwd().stat().st_ino),
            ),
        )
        expected = EgressAttemptBinding(
            experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e3",
            authorization_id="user-approval-1",
            authorization_scope_digest="sha256:" + "4" * 64,
            single_use_nonce_digest=(
                "sha256:" + hashlib.sha256(b"sensitive-nonce-value").hexdigest()
            ),
            boundary_digest=permit.boundary_digest,
            auth_route_contract_digest=str(_valid_auth_route()["self_digest"]),
        )
        with tempfile.TemporaryDirectory() as raw, mock.patch(
            "tools.ghb_phase1b.adapter.assert_live_permit_active"
            if hasattr(adapter_module, "assert_live_permit_active")
            else "tools.ghb_phase1b.live_boundary.assert_live_permit_active"
        ), mock.patch(
            "tools.ghb_phase1b.adapter.assert_benchmark_tree_unchanged"
        ), mock.patch(
            "tools.ghb_phase1b.adapter.stage_d_source_digest",
            return_value=permit.stage_d_source_digest,
        ), mock.patch(
            "tools.ghb_phase1b.adapter.digest_codex_binary",
            return_value="sha256:" + "6" * 64,
        ), mock.patch.object(
            CommandAdapter,
            "_run_authorized",
            autospec=True,
            return_value=AgentRun(0, False, b"", b"", 0, None, None),
        ) as run:
            adapter.run(AgentRequest("authorized", Path(raw), b"{}", 1, {}, evidence_root=Path.cwd()))
        delegated_request = run.call_args.args[1]
        self.assertIs(type(delegated_request), AgentRequest)
        self.assertEqual(delegated_request.attempt_binding, expected)
        self.assertIs(run.call_args.kwargs["permit"], permit)
        self.assertNotIn("sensitive-nonce-value", repr(delegated_request.attempt_binding))

    def test_authorized_run_rejects_evidence_root_inode_replacement(self) -> None:
        argv = ("/usr/bin/true",)
        delegate = CommandAdapter(argv, allowed_environment=frozenset(), max_stdout_bytes=32, max_stderr_bytes=32, sandboxed=True)
        permit = self._permit(argv)
        adapter = AuthorizedCommandAdapter(delegate, permit)
        with tempfile.TemporaryDirectory() as raw:
            base = Path(raw)
            evidence = base / "evidence"
            evidence.mkdir(mode=0o700)
            identity = (evidence.stat().st_dev, evidence.stat().st_ino)
            object.__setattr__(adapter, "_execution_state", adapter_module._LiveExecutionState(
                armed=True, phase="canary", max_calls=1, source_root=Path.cwd(),
                evidence_root=evidence, evidence_root_identity=identity,
            ))
            evidence.rename(base / "moved")
            evidence.mkdir(mode=0o700)
            with mock.patch.object(CommandAdapter, "_run_authorized", autospec=True) as run, self.assertRaisesRegex(
                AdapterError, "evidence root identity drifted"
            ):
                adapter.run(AgentRequest("drift", Path.cwd(), b"{}", 1, {}, evidence_root=evidence))
            run.assert_not_called()

    def test_sandboxed_live_run_without_complete_route_fails_before_process_start(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            bridge = root / "codex_bridge.py"
            bridge.write_text("raise SystemExit(99)\n", encoding="utf-8")
            adapter = CommandAdapter(
                (sys.executable, str(bridge)),
                allowed_environment=frozenset(),
                max_stdout_bytes=4096,
                max_stderr_bytes=4096,
                sandboxed=True,
            )
            with mock.patch("tools.ghb_phase1b.adapter.subprocess.Popen") as popen:
                result = adapter.run(AgentRequest("missing-route", root, b"{}", 2, {}))
        self.assertIsNone(result.return_code)
        self.assertFalse(result.invocation_started)
        self.assertEqual(result.failure_domain, "infra")
        popen.assert_not_called()

    def test_live_sandbox_maps_bridge_without_mounting_repository_root(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "repo" / "tools" / "ghb_phase1b"
            runtime.mkdir(parents=True)
            bridge = runtime / "codex_bridge.py"
            bridge.write_text("# probe", encoding="utf-8")
            home = root / "codex-home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_text("auth", encoding="utf-8")
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            executable = root / "codex"
            executable.write_text("#!/bin/sh\n", encoding="utf-8")
            executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            workspace = root / "workspace"
            workspace.mkdir()
            command = _live_bridge_command(bridge, executable, home)
            guard = HostEgressGuard(
                root / "guard.sock",
                auth_route_contract=_valid_auth_route(),
                attempt_binding=_attempt_binding(),
            )
            guard.start()
            try:
                sandboxed = build_sandbox_argv(
                    command,
                    workspace=workspace,
                    egress_guard=guard.binding(),
                )
            finally:
                guard.close()
        self.assertEqual(sandboxed[0], "/usr/bin/bwrap")
        self.assertIn("--unshare-all", sandboxed)
        self.assertIn("--unshare-net", sandboxed)
        self.assertNotIn("--share-net", sandboxed)
        self.assertIn("--cap-drop", sandboxed)
        self.assertIn("/workspace", sandboxed)
        self.assertIn("/opt/ghb-stage-d/tools/ghb_phase1b/codex_bridge.py", sandboxed)
        self.assertNotIn(str(root / "repo"), sandboxed)

    def test_non_live_sandbox_unshares_network_by_default(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            workspace = root / "workspace"
            workspace.mkdir()
            script = workspace / "probe.py"
            script.write_text("print('ok')\n", encoding="utf-8")
            sandboxed = build_sandbox_argv(
                (sys.executable, str(script)),
                workspace=workspace,
            )
        self.assertIn("--unshare-net", sandboxed)
        self.assertNotIn("--share-net", sandboxed)

    def test_live_sandbox_exposes_bound_node_bin_for_codex_shebang(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "repo" / "tools" / "ghb_phase1b"
            runtime.mkdir(parents=True)
            bridge = runtime / "codex_bridge.py"
            bridge.write_text("# probe", encoding="utf-8")
            home = root / "codex-home"
            home.mkdir()
            auth = home / "auth.json"
            auth.write_text("auth", encoding="utf-8")
            auth.chmod(stat.S_IRUSR | stat.S_IWUSR)
            node_root = root / "node"
            (node_root / "bin").mkdir(parents=True)
            (node_root / "bin" / "node").write_text("# node", encoding="utf-8")
            executable = node_root / "lib" / "codex.js"
            executable.parent.mkdir(parents=True)
            executable.write_text("#!/usr/bin/env node\n", encoding="utf-8")
            executable.chmod(stat.S_IRUSR | stat.S_IWUSR | stat.S_IXUSR)
            workspace = root / "workspace"
            workspace.mkdir()
            command = _live_bridge_command(bridge, executable, home)
            guard = HostEgressGuard(
                root / "guard.sock",
                auth_route_contract=_valid_auth_route(),
                attempt_binding=_attempt_binding(),
            )
            guard.start()
            try:
                sandboxed = build_sandbox_argv(
                    command,
                    workspace=workspace,
                    egress_guard=guard.binding(),
                )
            finally:
                guard.close()
        path_index = sandboxed.index("PATH")
        path_value = sandboxed[path_index + 1]
        self.assertIn(str(node_root / "bin"), path_value.split(":"))
        self.assertLess(
            path_value.split(":").index(str(node_root / "bin")),
            path_value.split(":").index("/usr/bin"),
        )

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

    def test_authorized_adapter_is_final_and_delegate_cannot_be_replaced(self) -> None:
        argv = ("/usr/bin/true",)
        delegate = CommandAdapter(
            argv,
            allowed_environment=frozenset(),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
            sandboxed=True,
        )
        adapter = AuthorizedCommandAdapter(delegate, self._permit(argv))
        with self.assertRaises(AdapterError):
            adapter._delegate = CommandAdapter(  # type: ignore[attr-defined]
                ("/usr/bin/false",),
                allowed_environment=frozenset(),
                max_stdout_bytes=32,
                max_stderr_bytes=32,
                sandboxed=True,
            )
        with self.assertRaises(TypeError):
            class EvilAuthorizedAdapter(AuthorizedCommandAdapter):
                pass

    def test_authorized_adapter_cannot_run_before_phase_start(self) -> None:
        argv = ("/usr/bin/true",)
        delegate = CommandAdapter(
            argv,
            allowed_environment=frozenset(),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
            sandboxed=True,
        )
        adapter = AuthorizedCommandAdapter(delegate, self._permit(argv))
        with tempfile.TemporaryDirectory() as raw:
            with self.assertRaises(AdapterError):
                adapter.run(AgentRequest("unarmed", Path(raw), b"{}", 1, {}))

    def test_authorized_execution_state_cannot_be_mutated_to_bypass_start(self) -> None:
        argv = ("/usr/bin/true",)
        delegate = CommandAdapter(
            argv,
            allowed_environment=frozenset(),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
            sandboxed=True,
        )
        adapter = AuthorizedCommandAdapter(delegate, self._permit(argv))
        with self.assertRaises(TypeError):
            adapter._execution_state["armed"] = True  # type: ignore[index]

    def test_authorized_adapter_rejects_unbound_environment_allowlist(self) -> None:
        argv = ("/usr/bin/true",)
        delegate = CommandAdapter(
            argv,
            allowed_environment=frozenset({"SECRET"}),
            max_stdout_bytes=32,
            max_stderr_bytes=32,
            sandboxed=True,
        )
        with self.assertRaises(AdapterError):
            AuthorizedCommandAdapter(delegate, self._permit(argv))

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

    def test_large_prompt_respects_deadline_when_child_does_not_read_stdin(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = root / "ignore-stdin.py"
            script.write_text("import time\ntime.sleep(5)\n", encoding="utf-8")
            adapter = CommandAdapter(
                (sys.executable, str(script)),
                allowed_environment=frozenset(),
                max_stdout_bytes=32,
                max_stderr_bytes=32,
            )
            started = time.monotonic()
            result = adapter.run(
                AgentRequest("t5", root, b"x" * (20 * 1024 * 1024), 0.1, {})
            )
            elapsed = time.monotonic() - started
        self.assertTrue(result.timed_out)
        self.assertEqual(result.failure_domain, "candidate")
        self.assertLess(elapsed, 1.5)

    def test_detached_setsid_descendant_cannot_write_after_adapter_returns(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = root / "detached.py"
            script.write_text(
                "import os, time\n"
                "pid = os.fork()\n"
                "if pid == 0:\n"
                "    os.setsid()\n"
                "    for fd in (0, 1, 2):\n"
                "        try: os.close(fd)\n"
                "        except OSError: pass\n"
                "    time.sleep(0.3)\n"
                "    open('escape-after-return', 'w').write('escaped')\n"
                "    os._exit(0)\n"
                "os._exit(0)\n",
                encoding="utf-8",
            )
            adapter = CommandAdapter(
                (sys.executable, str(script)),
                allowed_environment=frozenset(),
                max_stdout_bytes=32,
                max_stderr_bytes=32,
            )
            result = adapter.run(AgentRequest("t6", root, b"{}", 2, {}))
            time.sleep(0.6)
            escaped = root / "escape-after-return"
        self.assertEqual(result.return_code, 0)
        self.assertIsNone(result.failure_domain)
        self.assertFalse(escaped.exists())

    def test_timeout_also_cleans_detached_setsid_descendant(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            script = root / "detached-timeout.py"
            script.write_text(
                "import os, time\n"
                "pid = os.fork()\n"
                "if pid == 0:\n"
                "    os.setsid()\n"
                "    for fd in (0, 1, 2):\n"
                "        try: os.close(fd)\n"
                "        except OSError: pass\n"
                "    time.sleep(0.5)\n"
                "    open('escape-after-timeout', 'w').write('escaped')\n"
                "    os._exit(0)\n"
                "time.sleep(5)\n",
                encoding="utf-8",
            )
            adapter = CommandAdapter(
                (sys.executable, str(script)),
                allowed_environment=frozenset(),
                max_stdout_bytes=32,
                max_stderr_bytes=32,
            )
            result = adapter.run(AgentRequest("t7", root, b"{}", 0.1, {}))
            time.sleep(0.7)
            escaped = root / "escape-after-timeout"
        self.assertTrue(result.timed_out)
        self.assertEqual(result.failure_domain, "candidate")
        self.assertFalse(escaped.exists())

    def test_e4_adapter_uses_only_explicit_v3_builder_and_validator(self) -> None:
        digest = "sha256:" + "1" * 64
        route = _dormant_e4_route_contract()
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "evidence"
            generation_root.mkdir(mode=0o700)
            sealed = allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="adapter-run",
                call_index=1,
                trial_id="screen-slot-1",
            )
            workspace = sealed.root / "workspace"
            workspace.mkdir(mode=0o700)
            binding = EgressAttemptBindingV3(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                authorization_id="dormant-screen",
                authorization_scope_digest=digest,
                single_use_nonce_digest=digest,
                boundary_digest=digest,
                auth_route_contract_digest=str(route["self_digest"]),
                authorization_phase="screen",
                trial_id_digest=sealed.trial_id_digest,
                call_index=1,
                schedule_digest=digest,
                ledger_attempt_ordinal=7,
                evidence_root_digest=sealed.root_digest,
                reserved_generation_phase_ledger_digest="sha256:" + "7" * 64,
            )
            with mock.patch.object(
                adapter_module,
                "build_e4_guard_receipt_v3",
                create=True,
                wraps=build_e4_guard_receipt_v3,
            ) as current_builder, mock.patch.object(
                adapter_module,
                "validate_e4_egress_receipt_v3",
                create=True,
                wraps=validate_e4_egress_receipt_v3,
            ) as current_validator, mock.patch.object(
                adapter_module,
                "validate_egress_receipt_v2",
                side_effect=AssertionError("e4 adapter called legacy Receipt v2"),
            ) as legacy_validator, mock.patch.object(
                adapter_module.subprocess,
                "Popen",
                side_effect=AssertionError("dormant e4 adapter spawned a process"),
            ) as popen:
                result = run_e4_locked_adapter_v3(
                    AgentRequest(
                        "screen-slot-1", workspace, b"prompt", 1, {},
                        attempt_binding=binding, evidence_root=sealed.root,
                    ),
                    result=AgentRun(
                        0, False, b"ok", b"", 1, 1, None,
                        invocation_started=True,
                    ),
                    auth_route_contract=route,
                )
            self.assertEqual(current_builder.call_count, 1)
            self.assertEqual(current_validator.call_count, 1)
            self.assertEqual(legacy_validator.call_count, 0)
            self.assertEqual(popen.call_count, 0)
            self.assertIsNotNone(result.egress_receipt_path)
            receipt = json.loads(result.egress_receipt_path.read_text(encoding="utf-8"))
        self.assertEqual(receipt["schema_version"], 3)
        self.assertEqual(receipt["ledger_attempt_ordinal"], 7)
        self.assertEqual(receipt["evidence_root_digest"], sealed.root_digest)
        self.assertEqual(receipt["trial_id_digest"], sealed.trial_id_digest)

    def test_dormant_e4_adapter_rejects_behavior_bearing_result_without_callbacks(self) -> None:
        class BehaviorString(str):
            def __new__(cls, value: str):
                result = super().__new__(cls, value)
                result.callback_count = 0
                return result

            def __eq__(self, other: object) -> bool:
                self.callback_count += 1
                return super().__eq__(other)

        hostile = BehaviorString("provider")
        result = AgentRun(
            1, False, b"", b"", 1, None, hostile,
            "provider", "provider_failure", "sha256:" + "9" * 64, False,
            invocation_started=True,
        )
        digest = "sha256:" + "1" * 64
        route = _dormant_e4_route_contract()
        with tempfile.TemporaryDirectory() as raw:
            generation_root = Path(raw) / "evidence"
            generation_root.mkdir(mode=0o700)
            sealed = allocate_trial_evidence_root(
                generation_root=generation_root,
                authorization_phase="screen",
                run_id="behavior-result",
                call_index=1,
                trial_id="screen-slot-1",
            )
            workspace = sealed.root / "workspace"
            workspace.mkdir(mode=0o700)
            binding = EgressAttemptBindingV3(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                authorization_id="dormant-screen",
                authorization_scope_digest=digest,
                single_use_nonce_digest=digest,
                boundary_digest=digest,
                auth_route_contract_digest=str(route["self_digest"]),
                authorization_phase="screen",
                trial_id_digest=sealed.trial_id_digest,
                call_index=1,
                schedule_digest=digest,
                ledger_attempt_ordinal=7,
                evidence_root_digest=sealed.root_digest,
                reserved_generation_phase_ledger_digest="sha256:" + "7" * 64,
            )
            with self.assertRaises(AdapterError):
                _run_dormant_e4_locked_adapter(
                    AgentRequest(
                        "screen-slot-1", workspace, b"prompt", 1, {},
                        attempt_binding=binding, evidence_root=sealed.root,
                    ),
                    result=result,
                    auth_route_contract=route,
                )
        self.assertEqual(hostile.callback_count, 0)

    def test_real_e4_adapter_marks_once_as_final_pre_popen_and_counts_popen_error(self) -> None:
        route = _dormant_e4_route_contract()
        schedule_digest = "sha256:" + "4" * 64
        reserved_digest = "sha256:" + "5" * 64
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            permit = _e4_test_permit(
                root,
                authorization_record_digest="sha256:" + "6" * 64,
                schedule_digest=schedule_digest,
            )
            evidence_parent = root / "evidence"
            evidence_parent.mkdir(mode=0o700)
            sealed = allocate_trial_evidence_root(
                generation_root=evidence_parent,
                authorization_phase="canary",
                run_id="real-e4-adapter",
                call_index=1,
                trial_id="stage-d-transport-canary",
            )
            workspace = sealed.root / "workspace"
            workspace.mkdir(mode=0o700)
            binding = EgressAttemptBindingV3(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                authorization_id="e4-canary",
                authorization_scope_digest="sha256:" + "7" * 64,
                single_use_nonce_digest="sha256:" + "8" * 64,
                boundary_digest="sha256:" + "9" * 64,
                auth_route_contract_digest=str(route["self_digest"]),
                authorization_phase="canary",
                trial_id_digest=sealed.trial_id_digest,
                call_index=1,
                schedule_digest=schedule_digest,
                ledger_attempt_ordinal=1,
                evidence_root_digest=sealed.root_digest,
                reserved_generation_phase_ledger_digest=reserved_digest,
            )
            request = AgentRequest(
                "stage-d-transport-canary",
                workspace,
                b"prompt",
                1,
                {},
                attempt_binding=binding,
                evidence_root=sealed.root,
            )
            command = _live_bridge_command(
                Path("/repo/tools/ghb_phase1b/codex_bridge.py"),
                Path("/opt/codex"),
                Path("/opt/codex-home"),
            )
            adapter = CommandAdapter(
                command,
                allowed_environment=frozenset(),
                max_stdout_bytes=1024,
                max_stderr_bytes=1024,
                sandboxed=True,
            )
            events: list[str] = []

            class Runtime:
                @staticmethod
                def auth_route_contract():
                    return route

            class Guard:
                def __init__(self, *_args, **_kwargs):
                    events.append("guard-init")

                def start(self):
                    events.append("guard-start")

                @staticmethod
                def binding(*, proxy_port: int):
                    return {"proxy_port": proxy_port}

                def close(self):
                    events.append("guard-close")

                @staticmethod
                def receipt():
                    return build_e4_guard_receipt_v3(
                        auth_route_contract=route,
                        attempt_binding=binding,
                    )

            ledger = {
                "self_digest": reserved_digest,
                "permit_digest": permit._permit_digest,
                "schedule_digest": schedule_digest,
                "attempts": [
                    {
                        "attempt_ordinal": 1,
                        "state": "reserved",
                        "evidence_root_digest": sealed.root_digest,
                    }
                ],
            }

            def mark(**_kwargs):
                events.append("mark")
                return dict(ledger, self_digest="sha256:" + "a" * 64)

            def popen(*_args, **_kwargs):
                events.append("popen")
                raise OSError("popen failed")

            with mock.patch.object(
                adapter_module, "load_execution_ledger", return_value=ledger, create=True
            ), mock.patch.object(
                adapter_module, "validate_live_bridge_argv", return_value=Runtime()
            ), mock.patch.object(
                adapter_module, "build_sandbox_argv", side_effect=lambda command, **_kwargs: command
            ), mock.patch.object(
                adapter_module, "E4HostEgressGuard", Guard, create=True
            ), mock.patch.object(
                adapter_module, "mark_invocation_started", side_effect=mark, create=True
            ) as marked, mock.patch.object(
                adapter_module.subprocess, "Popen", side_effect=popen
            ) as spawned:
                result = adapter._run_e4_authorized(
                    request,
                    phase_permit=permit,
                    ledger_root=root,
                    auth_route_contract=route,
            )
            self.assertTrue(result.invocation_started)
            popen_index = events.index("popen")
            self.assertEqual(events[popen_index - 1 : popen_index + 1], ["mark", "popen"])
            self.assertEqual(marked.call_count, 1)
            self.assertEqual(spawned.call_count, 1)

    def test_real_e4_adapter_preflight_failure_never_marks_or_spawns(self) -> None:
        route = _dormant_e4_route_contract()
        schedule_digest = "sha256:" + "4" * 64
        reserved_digest = "sha256:" + "5" * 64
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            permit = _e4_test_permit(
                root,
                authorization_record_digest="sha256:" + "6" * 64,
                schedule_digest=schedule_digest,
            )
            evidence_parent = root / "evidence"
            evidence_parent.mkdir(mode=0o700)
            sealed = allocate_trial_evidence_root(
                generation_root=evidence_parent,
                authorization_phase="canary",
                run_id="real-e4-preflight",
                call_index=1,
                trial_id="stage-d-transport-canary",
            )
            workspace = sealed.root / "workspace"
            workspace.mkdir(mode=0o700)
            binding = EgressAttemptBindingV3(
                experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                authorization_id="e4-canary",
                authorization_scope_digest="sha256:" + "7" * 64,
                single_use_nonce_digest="sha256:" + "8" * 64,
                boundary_digest="sha256:" + "9" * 64,
                auth_route_contract_digest=str(route["self_digest"]),
                authorization_phase="canary",
                trial_id_digest=sealed.trial_id_digest,
                call_index=1,
                schedule_digest=schedule_digest,
                ledger_attempt_ordinal=1,
                evidence_root_digest=sealed.root_digest,
                reserved_generation_phase_ledger_digest=reserved_digest,
            )
            request = AgentRequest(
                "stage-d-transport-canary", workspace, b"prompt", 1, {},
                attempt_binding=binding, evidence_root=sealed.root,
            )
            adapter = CommandAdapter(
                _live_bridge_command(
                    Path("/repo/tools/ghb_phase1b/codex_bridge.py"),
                    Path("/opt/codex"),
                    Path("/opt/codex-home"),
                ),
                allowed_environment=frozenset(),
                max_stdout_bytes=1024,
                max_stderr_bytes=1024,
                sandboxed=True,
            )
            ledger = {
                "self_digest": reserved_digest,
                "permit_digest": permit._permit_digest,
                "schedule_digest": schedule_digest,
                "attempts": [{
                    "attempt_ordinal": 1,
                    "state": "reserved",
                    "evidence_root_digest": sealed.root_digest,
                }],
            }

            class Runtime:
                @staticmethod
                def auth_route_contract():
                    return route

            class Guard:
                def __init__(self, *_args, **_kwargs):
                    pass

                def start(self):
                    pass

                @staticmethod
                def binding(*, proxy_port: int):
                    return {"proxy_port": proxy_port}

                def close(self):
                    pass

                @staticmethod
                def receipt():
                    return build_e4_guard_receipt_v3(
                        auth_route_contract=route,
                        attempt_binding=binding,
                    )

            with mock.patch.object(
                adapter_module, "load_execution_ledger", return_value=ledger, create=True
            ), mock.patch.object(
                adapter_module, "validate_live_bridge_argv", return_value=Runtime()
            ), mock.patch.object(
                adapter_module, "E4HostEgressGuard", Guard, create=True
            ), mock.patch.object(
                adapter_module, "build_sandbox_argv", side_effect=SandboxError("preflight")
            ), mock.patch.object(
                adapter_module, "mark_invocation_started", create=True
            ) as marked, mock.patch.object(
                adapter_module.subprocess, "Popen"
            ) as spawned:
                result = adapter._run_e4_authorized(
                    request,
                    phase_permit=permit,
                    ledger_root=root,
                    auth_route_contract=route,
                )
            marked.assert_not_called()
            spawned.assert_not_called()
            self.assertFalse(result.invocation_started)
            self.assertEqual(
                result.egress_receipt_path,
                sealed.root / "egress" / "guard-receipt-v3.json",
            )
            receipt = json.loads(
                result.egress_receipt_path.read_text(encoding="utf-8")
            )
            self.assertEqual(
                receipt["reserved_generation_phase_ledger_digest"],
                reserved_digest,
            )
            self.assertTrue(all(value == 0 for value in receipt["counters"].values()))

    def test_real_e4_adapter_early_premark_failures_persist_zero_receipt(self) -> None:
        route = _dormant_e4_route_contract()
        for label in ("bridge-validation", "guard-construction"):
            with self.subTest(label=label), tempfile.TemporaryDirectory() as raw:
                root = Path(raw)
                schedule_digest = "sha256:" + "4" * 64
                reserved_digest = "sha256:" + "5" * 64
                permit = _e4_test_permit(
                    root,
                    authorization_record_digest="sha256:" + "6" * 64,
                    schedule_digest=schedule_digest,
                )
                evidence_parent = root / "evidence"
                evidence_parent.mkdir(mode=0o700)
                sealed = allocate_trial_evidence_root(
                    generation_root=evidence_parent,
                    authorization_phase="canary",
                    run_id=f"early-{label}",
                    call_index=1,
                    trial_id="stage-d-transport-canary",
                )
                workspace = sealed.root / "workspace"
                workspace.mkdir(mode=0o700)
                binding = EgressAttemptBindingV3(
                    experiment_generation="ghb-stage-d-g10-gpt-5p6-sol-high-e4",
                    authorization_id="e4-canary",
                    authorization_scope_digest="sha256:" + "7" * 64,
                    single_use_nonce_digest="sha256:" + "8" * 64,
                    boundary_digest="sha256:" + "9" * 64,
                    auth_route_contract_digest=str(route["self_digest"]),
                    authorization_phase="canary",
                    trial_id_digest=sealed.trial_id_digest,
                    call_index=1,
                    schedule_digest=schedule_digest,
                    ledger_attempt_ordinal=1,
                    evidence_root_digest=sealed.root_digest,
                    reserved_generation_phase_ledger_digest=reserved_digest,
                )
                request = AgentRequest(
                    "stage-d-transport-canary",
                    workspace,
                    b"prompt",
                    1,
                    {},
                    attempt_binding=binding,
                    evidence_root=sealed.root,
                )
                adapter = CommandAdapter(
                    _live_bridge_command(
                        Path("/repo/tools/ghb_phase1b/codex_bridge.py"),
                        Path("/opt/codex"),
                        Path("/opt/codex-home"),
                    ),
                    allowed_environment=frozenset(),
                    max_stdout_bytes=1024,
                    max_stderr_bytes=1024,
                    sandboxed=True,
                )
                ledger = {
                    "self_digest": reserved_digest,
                    "permit_digest": permit._permit_digest,
                    "schedule_digest": schedule_digest,
                    "attempts": [{
                        "attempt_ordinal": 1,
                        "state": "reserved",
                        "evidence_root_digest": sealed.root_digest,
                    }],
                }

                class Runtime:
                    @staticmethod
                    def auth_route_contract():
                        return route

                def validate_bridge(*_args, **_kwargs):
                    if label == "bridge-validation":
                        raise adapter_module.BridgeError("bridge invalid")
                    return Runtime()

                def construct_guard(*_args, **_kwargs):
                    raise EgressGuardError("guard unavailable")

                with (
                    mock.patch.object(
                        adapter_module,
                        "load_execution_ledger",
                        return_value=ledger,
                    ),
                    mock.patch.object(
                        adapter_module,
                        "validate_live_bridge_argv",
                        side_effect=validate_bridge,
                    ),
                    mock.patch.object(
                        adapter_module,
                        "E4HostEgressGuard",
                        side_effect=construct_guard,
                    ) as guard,
                    mock.patch.object(adapter_module, "build_sandbox_argv") as sandbox,
                    mock.patch.object(
                        adapter_module, "mark_invocation_started"
                    ) as marked,
                    mock.patch.object(adapter_module.subprocess, "Popen") as spawned,
                ):
                    result = adapter._run_e4_authorized(
                        request,
                        phase_permit=permit,
                        ledger_root=root,
                        auth_route_contract=route,
                    )

                marked.assert_not_called()
                spawned.assert_not_called()
                sandbox.assert_not_called()
                self.assertEqual(guard.call_count, label == "guard-construction")
                self.assertFalse(result.invocation_started)
                self.assertEqual(
                    result.egress_receipt_path,
                    sealed.root / "egress" / "guard-receipt-v3.json",
                )
                receipt = json.loads(
                    result.egress_receipt_path.read_text(encoding="utf-8")
                )
                self.assertTrue(
                    all(value == 0 for value in receipt["counters"].values())
                )
                self.assertEqual(
                    receipt["reserved_generation_phase_ledger_digest"],
                    reserved_digest,
                )


if __name__ == "__main__":
    unittest.main()
