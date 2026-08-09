from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import subprocess
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b import (
    authority_deployment,
    authority_deployment_cli,
    completion_authority_service,
    generation_termination,
)
from tools.ghb_phase1b.authority_deployment import AuthorityDeploymentContract


def _contract() -> dict[str, object]:
    body: dict[str, object] = {
        "record_type": "stage-d-authority-deployment-contract-v1",
        "schema_version": 1,
        "authority_id": "ghb-completion-authority-v1",
        "algorithm": "external-hmac-sha256-v1",
        "socket_path": "/run/ghb-stage-d/completion-authority.sock",
        "ledger_path": "/var/lib/ghb-stage-d/completion-authority/ledger.jsonl",
        "key_id_path": "/etc/ghb-stage-d/completion-authority.key-id",
        "service_uid_path": "/etc/ghb-stage-d/completion-authority.service.uid",
        "service_gid_path": "/etc/ghb-stage-d/completion-authority.service.gid",
        "client_uid_path": "/etc/ghb-stage-d/completion-authority.client.uid",
        "client_gid_path": "/etc/ghb-stage-d/completion-authority.client.gid",
        "socket_gid_path": "/etc/ghb-stage-d/completion-authority.socket-gid",
        "service_uid": 2000,
        "service_gid": 2000,
        "client_uid": 1000,
        "client_gid": 1000,
        "socket_access_gid": 1000,
        "socket_mode": "0660",
        "key_id": "sha256:" + "a" * 64,
        "ledger_record_type": "ghb-authority-ledger-event-v1",
        "digest": "",
    }
    return AuthorityDeploymentContract.from_mapping(body).as_mapping()


class AuthorityDeploymentCliTests(unittest.TestCase):
    def _protocol_digest_command(self, *extra: str) -> tuple[int, str, str]:
        stdout = io.StringIO()
        stderr = io.StringIO()
        try:
            with redirect_stdout(stdout), redirect_stderr(stderr):
                result = authority_deployment_cli.main(
                    ["protocol-api-digest", *extra]
                )
        except SystemExit as error:
            self.fail(f"protocol-api-digest exited unexpectedly: {error.code}")
        return result, stdout.getvalue(), stderr.getvalue()

    def test_protocol_api_digest_is_canonical_deterministic_and_callback_free(self) -> None:
        blocked = AssertionError("protocol digest attempted an external operation")
        with mock.patch.object(
            authority_deployment_cli, "get_completion_authority", side_effect=blocked
        ), mock.patch.object(
            authority_deployment_cli,
            "verify_current_external_execution_anchor",
            side_effect=blocked,
        ), mock.patch.object(
            authority_deployment_cli, "run_authority_deployment_probe", side_effect=blocked
        ):
            first = self._protocol_digest_command()
            with tempfile.TemporaryDirectory() as raw, mock.patch.dict(
                os.environ,
                {"AUTHORITY_PROTOCOL_DIGEST": "caller-controlled", "HOME": raw},
            ):
                previous = Path.cwd()
                try:
                    os.chdir(raw)
                    second = self._protocol_digest_command()
                finally:
                    os.chdir(previous)

        self.assertEqual(first, second)
        self.assertEqual(first[0], 0)
        self.assertEqual(first[2], "")
        self.assertRegex(first[1], r"\Asha256:[0-9a-f]{64}\n\Z")

        surface_builder = getattr(
            authority_deployment, "_authority_protocol_api_surface_record", None
        )
        self.assertIsNotNone(surface_builder)
        surface = surface_builder()
        canonical = json.dumps(
            surface,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        independently_recomputed = "sha256:" + hashlib.sha256(canonical).hexdigest()
        self.assertEqual(first[1], independently_recomputed + "\n")

        def assert_exact_builtins(value: object) -> None:
            self.assertIn(type(value), {dict, list, str, int, bool, type(None)})
            if type(value) is dict:
                self.assertTrue(all(type(key) is str for key in value))
                for item in value.values():
                    assert_exact_builtins(item)
            elif type(value) is list:
                for item in value:
                    assert_exact_builtins(item)

        assert_exact_builtins(surface)

    def test_protocol_api_surface_digest_is_sensitive_to_every_contract_dimension(self) -> None:
        surface_builder = getattr(
            authority_deployment, "_authority_protocol_api_surface_record", None
        )
        self.assertIsNotNone(surface_builder)
        surface = surface_builder()

        def digest(value: dict[str, object]) -> str:
            payload = json.dumps(
                value,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
            return "sha256:" + hashlib.sha256(payload).hexdigest()

        expected = digest(surface)
        mutations = {}

        signature = copy.deepcopy(surface)
        signature["callables"][
            "build_authority_execution_state_candidate"
        ]["parameters"][0]["name"] = "changed_binding"
        mutations["signature"] = signature

        schema = copy.deepcopy(surface)
        schema["records"]["authority_execution_state"]["fields"].append(
            "unbound_field"
        )
        mutations["schema"] = schema

        version = copy.deepcopy(surface)
        version["records"]["authority_execution_state"]["schema_version"] = 2
        mutations["record_version"] = version

        transition = copy.deepcopy(surface)
        transition["transition_kinds"][0] = "changed_transition"
        mutations["transition"] = transition

        mode = copy.deepcopy(surface)
        mode["execution_state_modes"][0]["dormant_only"] = True
        mutations["execution_mode"] = mode

        for name, mutated in mutations.items():
            with self.subTest(name=name):
                self.assertNotEqual(digest(mutated), expected)

        baseline = authority_deployment.authority_protocol_api_digest()

        original_callable = authority_deployment.build_authority_execution_state_candidate

        def changed_signature(binding: object, extra: object = None) -> dict[str, object]:
            return {}

        changed_signature.__module__ = original_callable.__module__
        changed_signature.__qualname__ = original_callable.__qualname__
        with mock.patch.object(
            authority_deployment,
            "build_authority_execution_state_candidate",
            changed_signature,
        ):
            self.assertNotEqual(
                authority_deployment.authority_protocol_api_digest(), baseline
            )

        with mock.patch.object(
            authority_deployment,
            "_EXECUTION_STATE_FIELDS",
            authority_deployment._EXECUTION_STATE_FIELDS | {"unbound_field"},
        ):
            self.assertNotEqual(
                authority_deployment.authority_protocol_api_digest(), baseline
            )

        with mock.patch.object(
            authority_deployment,
            "_EXECUTION_STATE_RECORD_TYPE",
            "stage_d_authority_execution_state_v2",
        ):
            self.assertNotEqual(
                authority_deployment.authority_protocol_api_digest(), baseline
            )

        changed_transitions = authority_deployment._EXECUTION_TRANSITIONS | {
            "changed_transition"
        }
        with mock.patch.object(
            authority_deployment, "_EXECUTION_TRANSITIONS", changed_transitions
        ), mock.patch.object(
            completion_authority_service, "_TRANSITION_KINDS", changed_transitions
        ):
            self.assertNotEqual(
                authority_deployment.authority_protocol_api_digest(), baseline
            )
        with mock.patch.object(
            completion_authority_service,
            "_TRANSITION_KINDS",
            completion_authority_service._TRANSITION_KINDS | {"service_drift"},
        ), self.assertRaisesRegex(
            authority_deployment.AuthorityDeploymentError,
            "transition kinds drifted",
        ):
            authority_deployment.authority_protocol_api_digest()

    def test_protocol_api_digest_binds_owner_validator_code_and_exported_protocol(self) -> None:
        baseline = authority_deployment.authority_protocol_api_digest()

        original_validator = completion_authority_service._validate_transition_core

        def changed_validator(
            value: object, *, forbidden_heads: frozenset[str]
        ) -> dict[str, object]:
            raise completion_authority_service.AuthorityProtocolError(
                "round-5 owner-validator semantic change"
            )

        changed_validator.__module__ = original_validator.__module__
        changed_validator.__qualname__ = original_validator.__qualname__
        changed_validator.__name__ = original_validator.__name__
        changed_validator.__annotations__ = original_validator.__annotations__.copy()

        original_protocol_method = (
            generation_termination.CompletionAuthority.execution_anchor_commit
        )

        def changed_protocol_method(
            self: object,
            prepare_token: str,
            final_candidate: object,
            unexpected: object = None,
        ) -> object:
            raise NotImplementedError

        changed_protocol_method.__module__ = original_protocol_method.__module__
        changed_protocol_method.__qualname__ = original_protocol_method.__qualname__
        changed_protocol_method.__name__ = original_protocol_method.__name__

        for name, target, attribute, replacement in (
            (
                "owner_validator_code",
                completion_authority_service,
                "_validate_transition_core",
                changed_validator,
            ),
            (
                "exported_protocol_signature",
                generation_termination.CompletionAuthority,
                "execution_anchor_commit",
                changed_protocol_method,
            ),
        ):
            with self.subTest(name=name), mock.patch.object(
                target, attribute, replacement
            ):
                try:
                    changed = authority_deployment.authority_protocol_api_digest()
                except authority_deployment.AuthorityDeploymentError:
                    continue
                self.assertNotEqual(changed, baseline)

    def test_direct_protocol_digest_ignores_ambient_regular_tools_package(self) -> None:
        repository_root = Path(__file__).resolve().parents[3]
        command = repository_root / "tools/ghb_phase1b/authority_deployment_cli.py"
        expected = authority_deployment.authority_protocol_api_digest() + "\n"

        with tempfile.TemporaryDirectory() as raw:
            ambient_root = Path(raw)
            ambient_package = ambient_root / "tools"
            ambient_phase = ambient_package / "ghb_phase1b"
            ambient_phase.mkdir(parents=True)
            marker = ambient_root / "ambient-tools-imported"
            ambient_package.joinpath("__init__.py").write_text(
                "from pathlib import Path\n"
                f"Path({str(marker)!r}).write_text('loaded', encoding='utf-8')\n",
                encoding="utf-8",
            )
            ambient_phase.joinpath("__init__.py").write_text("", encoding="utf-8")
            ambient_phase.joinpath("authority_deployment.py").write_text(
                "class AuthorityDeploymentContract: pass\n"
                "class AuthorityDeploymentError(ValueError): pass\n"
                "attach_external_attestation = lambda *a, **k: None\n"
                "merge_operator_observation = lambda *a, **k: None\n"
                "run_authority_deployment_probe = lambda *a, **k: None\n"
                "verify_current_external_execution_anchor = lambda *a, **k: None\n"
                "authority_protocol_api_digest = lambda: 'sha256:' + 'f' * 64\n",
                encoding="utf-8",
            )
            ambient_phase.joinpath("generation_termination.py").write_text(
                "class ExternalCompletionAuthority: pass\n"
                "get_completion_authority = lambda: None\n",
                encoding="utf-8",
            )
            environment = os.environ.copy()
            environment["PYTHONPATH"] = str(ambient_root)
            completed = subprocess.run(
                ["python3", str(command), "protocol-api-digest"],
                cwd=ambient_root,
                env=environment,
                text=True,
                capture_output=True,
                check=False,
            )

            self.assertEqual(completed.returncode, 0, completed.stderr)
            self.assertEqual(completed.stdout, expected)
            self.assertEqual(completed.stderr, "")
            self.assertFalse(marker.exists(), "ambient tools package was imported")

            with mock.patch.object(
                completion_authority_service,
                "__file__",
                str(ambient_phase / "completion_authority_service.py"),
            ), self.assertRaisesRegex(
                authority_deployment.AuthorityDeploymentError,
                "canonical checkout",
            ):
                authority_deployment.authority_protocol_api_digest()

    def test_protocol_api_digest_rejects_all_extra_arguments(self) -> None:
        for extra in ("unexpected", "--help", "-h", "--", "--help=anything"):
            with self.subTest(extra=extra):
                stdout = io.StringIO()
                stderr = io.StringIO()
                with redirect_stdout(stdout), redirect_stderr(stderr), self.assertRaises(
                    SystemExit
                ) as raised:
                    authority_deployment_cli.main(["protocol-api-digest", extra])
                self.assertNotEqual(raised.exception.code, 0)
                self.assertEqual(stdout.getvalue(), "")
                self.assertNotEqual(stderr.getvalue(), "")

        digest_api = getattr(authority_deployment, "authority_protocol_api_digest", None)
        self.assertIsNotNone(digest_api)
        with self.assertRaises(TypeError):
            digest_api({})

    def test_all_three_execution_anchor_operator_subcommands_are_explicit(self) -> None:
        for command in (
            "execution-anchor-current", "execution-anchor-prepare", "execution-anchor-commit"
        ):
            with self.subTest(command=command), self.assertRaises(SystemExit) as raised:
                authority_deployment_cli.main([command, "--help"])
            self.assertEqual(raised.exception.code, 0)

    def test_execution_anchor_subcommands_use_fixed_production_operations(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            binding_path = root / "binding.json"
            output_path = root / "output.json"
            binding_path.write_text(json.dumps({"closed": True}), encoding="utf-8")
            with mock.patch.object(
                authority_deployment_cli, "verify_current_external_execution_anchor",
                return_value={"publication_status": "committed"},
            ) as current:
                result = authority_deployment_cli.main(
                    ["execution-anchor-current", "--lock-root", str(root),
                     "--ledger-root", str(root), "--binding", str(binding_path),
                     "--output", str(output_path)]
                )
            self.assertEqual(result, 0)
            current.assert_called_once_with(
                lock_root=root, ledger_root=root, expected_binding={"closed": True}
            )

    def test_cli_passes_bounded_raw_fact_root_to_probe(self) -> None:
        with tempfile.TemporaryDirectory() as root:
            root_path = Path(root)
            contract_path = root_path / "contract.json"
            output_path = root_path / "evidence.json"
            raw_fact_root = root_path / "raw-facts"
            contract_path.write_text(
                json.dumps(_contract(), sort_keys=True), encoding="utf-8"
            )
            with mock.patch.object(
                authority_deployment_cli,
                "run_authority_deployment_probe",
                return_value={"status": "blocked"},
            ) as probe:
                result = authority_deployment_cli.main(
                    [
                        "--contract", str(contract_path),
                        "--output", str(output_path),
                        "--raw-fact-root", str(raw_fact_root),
                    ]
                )
            self.assertEqual(result, 0)
            probe.assert_called_once_with(
                mock.ANY,
                raw_fact_root=raw_fact_root,
            )
            self.assertEqual(json.loads(output_path.read_text()), {"status": "blocked"})


if __name__ == "__main__":
    unittest.main()
