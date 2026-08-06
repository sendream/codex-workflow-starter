#!/usr/bin/env python3

import contextlib
import copy
import dataclasses
import os
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


HERE = Path(__file__).resolve().parent
VERIFIER_PATH = HERE / "20260806-ghb-stage-d-e2-private-state-verifier.py"


def load_module(name: str, path: Path):
    spec = spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise AssertionError(f"cannot load {path}")
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verifier = load_module("stage_d_private_state_verifier", VERIFIER_PATH)

RUNTIME_COMMIT = "bd619065577d2d4d5c6d6fb2b0d54161f9146d50"
SOURCE_ROOT = f"/opt/ghb-stage-d/live-source/{RUNTIME_COMMIT}"
SOURCE_DIGEST = "sha256:23831d1dfb89162d10538e7f759483f362e61b8e7a5bb17a3204b72342ee472a"
DEPLOYMENT_RECORD_DIGEST = "sha256:db9ba06a55591388676a454fc9b69ff79b4dd241076e3dadcab12044406fbbf8"
BINDING_SET_DIGEST = "sha256:df5c5551c27fdadc0f3a238aabe17329a7675f78502ed1f6250f3a982e4c464f"
EXACT_ARGV_DIGEST = "sha256:5a7787e60e04f4faf0a66c675688a1dd7cb891e0f02c9da867496e2f13bcb67e"
CODEX_BINARY_DIGEST = "sha256:134063e133f0b4244fa3b251acf973d4fe4b4aeeacbdc135211bf480f59f1477"
CODEX_HOME_DIGEST = "sha256:308743407637367f2ab004187ccd59f1b2c5ea759370448d7807d11e919a2e23"
OUTER_EXECUTABLE_DIGEST = "sha256:1643dacd9feaedc58f3cc581e4d22577dfe25c09b10282936186ccf0f2e61118"
CONFIGURATION_CONTRACT_DIGEST = "sha256:e592e555b3fa8906cec2c5b7c14a4f4e7c79e04114009b602efcdf1f96e59733"
MATERIALS_PREVIEW_DIGEST = "sha256:d38a68d774484c76b3e22b9285a6559357f98ea33c6e8aa5f30e3de1f4a5ca0c"
PROVIDER_HOME = "/var/lib/ghb-stage-d/adapter-home/ghb-stage-d-g10-gpt-5p6-sol-high-e2-bd619065"
TERMINATION_ROOT = "/var/lib/ghb-stage-d/client-state/997/termination"
REPLAY_ROOT = "/var/lib/ghb-stage-d/replay/997"
CANARY_PARENT = "/var/lib/ghb-stage-d/canary-runs/997"
REPLAY_REGISTRY_PATH = f"{REPLAY_ROOT}/ghb-stage-d-g10-gpt-5p6-sol-high-e2-bd619065-20260806T071045Z.used"
CANARY_ROOT = f"{CANARY_PARENT}/ghb-stage-d-g10-gpt-5p6-sol-high-e2-bd619065-20260806T071045Z"


@contextlib.contextmanager
def fd_containing(data: bytes):
    read_fd, write_fd = os.pipe()
    try:
        os.write(write_fd, data)
    finally:
        os.close(write_fd)
    try:
        yield read_fd
    finally:
        os.close(read_fd)


def valid_input_binding() -> dict[str, object]:
    return {
        "record_type": "stage-d-private-deployment-input-binding-v1",
        "run_id": "synthetic-run-001",
        "started_at_utc": "2026-08-06T12:34:56Z",
        "review_record_digest": f"sha256:{'1' * 64}",
        "runner_digest": f"sha256:{'2' * 64}",
        "verifier_digest": f"sha256:{'3' * 64}",
        "deployment_record_digest": DEPLOYMENT_RECORD_DIGEST,
        "deployment_record_path": "/synthetic/deployment-record.json",
        "source_root": SOURCE_ROOT,
        "runtime_commit": RUNTIME_COMMIT,
        "source_digest": SOURCE_DIGEST,
        "binding_set_digest": BINDING_SET_DIGEST,
        "exact_argv_digest": EXACT_ARGV_DIGEST,
        "parent_netns_inode": 4026533000,
        "expected_uid": 997,
        "expected_gid": 988,
        "expected_environment": {
            "LC_ALL": "C.UTF-8",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": SOURCE_ROOT,
        },
    }


def valid_deployment_record() -> dict[str, object]:
    codex_path = (
        "/opt/ghb-stage-d/codex-runtime/node-v22.22.2-codex-0.146.0/"
        "lib/node_modules/@openai/codex/bin/codex.js"
    )
    return {
        "record_type": "stage-d-e2-live-client-runtime-deployment-v1",
        "schema_version": 1,
        "status": "prepared-not-authorized",
        "observed_at_utc": "2026-08-06T07:10:45Z",
        "generation": "ghb-stage-d-g10-gpt-5p6-sol-high-e2",
        "runbook": "docs/evidence/20260806-ghb-stage-d-e2-live-client-runtime-runbook.md",
        "client_identity": {"uid": 997, "gid": 988, "supplementary_groups": []},
        "source": {
            "runtime_commit": RUNTIME_COMMIT,
            "stage_d_source_digest": SOURCE_DIGEST,
            "path": SOURCE_ROOT,
            "uid": 0,
            "gid": 0,
            "mode": "0555",
            "recursive_write_bits": "none",
            "git_head": RUNTIME_COMMIT,
            "git_status": "clean",
            "git_remote_count": 0,
        },
        "runtime": {
            "node": {
                "path": "/opt/ghb-stage-d/codex-runtime/node-v22.22.2-codex-0.146.0",
                "version": "v22.22.2",
                "uid": 0,
                "gid": 0,
                "mode": "0555",
                "recursive_write_bits": "none",
            },
            "outer_executable": {
                "path": "/usr/bin/python3.12",
                "digest": OUTER_EXECUTABLE_DIGEST,
                "uid": 0,
                "gid": 0,
                "mode": "0755",
                "link_count": 1,
                "file_type": "regular",
            },
            "codex_cli": {
                "path": codex_path,
                "version": "0.146.0",
                "digest": CODEX_BINARY_DIGEST,
                "uid": 0,
                "gid": 0,
                "mode": "0555",
                "link_count": 1,
                "file_type": "regular",
            },
        },
        "provider_home": {
            "path": PROVIDER_HOME,
            "uid": 997,
            "gid": 988,
            "mode": "0700",
            "allowed_files": ["auth.json"],
            "file_count": 1,
            "total_bytes": 4344,
            "digest": CODEX_HOME_DIGEST,
            "credential_content_in_record": False,
            "credential_content_emitted": False,
        },
        "exact_argv": [
            "/usr/bin/python3.12",
            f"{SOURCE_ROOT}/tools/ghb_phase1b/codex_bridge.py",
            "--codex-executable",
            codex_path,
            "--codex-home",
            PROVIDER_HOME,
            "--codex-binary-digest",
            CODEX_BINARY_DIGEST,
            "--codex-home-digest",
            CODEX_HOME_DIGEST,
            "--timeout-seconds",
            "120",
            "--model",
            "gpt-5.6-sol",
            "--reasoning-effort",
            "high",
        ],
        "exact_argv_digest": EXACT_ARGV_DIGEST,
        "exact_argv_digest_algorithm": "sha256(utf8(json.dumps(argv,ensure_ascii=false,separators=(',',':'))))",
        "exact_argv_validation": "pass-not-executed",
        "binding_set": {
            "codex_binary_digest": CODEX_BINARY_DIGEST,
            "codex_home_digest": CODEX_HOME_DIGEST,
            "configuration_contract_digest": CONFIGURATION_CONTRACT_DIGEST,
            "exact_argv_digest": EXACT_ARGV_DIGEST,
            "outer_executable_digest": OUTER_EXECUTABLE_DIGEST,
            "runtime_commit": RUNTIME_COMMIT,
            "stage_d_source_digest": SOURCE_DIGEST,
        },
        "binding_set_digest": BINDING_SET_DIGEST,
        "binding_set_digest_algorithm": "sha256(canonical-json(binding_set))",
        "host_runtime_validation": {
            "status": "pass",
            "materials_preview_digest": MATERIALS_PREVIEW_DIGEST,
            "materials_status": "prepared-not-authorized",
            "provider_calls": 0,
        },
        "state_roots": {
            "client_state_parent": {
                "path": "/var/lib/ghb-stage-d/client-state/997",
                "uid": 997,
                "gid": 988,
                "mode": "0700",
            },
            "termination_root": {"path": TERMINATION_ROOT, "uid": 997, "gid": 988, "mode": "0700"},
            "replay_root": {"path": REPLAY_ROOT, "uid": 997, "gid": 988, "mode": "0700"},
            "canary_parent": {"path": CANARY_PARENT, "uid": 997, "gid": 988, "mode": "0700"},
        },
        "future_single_use_paths": {
            "replay_registry_path": REPLAY_REGISTRY_PATH,
            "replay_registry_exists": False,
            "canary_root": CANARY_ROOT,
            "canary_root_exists": False,
        },
        "completion_authority_probe": {
            "status": "pass",
            "authority_root": TERMINATION_ROOT,
            "client_uid": 997,
            "client_gid": 988,
            "supplementary_groups": [],
            "provider_calls": 0,
        },
        "gate_state": {
            "permit_issued": False,
            "user_authorized": False,
            "provider_calls": 0,
            "canary": "blocked",
            "screen": "blocked",
            "formal": "blocked",
            "current_head_source_bound_review": "required",
            "fresh_authority_attestation": "required",
            "fresh_user_canary_approval": "required",
        },
    }


def nested_value(value: dict[str, object], path: tuple[str, ...]):
    current = value
    for component in path:
        current = current[component]
    return current


class CanonicalJsonTests(unittest.TestCase):
    def test_canonical_json_sorts_keys_and_preserves_utf8(self):
        self.assertEqual(
            verifier.canonical_json_bytes({"z": 1, "a": "中"}),
            b'{"a":"\xe4\xb8\xad","z":1}',
        )

    def test_sha256_digest_uses_prefixed_lowercase_hex(self):
        self.assertEqual(
            verifier.sha256_digest(b"abc"),
            "sha256:ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )


class ExactJsonFdTests(unittest.TestCase):
    def assert_json_invalid(self, data: bytes):
        with fd_containing(data) as read_fd:
            try:
                verifier.read_exact_json_fd(read_fd, maximum_bytes=max(len(data), 1))
            except Exception as error:
                self.assertIs(type(error), verifier.VerificationError)
                self.assertEqual(str(error), "json-invalid")
            else:
                self.fail("VerificationError('json-invalid') was not raised")

    def test_short_object_read_reaches_eof_and_parses(self):
        with fd_containing(b'{"ok":true}') as read_fd:
            self.assertEqual(
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64),
                {"ok": True},
            )

    def test_object_at_exact_size_limit_is_accepted(self):
        data = b'{"ok":true}'
        with fd_containing(data) as read_fd:
            self.assertEqual(
                verifier.read_exact_json_fd(read_fd, maximum_bytes=len(data)),
                {"ok": True},
            )

    def test_oversized_input_is_rejected(self):
        with fd_containing(b'{"a":123}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "input-too-large"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=8)

    def test_duplicate_json_key_is_rejected(self):
        with fd_containing(b'{"a":1,"a":2}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "duplicate-json-key"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_nested_duplicate_json_key_is_rejected(self):
        with fd_containing(b'{"outer":{"key":1,"key":2}}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "duplicate-json-key"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_trailing_json_value_is_rejected(self):
        with fd_containing(b'{"a":1}{"b":2}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "json-invalid"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_non_object_json_is_rejected(self):
        with fd_containing(b'["not", "an", "object"]') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "json-object-required"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_invalid_utf8_is_rejected(self):
        with fd_containing(b'{"a":"\xff"}') as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "json-invalid"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64)

    def test_non_finite_json_numbers_are_rejected(self):
        for token in (b"NaN", b"Infinity", b"-Infinity", b"1e9999"):
            with self.subTest(token=token):
                self.assert_json_invalid(b'{"value":' + token + b"}")

    def test_finite_json_float_is_accepted(self):
        with fd_containing(b'{"value":1.25}') as read_fd:
            self.assertEqual(
                verifier.read_exact_json_fd(read_fd, maximum_bytes=64),
                {"value": 1.25},
            )

    def test_huge_json_integer_value_error_is_normalized(self):
        self.assert_json_invalid(b'{"value":' + (b"9" * 5000) + b"}")

    def test_deep_json_recursion_error_is_normalized(self):
        depth = 10000
        self.assert_json_invalid(
            b'{"value":' + (b"[" * depth) + b"0" + (b"]" * depth) + b"}"
        )

    def test_non_positive_limit_is_rejected(self):
        with fd_containing(b"{}") as read_fd:
            with self.assertRaisesRegex(verifier.VerificationError, "maximum-bytes-invalid"):
                verifier.read_exact_json_fd(read_fd, maximum_bytes=0)


class InputBindingTests(unittest.TestCase):
    def test_valid_binding_is_normalized_into_a_frozen_value(self):
        binding = verifier.parse_input_binding(valid_input_binding())

        self.assertEqual(binding.run_id, "synthetic-run-001")
        self.assertEqual(binding.deployment_record_path, Path("/synthetic/deployment-record.json"))
        self.assertEqual(binding.source_root, Path(SOURCE_ROOT))
        self.assertEqual(
            binding.expected_environment,
            (
                ("LC_ALL", "C.UTF-8"),
                ("PYTHONDONTWRITEBYTECODE", "1"),
                ("PYTHONPATH", SOURCE_ROOT),
            ),
        )
        with self.assertRaises(dataclasses.FrozenInstanceError):
            binding.run_id = "mutated"

    def test_binding_requires_an_object(self):
        with self.assertRaisesRegex(verifier.VerificationError, "binding-object-required"):
            verifier.parse_input_binding([])

    def test_binding_rejects_missing_and_unknown_fields(self):
        for label, mutate in (
            ("missing", lambda value: value.pop("runner_digest")),
            ("unknown", lambda value: value.__setitem__("operator_provider_home", "/tmp/home")),
        ):
            value = valid_input_binding()
            mutate(value)
            with self.subTest(label=label), self.assertRaisesRegex(
                verifier.VerificationError, "binding-fields-invalid"
            ):
                verifier.parse_input_binding(value)


class DeploymentRecordTests(unittest.TestCase):
    def test_valid_record_is_normalized_into_frozen_record_derived_paths(self):
        record = verifier.parse_deployment_record(valid_deployment_record())

        self.assertEqual(record.source_root, Path(SOURCE_ROOT))
        self.assertEqual(record.provider_home, Path(PROVIDER_HOME))
        self.assertEqual(record.provider_home_digest, CODEX_HOME_DIGEST)
        self.assertEqual(record.termination_root, Path(TERMINATION_ROOT))
        self.assertEqual(record.replay_root, Path(REPLAY_ROOT))
        self.assertEqual(record.replay_registry_path, Path(REPLAY_REGISTRY_PATH))
        self.assertEqual(record.canary_parent, Path(CANARY_PARENT))
        self.assertEqual(record.canary_root, Path(CANARY_ROOT))
        self.assertEqual(record.supplementary_groups, ())
        with self.assertRaises(dataclasses.FrozenInstanceError):
            record.provider_home = Path("/synthetic/other")

    def test_record_requires_an_object(self):
        with self.assertRaisesRegex(verifier.VerificationError, "deployment-record-object-required"):
            verifier.parse_deployment_record([])

    def test_every_mapping_boundary_rejects_missing_and_unknown_fields(self):
        boundaries = (
            ((), "deployment-record"),
            (("client_identity",), "client-identity"),
            (("source",), "source"),
            (("runtime",), "runtime"),
            (("runtime", "node"), "runtime-node"),
            (("runtime", "outer_executable"), "runtime-outer-executable"),
            (("runtime", "codex_cli"), "runtime-codex-cli"),
            (("provider_home",), "provider-home"),
            (("binding_set",), "binding-set"),
            (("host_runtime_validation",), "host-runtime-validation"),
            (("state_roots",), "state-roots"),
            (("state_roots", "client_state_parent"), "client-state-parent"),
            (("state_roots", "termination_root"), "termination-root"),
            (("state_roots", "replay_root"), "replay-root"),
            (("state_roots", "canary_parent"), "canary-parent"),
            (("future_single_use_paths",), "future-single-use-paths"),
            (("completion_authority_probe",), "completion-authority-probe"),
            (("gate_state",), "gate-state"),
        )
        for path, error_context in boundaries:
            for mutation in ("missing", "unknown"):
                value = valid_deployment_record()
                target = nested_value(value, path)
                if mutation == "missing":
                    target.pop(next(iter(target)))
                else:
                    target["unexpected"] = "forbidden"
                with self.subTest(path=path, mutation=mutation), self.assertRaisesRegex(
                    verifier.VerificationError, f"{error_context}-fields-invalid"
                ):
                    verifier.parse_deployment_record(value)

    def test_top_level_metadata_is_strict(self):
        cases = (
            (("record_type",), "wrong-v1", "deployment-record-type-invalid"),
            (("schema_version",), True, "deployment-schema-version-invalid"),
            (("status",), "pass", "deployment-status-invalid"),
            (("observed_at_utc",), "2026-08-06T07:10:45+00:00", "deployment-observed-at-utc-invalid"),
            (("observed_at_utc",), "2026-02-30T07:10:45Z", "deployment-observed-at-utc-invalid"),
            (("generation",), "other-generation", "deployment-generation-invalid"),
            (("runbook",), "/tmp/operator-runbook.md", "deployment-runbook-invalid"),
        )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

    def test_all_identity_leaves_reject_uid_gid_group_or_mode_drift(self):
        cases = (
            (("client_identity", "uid"), 998, "client-uid-mismatch"),
            (("client_identity", "gid"), 989, "client-gid-mismatch"),
            (("client_identity", "supplementary_groups"), [1], "client-groups-mismatch"),
            (("source", "uid"), 997, "source-uid-invalid"),
            (("source", "gid"), 988, "source-gid-invalid"),
            (("source", "mode"), "0755", "source-mode-invalid"),
            (("provider_home", "uid"), 998, "provider-home-uid-mismatch"),
            (("provider_home", "gid"), 989, "provider-home-gid-mismatch"),
            (("provider_home", "mode"), "0755", "provider-home-mode-mismatch"),
            (("completion_authority_probe", "client_uid"), 998, "authority-client-uid-mismatch"),
            (("completion_authority_probe", "client_gid"), 989, "authority-client-gid-mismatch"),
            (("completion_authority_probe", "supplementary_groups"), [1], "authority-groups-mismatch"),
        )
        for root in ("client_state_parent", "termination_root", "replay_root", "canary_parent"):
            cases += (
                (("state_roots", root, "uid"), 998, f"{root.replace('_', '-')}-uid-mismatch"),
                (("state_roots", root, "gid"), 989, f"{root.replace('_', '-')}-gid-mismatch"),
                (("state_roots", root, "mode"), "0755", f"{root.replace('_', '-')}-mode-mismatch"),
            )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

    def test_fixed_runtime_digests_paths_and_validation_states_reject_drift(self):
        cases = (
            (("source", "runtime_commit"), "0" * 40, "source-runtime-commit-mismatch"),
            (("source", "stage_d_source_digest"), f"sha256:{'0' * 64}", "source-digest-mismatch"),
            (("source", "path"), "/opt/ghb-stage-d/live-source/wrong", "source-path-mismatch"),
            (("source", "git_head"), "0" * 40, "source-git-head-mismatch"),
            (("source", "git_status"), "dirty", "source-git-status-invalid"),
            (("source", "git_remote_count"), 1, "source-git-remote-count-invalid"),
            (("exact_argv_digest",), f"sha256:{'0' * 64}", "exact-argv-digest-mismatch"),
            (("binding_set_digest",), f"sha256:{'0' * 64}", "binding-set-digest-mismatch"),
            (("binding_set", "runtime_commit"), "0" * 40, "binding-set-runtime-commit-mismatch"),
            (("binding_set", "stage_d_source_digest"), f"sha256:{'0' * 64}", "binding-set-source-digest-mismatch"),
            (("binding_set", "exact_argv_digest"), f"sha256:{'0' * 64}", "binding-set-exact-argv-digest-mismatch"),
            (("host_runtime_validation", "status"), "fail", "host-runtime-status-invalid"),
            (("host_runtime_validation", "materials_status"), "authorized", "materials-status-invalid"),
            (("host_runtime_validation", "provider_calls"), 1, "host-provider-calls-invalid"),
        )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

    def test_runtime_and_provider_home_closed_values_reject_drift(self):
        cases = (
            (("runtime", "node", "version"), "v23.0.0"),
            (("runtime", "node", "path"), "/synthetic/node"),
            (("runtime", "outer_executable", "digest"), f"sha256:{'0' * 64}"),
            (("runtime", "outer_executable", "link_count"), 2),
            (("runtime", "codex_cli", "version"), "0.147.0"),
            (("runtime", "codex_cli", "digest"), f"sha256:{'0' * 64}"),
            (("provider_home", "path"), "/var/lib/ghb-stage-d/adapter-home/operator-choice"),
            (("provider_home", "allowed_files"), ["auth.json", "config.toml"]),
            (("provider_home", "file_count"), 2),
            (("provider_home", "total_bytes"), 4345),
            (("provider_home", "digest"), f"sha256:{'0' * 64}"),
            (("provider_home", "credential_content_in_record"), True),
            (("provider_home", "credential_content_emitted"), True),
        )
        for path, replacement in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(
                verifier.VerificationError, "deployment-record-value-invalid"
            ):
                verifier.parse_deployment_record(value)

    def test_exact_argv_and_binding_set_are_closed(self):
        value = valid_deployment_record()
        value["exact_argv"][11] = "121"
        with self.assertRaisesRegex(verifier.VerificationError, "exact-argv-mismatch"):
            verifier.parse_deployment_record(value)

        for field in (
            "codex_binary_digest",
            "codex_home_digest",
            "configuration_contract_digest",
            "outer_executable_digest",
        ):
            value = valid_deployment_record()
            value["binding_set"][field] = f"sha256:{'0' * 64}"
            with self.subTest(field=field), self.assertRaisesRegex(
                verifier.VerificationError, f"binding-set-{field.replace('_', '-')}-mismatch"
            ):
                verifier.parse_deployment_record(value)

    def test_state_roots_are_fixed_and_future_targets_are_record_derived_absent_children(self):
        cases = (
            (("state_roots", "termination_root", "path"), "/synthetic/termination", "termination-root-path-mismatch"),
            (("state_roots", "replay_root", "path"), "/synthetic/replay", "replay-root-path-mismatch"),
            (("state_roots", "canary_parent", "path"), "/synthetic/canary", "canary-parent-path-mismatch"),
            (("future_single_use_paths", "replay_registry_path"), "/tmp/operator.used", "replay-registry-path-invalid"),
            (("future_single_use_paths", "canary_root"), "/tmp/operator-canary", "canary-root-invalid"),
            (("future_single_use_paths", "replay_registry_exists"), True, "replay-registry-exists"),
            (("future_single_use_paths", "canary_root_exists"), True, "canary-root-exists"),
        )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

    def test_completion_probe_and_every_gate_remain_non_authorizing(self):
        cases = (
            (("completion_authority_probe", "status"), "fail", "authority-probe-status-invalid"),
            (("completion_authority_probe", "authority_root"), "/tmp/authority", "authority-root-mismatch"),
            (("completion_authority_probe", "provider_calls"), 1, "authority-provider-calls-invalid"),
            (("gate_state", "permit_issued"), True, "gate-permit-issued"),
            (("gate_state", "user_authorized"), True, "gate-user-authorized"),
            (("gate_state", "provider_calls"), 1, "gate-provider-calls-invalid"),
            (("gate_state", "canary"), "ready", "gate-canary-not-blocked"),
            (("gate_state", "screen"), "ready", "gate-screen-not-blocked"),
            (("gate_state", "formal"), "ready", "gate-formal-not-blocked"),
            (("gate_state", "current_head_source_bound_review"), "pass", "gate-source-review-not-required"),
            (("gate_state", "fresh_authority_attestation"), "pass", "gate-attestation-not-required"),
            (("gate_state", "fresh_user_canary_approval"), "pass", "gate-canary-approval-not-required"),
        )
        for path, replacement, error in cases:
            value = valid_deployment_record()
            parent = nested_value(value, path[:-1])
            parent[path[-1]] = replacement
            with self.subTest(path=path), self.assertRaisesRegex(verifier.VerificationError, error):
                verifier.parse_deployment_record(value)

class InputBindingAdditionalTests(unittest.TestCase):
    def test_binding_rejects_wrong_record_type(self):
        value = valid_input_binding()
        value["record_type"] = "stage-d-private-deployment-input-binding-v2"
        with self.assertRaisesRegex(verifier.VerificationError, "binding-record-type-invalid"):
            verifier.parse_input_binding(value)

    def test_binding_rejects_unsafe_run_id(self):
        for run_id in ("", "../reuse", "contains space", "x" * 129, 7):
            value = valid_input_binding()
            value["run_id"] = run_id
            with self.subTest(run_id=run_id), self.assertRaisesRegex(
                verifier.VerificationError, "run-id-invalid"
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_noncanonical_utc_timestamp(self):
        for timestamp in (
            "2026-08-06T12:34:56+00:00",
            "2026-08-06T12:34:56.123Z",
            "2026-08-06 12:34:56Z",
            "2026-02-30T12:34:56Z",
            7,
        ):
            value = valid_input_binding()
            value["started_at_utc"] = timestamp
            with self.subTest(timestamp=timestamp), self.assertRaisesRegex(
                verifier.VerificationError, "started-at-utc-invalid"
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_malformed_dynamic_digests(self):
        for field in ("review_record_digest", "runner_digest", "verifier_digest"):
            for malformed in ("", "sha256:ABC", "sha512:" + "1" * 64, "sha256:" + "g" * 64, 7):
                value = valid_input_binding()
                value[field] = malformed
                with self.subTest(field=field, malformed=malformed), self.assertRaisesRegex(
                    verifier.VerificationError, f"{field.replace('_', '-')}-invalid"
                ):
                    verifier.parse_input_binding(value)

    def test_binding_rejects_relative_paths_and_source_root_drift(self):
        cases = (
            ("deployment_record_path", "relative/deployment.json", "deployment-record-path-invalid"),
            ("source_root", "relative/source", "source-root-invalid"),
            ("source_root", "/opt/ghb-stage-d/live-source/wrong", "source-root-mismatch"),
        )
        for field, replacement, error in cases:
            value = valid_input_binding()
            value[field] = replacement
            with self.subTest(field=field, replacement=replacement), self.assertRaisesRegex(
                verifier.VerificationError, error
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_every_fixed_runtime_value_drift(self):
        for field in (
            "runtime_commit",
            "source_digest",
            "deployment_record_digest",
            "binding_set_digest",
            "exact_argv_digest",
        ):
            value = valid_input_binding()
            value[field] = "0" * 40 if field == "runtime_commit" else f"sha256:{'0' * 64}"
            with self.subTest(field=field), self.assertRaisesRegex(
                verifier.VerificationError, f"{field.replace('_', '-')}-mismatch"
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_identity_and_netns_drift(self):
        for field, replacement, error in (
            ("expected_uid", 998, "expected-uid-mismatch"),
            ("expected_gid", 989, "expected-gid-mismatch"),
            ("parent_netns_inode", 0, "parent-netns-inode-invalid"),
            ("parent_netns_inode", True, "parent-netns-inode-invalid"),
        ):
            value = valid_input_binding()
            value[field] = replacement
            with self.subTest(field=field, replacement=replacement), self.assertRaisesRegex(
                verifier.VerificationError, error
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_float_uid_and_gid_values_equal_to_expected_integers(self):
        for field, replacement, error in (
            ("expected_uid", 997.0, "expected-uid-mismatch"),
            ("expected_gid", 988.0, "expected-gid-mismatch"),
        ):
            value = valid_input_binding()
            value[field] = replacement
            with self.subTest(field=field), self.assertRaisesRegex(
                verifier.VerificationError, error
            ):
                verifier.parse_input_binding(value)

    def test_binding_rejects_environment_drift_and_wrong_shape(self):
        drifted = copy.deepcopy(valid_input_binding())
        drifted["expected_environment"]["HOME"] = "/synthetic/home"
        wrong_shape = valid_input_binding()
        wrong_shape["expected_environment"] = [["LC_ALL", "C.UTF-8"]]
        for label, value in (("drift", drifted), ("shape", wrong_shape)):
            with self.subTest(label=label), self.assertRaisesRegex(
                verifier.VerificationError, "expected-environment-invalid"
            ):
                verifier.parse_input_binding(value)


if __name__ == "__main__":
    unittest.main()
