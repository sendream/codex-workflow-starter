import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib
import types
import unittest
from types import SimpleNamespace
from unittest import mock


EXPERIMENT_ROOT = Path(__file__).resolve().parents[1]
MATRIX = EXPERIMENT_ROOT / "matrix.json"
sys.path.insert(0, str(EXPERIMENT_ROOT))
FAKE_BUNDLED_MODEL_CATALOG = json.dumps(
    {"models": [{"slug": "gpt-5.6-sol", "multi_agent_version": "v2"}]}
)

import experiment as harness  # noqa: E402
from experiment import (  # noqa: E402
    TrialSpec,
    assess_compliance,
    atomic_write_json,
    build_codex_invocation,
    classify_outcome,
    classify_canary,
    collect_capabilities,
    freeze_environment,
    grade_candidate,
    lstat_manifest,
    load_matrix,
    parse_jsonl,
    prepare_trial,
    run_formal,
    run_pilots,
    run_trial,
    run_process_group,
    score_hidden_results,
    summarize,
    verify_capability_drift,
    verify_experiment,
)


def write_jsonl(path, events, malformed=()):
    lines = [json.dumps(event, sort_keys=True) for event in events]
    lines.extend(malformed)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_trial_record(attempt, prepared, matrix):
    payload = {
        "schema_version": 1,
        "primary_id": prepared.spec.primary_id,
        "attempt_id": attempt.name,
        "trial": {
            "task_id": prepared.spec.task_id,
            "cell": prepared.spec.cell,
            "repeat": prepared.spec.repeat,
            "order": prepared.spec.order,
            "timeout_seconds": prepared.spec.timeout_seconds,
        },
        "condition": dict(matrix["cells"][prepared.spec.cell]),
        "argv": ["frozen-codex", "exec"],
        "overrides": [],
        "environment": {
            "capability_digest": prepared.capabilities.get("digest"),
            "codex_version": prepared.capabilities.get("codex_version", "unfrozen"),
            "transport_variables": [],
            "transport_value_hashes": {},
        },
        "initial_digests": {
            "business": prepared.business_digest,
            "workflow": prepared.workflow_digest,
            "git_tree": prepared.business_tree,
        },
    }
    (attempt / "trial.json").write_text(json.dumps(payload), encoding="utf-8")


class JsonlParserTests(unittest.TestCase):
    def test_usage_subsets_are_not_double_counted_and_items_are_unique(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            write_jsonl(
                path,
                [
                    {"type": "thread.started", "thread_id": "thread-1"},
                    {"type": "turn.started"},
                    {
                        "type": "item.completed",
                        "item": {
                            "id": "cmd-1",
                            "type": "command_execution",
                            "command": "python3 -m unittest",
                            "status": "completed",
                        },
                    },
                    {
                        "type": "item.completed",
                        "item": {
                            "id": "cmd-1",
                            "type": "command_execution",
                            "command": "python3 -m unittest",
                            "status": "completed",
                        },
                    },
                    {
                        "type": "turn.completed",
                        "usage": {
                            "input_tokens": 100,
                            "cached_input_tokens": 60,
                            "output_tokens": 30,
                            "reasoning_output_tokens": 20,
                        },
                    },
                ],
            )
            parsed = parse_jsonl(path)

        self.assertEqual(parsed.thread_id, "thread-1")
        self.assertTrue(parsed.turn_started)
        self.assertEqual(parsed.usage["total_tokens"], 130)
        self.assertEqual(parsed.usage["non_cached_input_tokens"], 40)
        self.assertEqual(parsed.usage["reasoning_output_tokens"], 20)
        self.assertEqual(len(parsed.items), 1)
        self.assertEqual(parsed.commands, ["python3 -m unittest"])
        self.assertEqual(parsed.tool_calls, 1)

    def test_malformed_unknown_multiple_usage_and_missing_usage(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            path = root / "events.jsonl"
            write_jsonl(
                path,
                [
                    {"type": "future.event", "value": 1},
                    {"type": "turn.completed", "usage": {"input_tokens": 2, "output_tokens": 3}},
                    {"type": "turn.completed", "usage": {"input_tokens": 5, "output_tokens": 7}},
                ],
                malformed=("{truncated", "not json"),
            )
            parsed = parse_jsonl(path)
            empty = root / "empty.jsonl"
            empty.write_text(json.dumps({"type": "turn.started"}) + "\n", encoding="utf-8")
            missing = parse_jsonl(empty)

        self.assertEqual(parsed.malformed_lines, 2)
        self.assertEqual(parsed.unknown_events, 1)
        self.assertEqual(len(parsed.usage_events), 2)
        self.assertEqual(parsed.usage["total_tokens"], 12)
        self.assertIsNone(missing.usage)

    def test_multi_agent_capture_scopes_remain_independently_unknown(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            write_jsonl(
                path,
                [{"type": "turn.completed", "usage": {"input_tokens": 10, "output_tokens": 2}}],
            )
            parsed = parse_jsonl(path, multi_agent=True)

        self.assertEqual(parsed.usage_capture_status, "partial")
        self.assertEqual(parsed.usage_observed_scope, "root_reported_or_unknown")
        self.assertEqual(parsed.tool_capture_status, "partial")
        self.assertEqual(parsed.tool_observed_scope, "unknown")
        self.assertEqual(parsed.compliance_capture_status, "partial")
        self.assertEqual(parsed.compliance_observed_scope, "unknown")

    def test_actual_collab_and_file_change_shapes_do_not_invent_wait_evidence(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            write_jsonl(
                path,
                [
                    {"type": "item.started", "item": {"id": "a", "type": "collab_tool_call", "tool": "spawn_agent", "prompt": "P1"}},
                    {"type": "item.completed", "item": {"id": "a", "type": "collab_tool_call", "tool": "spawn_agent", "prompt": "P1", "status": "completed", "receiver_thread_ids": ["t1"]}},
                    {"type": "item.completed", "item": {"id": "b", "type": "collab_tool_call", "tool": "spawn_agent", "prompt": "P2", "status": "completed", "receiver_thread_ids": ["t2"]}},
                    {"type": "item.completed", "item": {"id": "c", "type": "file_change", "changes": [{"path": "labels.py", "kind": "update"}], "status": "completed"}},
                ],
            )
            parsed = parse_jsonl(path, multi_agent=True)
            compliance = assess_compliance(parsed, expected_packets=["P1", "P2"], multi_agent=True)

        self.assertEqual([item["id"] for item in parsed.items], ["a", "b", "c"])
        self.assertEqual(compliance["spawn_count"], 2)
        self.assertTrue(compliance["all_spawns_before_first_file_change"])
        self.assertEqual(compliance["wait_observable"], "not_observable")
        self.assertEqual(compliance["awaited_all"], "unknown")

    def test_v1_exec_events_prove_packet_completion_without_agent_type_field(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            packets = [
                {"id": "P1", "scope": ["TASK.md", "labels.py"]},
                {"id": "P2", "scope": ["TASK.md", "tests/test_labels.py"]},
            ]
            write_jsonl(
                path,
                [
                    {
                        "type": "item.started",
                        "item": {
                            "id": "spawn-1",
                            "type": "collab_tool_call",
                            "tool": "spawn_agent",
                            "prompt": "P1 TASK.md labels.py",
                            "receiver_thread_ids": [],
                            "agents_states": {},
                            "status": "in_progress",
                        },
                    },
                    {
                        "type": "item.completed",
                        "item": {
                            "id": "spawn-1",
                            "type": "collab_tool_call",
                            "tool": "spawn_agent",
                            "prompt": "P1 TASK.md labels.py",
                            "receiver_thread_ids": ["child-1"],
                            "agents_states": {"child-1": {"status": "pending_init"}},
                            "status": "completed",
                        },
                    },
                    {
                        "type": "item.completed",
                        "item": {
                            "id": "spawn-2",
                            "type": "collab_tool_call",
                            "tool": "spawn_agent",
                            "prompt": "P2 TASK.md tests/test_labels.py",
                            "receiver_thread_ids": ["child-2"],
                            "agents_states": {"child-2": {"status": "pending_init"}},
                            "status": "completed",
                        },
                    },
                    {
                        "type": "item.completed",
                        "item": {
                            "id": "wait-1",
                            "type": "collab_tool_call",
                            "tool": "wait",
                            "receiver_thread_ids": ["child-1"],
                            "agents_states": {"child-1": {"status": "completed"}},
                            "status": "completed",
                        },
                    },
                    {
                        "type": "item.completed",
                        "item": {
                            "id": "wait-2",
                            "type": "collab_tool_call",
                            "tool": "wait",
                            "receiver_thread_ids": ["child-2"],
                            "agents_states": {"child-2": {"status": "completed"}},
                            "status": "completed",
                        },
                    },
                ],
            )
            compliance = assess_compliance(
                parse_jsonl(path, multi_agent=True),
                expected_packets=packets,
                multi_agent=True,
                read_only_agent_config_enforced=True,
            )

        self.assertTrue(compliance["packet_mapping"])
        self.assertTrue(compliance["receiver_mapping"])
        self.assertTrue(compliance["awaited_all"])
        self.assertTrue(compliance["compliant"])
        self.assertEqual(compliance["packet_reader_agent_type"], "not_observable_by_exec_jsonl")

    def test_stderr_spawn_failure_invalidates_a_nominal_single_agent_trial(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            write_jsonl(path, [{"type": "turn.completed", "usage": {"input_tokens": 1, "output_tokens": 1}}])
            compliance = assess_compliance(
                parse_jsonl(path),
                expected_packets=["P1"],
                multi_agent=False,
                stderr_text="ERROR collab spawn failed: no thread with id",
            )

        self.assertTrue(compliance["spawn_failure_observed"])
        self.assertFalse(compliance["compliant"])

    def test_item_updates_merge_fields_instead_of_losing_started_payload(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            write_jsonl(
                path,
                [
                    {"type": "item.started", "item": {"id": "cmd", "type": "command_execution", "command": "python3 -V"}},
                    {"type": "item.updated", "item": {"id": "cmd", "aggregated_output": "Python 3.12"}},
                    {"type": "item.completed", "item": {"id": "cmd", "status": "completed", "exit_code": 0}},
                ],
            )
            parsed = parse_jsonl(path)
        self.assertEqual(parsed.commands, ["python3 -V"])
        self.assertEqual(parsed.items[0]["aggregated_output"], "Python 3.12")
        self.assertEqual(parsed.items[0]["exit_code"], 0)
        self.assertEqual(parsed.items[0]["_first_event_index"], 0)
        self.assertEqual(parsed.items[0]["_last_event_index"], 2)

    def test_awaited_all_requires_terminal_state_for_every_spawned_receiver(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            packets = [
                {"id": f"P{index}", "scope": [f"src/{index}.py"]}
                for index in range(1, 4)
            ]
            events = []
            for index, packet in enumerate(packets, start=1):
                events.append(
                    {
                        "type": "item.completed",
                        "item": {
                            "id": f"spawn-{index}",
                            "type": "collab_tool_call",
                            "tool": "spawn_agent",
                            "agent_type": "packet_reader",
                            "prompt": json.dumps(packet),
                            "receiver_thread_ids": [f"t{index}"],
                            "status": "completed",
                        },
                    }
                )
            events.extend(
                [
                    {"type": "item.completed", "item": {"id": "state", "type": "collab_tool_call", "tool": "send_input", "agents_states": {"t1": "completed"}, "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "change", "type": "file_change", "changes": [{"path": "src/1.py", "kind": "update"}], "status": "completed"}},
                ]
            )
            write_jsonl(path, events)
            parsed = parse_jsonl(path, multi_agent=True)
            compliance = assess_compliance(
                parsed,
                expected_packets=packets,
                multi_agent=True,
                read_only_agent_config_enforced=True,
            )
        self.assertEqual(compliance["packet_mapping"], True)
        self.assertEqual(compliance["awaited_all"], "unknown")
        self.assertEqual(compliance["compliant"], "unknown")

    def test_packet_mapping_rejects_duplicate_prompts_that_each_contain_all_packets(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            packets = [
                {"id": "P1", "scope": ["src/one.py"]},
                {"id": "P2", "scope": ["src/two.py"]},
            ]
            whole_contract = json.dumps(packets)
            write_jsonl(
                path,
                [
                    {"type": "item.completed", "item": {"id": "s1", "type": "collab_tool_call", "tool": "spawn_agent", "agent_type": "packet_reader", "prompt": whole_contract, "receiver_thread_ids": ["t1"], "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "s2", "type": "collab_tool_call", "tool": "spawn_agent", "agent_type": "packet_reader", "prompt": whole_contract, "receiver_thread_ids": ["t2"], "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "states", "type": "collab_tool_call", "tool": "send_input", "agents_states": {"t1": "completed", "t2": "completed"}, "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "edit", "type": "file_change", "changes": [{"path": "src/one.py", "kind": "update"}], "status": "completed"}},
                ],
            )
            compliance = assess_compliance(
                parse_jsonl(path, multi_agent=True),
                expected_packets=packets,
                multi_agent=True,
                read_only_agent_config_enforced=True,
            )
        self.assertFalse(compliance["packet_mapping"])
        self.assertIsNot(compliance["compliant"], True)

    def test_packet_mapping_requires_one_unique_nonempty_receiver_per_spawn(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            packets = [
                {"id": "P1", "scope": ["src/one.py"]},
                {"id": "P2", "scope": ["src/two.py"]},
            ]
            write_jsonl(
                path,
                [
                    {"type": "item.completed", "item": {"id": "s1", "type": "collab_tool_call", "tool": "spawn_agent", "agent_type": "packet_reader", "prompt": json.dumps(packets[0]), "receiver_thread_ids": ["t1", "t2"], "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "s2", "type": "collab_tool_call", "tool": "spawn_agent", "agent_type": "packet_reader", "prompt": json.dumps(packets[1]), "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "states", "type": "collab_tool_call", "tool": "send_input", "agents_states": {"t1": "completed", "t2": "completed"}, "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "edit", "type": "file_change", "changes": [{"path": "src/one.py", "kind": "update"}], "status": "completed"}},
                ],
            )
            compliance = assess_compliance(
                parse_jsonl(path, multi_agent=True),
                expected_packets=packets,
                multi_agent=True,
                read_only_agent_config_enforced=True,
            )
        self.assertIsNot(compliance["receiver_mapping"], True)
        self.assertIsNot(compliance["compliant"], True)

    def test_packet_id_matching_uses_token_boundaries(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            packets = [
                {"id": "P1", "scope": ["src/one.py"]},
                {"id": "P10", "scope": ["src/ten.py"]},
            ]
            misleading = "P10 src/one.py src/ten.py"
            write_jsonl(
                path,
                [
                    {"type": "item.completed", "item": {"id": "s1", "type": "collab_tool_call", "tool": "spawn_agent", "agent_type": "packet_reader", "prompt": misleading, "receiver_thread_ids": ["t1"], "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "s2", "type": "collab_tool_call", "tool": "spawn_agent", "agent_type": "packet_reader", "prompt": misleading, "receiver_thread_ids": ["t2"], "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "states", "type": "collab_tool_call", "tool": "send_input", "agents_states": {"t1": "completed", "t2": "completed"}, "status": "completed"}},
                ],
            )
            compliance = assess_compliance(
                parse_jsonl(path, multi_agent=True), packets, True,
                read_only_agent_config_enforced=True,
            )
        self.assertFalse(compliance["packet_mapping"])
        self.assertNotIn("P1", compliance["packet_ids_observed"])

    def test_first_file_change_uses_first_item_event_not_completion_event(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "events.jsonl"
            write_jsonl(
                path,
                [
                    {"type": "item.started", "item": {"id": "change", "type": "file_change", "changes": [{"path": "labels.py", "kind": "update"}]}},
                    {"type": "item.completed", "item": {"id": "spawn", "type": "collab_tool_call", "tool": "spawn_agent", "prompt": "P1", "status": "completed"}},
                    {"type": "item.completed", "item": {"id": "change", "type": "file_change", "status": "completed"}},
                ],
            )
            compliance = assess_compliance(
                parse_jsonl(path, multi_agent=True),
                expected_packets=["P1"],
                multi_agent=True,
            )
        self.assertFalse(compliance["all_spawns_before_first_file_change"])
        self.assertFalse(compliance["compliant"])


class OutcomeTests(unittest.TestCase):
    def test_timeout_is_agent_outcome_but_preturn_failure_is_infra(self):
        self.assertEqual(
            classify_outcome(returncode=-15, timed_out=True, turn_started=True, text=""),
            "agent_timeout",
        )
        self.assertEqual(
            classify_outcome(returncode=2, timed_out=False, turn_started=False, text="bad flag"),
            "infra_invalid",
        )

    def test_structured_rate_limit_is_replaceable_even_after_turn(self):
        self.assertEqual(
            classify_outcome(
                returncode=1,
                timed_out=False,
                turn_started=True,
                text='{"type":"error","message":"rate limit exceeded"}',
            ),
            "infra_invalid",
        )
        self.assertEqual(
            classify_outcome(
                returncode=1,
                timed_out=False,
                turn_started=True,
                text="context window exhausted",
            ),
            "agent_failure",
        )

    def test_structured_failure_precedes_timeout_and_turn_failed_is_not_success(self):
        self.assertEqual(
            classify_outcome(
                returncode=-15,
                timed_out=True,
                turn_started=True,
                text="rate limit exceeded",
            ),
            "infra_invalid",
        )
        self.assertEqual(
            classify_outcome(
                returncode=-15,
                timed_out=True,
                turn_started=True,
                text="maximum context length exceeded",
            ),
            "agent_failure",
        )
        self.assertEqual(
            classify_outcome(
                returncode=0,
                timed_out=False,
                turn_started=True,
                turn_failed=True,
                terminal_event=True,
                text="",
            ),
            "agent_failure",
        )


class CapabilityAndInvocationTests(unittest.TestCase):
    def test_freeze_environment_is_transactional_complete_and_rejects_drift(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state = root / "state"
            codex_home = root / "codex-home"
            skill = codex_home / "skills" / "sample" / "SKILL.md"
            skill.parent.mkdir(parents=True)
            skill.write_text("sample\n", encoding="utf-8")
            fake = root / "codex"
            fake.write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"debug\" ]; then\n"
                f"  printf '%s\\n' '{FAKE_BUNDLED_MODEL_CATALOG}'\n"
                "  exit 0\n"
                "fi\n"
                "echo codex-test-1\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)

            first = freeze_environment(
                state,
                codex_home=codex_home,
                user_home=root / "user",
                codex_bin=str(fake),
            )
            second = freeze_environment(
                state,
                codex_home=codex_home,
                user_home=root / "user",
                codex_bin=str(fake),
            )
            frozen_files = {path.name for path in (state / "freeze").iterdir()}
            skill.write_text("changed\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "frozen environment mismatch"):
                freeze_environment(
                    state,
                    codex_home=codex_home,
                    user_home=root / "user",
                    codex_bin=str(fake),
                )

        self.assertEqual(first, second)
        self.assertEqual(
            frozen_files,
            {"matrix.json", "schedule.json", "capabilities.json", "fixtures.json", "starter.json", "model-catalog.json", "environment.json", "manifest.json"},
        )
        self.assertEqual(first["capabilities"]["skill_count"], 1)
        self.assertEqual(first["schedule"]["schedule"].__len__(), 48)

    def test_freeze_rejects_cli_binary_drift_even_when_version_text_is_unchanged(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            codex_home = root / "codex-home"
            codex_home.mkdir()
            fake = root / "codex"
            fake.write_text(
                "#!/bin/sh\n"
                "if [ \"$1\" = \"debug\" ]; then\n"
                f"  printf '%s\\n' '{FAKE_BUNDLED_MODEL_CATALOG}'\n"
                "  exit 0\n"
                "fi\n"
                "echo same-version\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            freeze_environment(
                root / "state",
                codex_home=codex_home,
                user_home=root / "user",
                codex_bin=str(fake),
            )
            fake.write_text(
                "#!/bin/sh\n# changed binary\n"
                "if [ \"$1\" = \"debug\" ]; then\n"
                f"  printf '%s\\n' '{FAKE_BUNDLED_MODEL_CATALOG}'\n"
                "  exit 0\n"
                "fi\n"
                "echo same-version\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "frozen environment mismatch"):
                freeze_environment(
                    root / "state",
                    codex_home=codex_home,
                    user_home=root / "user",
                    codex_bin=str(fake),
                )

    def test_capability_manifest_is_stable_and_never_reads_auth(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary) / "codex-home"
            (home / "skills" / "sample").mkdir(parents=True)
            (home / "skills" / "sample" / "SKILL.md").write_text("sample\n", encoding="utf-8")
            (home / "plugins" / "p" / ".codex-plugin").mkdir(parents=True)
            (home / "plugins" / "p" / ".codex-plugin" / "plugin.json").write_text(
                '{"name":"p"}\n', encoding="utf-8"
            )
            (home / "auth.json").write_text("DO-NOT-READ", encoding="utf-8")
            first = collect_capabilities(home, user_home=Path(temporary) / "user")
            second = collect_capabilities(home, user_home=Path(temporary) / "user")

        self.assertEqual(first, second)
        self.assertEqual(first["skill_count"], 1)
        self.assertEqual(first["plugin_manifest_count"], 1)
        self.assertNotIn("auth", json.dumps(first).lower())
        self.assertNotIn("DO-NOT-READ", json.dumps(first))

    def test_nonempty_global_agents_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            home = Path(temporary)
            (home / "AGENTS.md").write_text("global instructions\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "global AGENTS"):
                collect_capabilities(home, user_home=home / "user")

    def test_capability_drift_is_rejected(self):
        frozen = {"digest": "a", "skill_count": 1, "plugin_manifest_count": 0}
        verify_capability_drift(frozen, dict(frozen))
        with self.assertRaisesRegex(RuntimeError, "capability drift"):
            verify_capability_drift(frozen, {**frozen, "digest": "b"})

    def test_invocation_is_strict_scrubbed_and_omits_default_tier(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            spec = TrialSpec("fast", "A2", 1, 1, 900)
            prepared = type(
                "Prepared",
                (),
                {"spec": spec, "repo": root / "repo", "state_root": root, "capabilities": {
                    "skill_files": [{"path": "/tmp/a/SKILL.md", "sha256": "x"}],
                    "digest": "cap",
                    "codex_home": "/frozen/codex-home",
                }},
            )()
            prepared.repo.mkdir()
            catalog = root / "freeze" / "model-catalog.json"
            catalog.parent.mkdir()
            catalog.write_text(
                json.dumps({"models": [{"slug": "gpt-5.6-sol"}]}),
                encoding="utf-8",
            )
            argv, env, overrides = build_codex_invocation(
                prepared,
                load_matrix(MATRIX),
                codex_bin="codex-test",
                inherited_env={
                    "PATH": "/usr/bin:/bin",
                    "CODEX_HOME": "/safe/codex-home",
                    "OPENAI_API_KEY": "secret",
                    "AWS_SECRET_ACCESS_KEY": "secret",
                },
            )

        joined = "\n".join(argv)
        self.assertEqual(argv[0:3], ["codex-test", "exec", "--ignore-user-config"])
        for flag in ("--ignore-rules", "--strict-config", "--ephemeral", "--json"):
            self.assertIn(flag, argv)
        self.assertIn('model_reasoning_effort="medium"', joined)
        self.assertIn("features.multi_agent=true", joined)
        self.assertIn("features.multi_agent_v2=false", joined)
        self.assertIn(f'model_catalog_json="{catalog}"', joined)
        self.assertIn("agents.packet_reader.config_file=", joined)
        self.assertIn("agents.default.config_file=", joined)
        self.assertIn("skills.config=", joined)
        self.assertNotIn("service_tier", joined)
        self.assertNotIn("secret", json.dumps({"argv": argv, "env": env, "overrides": overrides}))
        self.assertEqual(set(env), {"PATH", "HOME", "CODEX_HOME", "LANG", "LC_ALL", "TZ", "PYTHONHASHSEED", "PYTHONDONTWRITEBYTECODE", "TMPDIR"})
        self.assertEqual(env["PYTHONDONTWRITEBYTECODE"], "1")
        self.assertEqual(env["CODEX_HOME"], "/frozen/codex-home")
        self.assertIn("--output-last-message", argv)
        self.assertTrue(env["HOME"].endswith("/.home/codex"))
        self.assertTrue(env["TMPDIR"].endswith("/.tmp"))

    def test_canary_invocation_differs_from_formal_only_by_prompt(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            prepared = type(
                "Prepared",
                (),
                {
                    "spec": TrialSpec("fast", "A0", 0, 1, 5),
                    "repo": root / "repo",
                    "state_root": root,
                    "capabilities": {"skill_files": [], "digest": "cap"},
                },
            )()
            prepared.repo.mkdir()
            catalog = root / "freeze" / "model-catalog.json"
            catalog.parent.mkdir()
            catalog.write_text(
                json.dumps({"models": [{"slug": "gpt-5.6-sol"}]}),
                encoding="utf-8",
            )
            formal, _, _ = build_codex_invocation(prepared, load_matrix(MATRIX))
            canary, _, _ = build_codex_invocation(
                prepared, load_matrix(MATRIX), prompt="read sentinel /tmp/random"
            )
        self.assertEqual(formal[:-1], canary[:-1])
        self.assertNotEqual(formal[-1], canary[-1])


class PreparationTests(unittest.TestCase):
    def test_lstat_manifest_rejects_symlinks_and_caches(self):
        if not hasattr(os, "symlink"):
            self.skipTest("symlinks unavailable")
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "ok.py").write_text("pass\n", encoding="utf-8")
            os.symlink(root / "ok.py", root / "link.py")
            with self.assertRaisesRegex(RuntimeError, "symlink"):
                lstat_manifest(root, reject_unsafe=True)
            (root / "link.py").unlink()
            (root / "__pycache__").mkdir()
            with self.assertRaisesRegex(RuntimeError, "cache"):
                lstat_manifest(root, reject_unsafe=True)

    def test_focused_preparation_commits_before_identical_overlay(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            matrix = load_matrix(MATRIX)
            prepared = []
            for cell in ("A0", "A1", "A2"):
                spec = TrialSpec("fast", cell, 1, 1, 900)
                prepared.append(prepare_trial(spec, state / cell, matrix=matrix))

            workflow = {item.workflow_digest for item in prepared}
            business = {item.business_digest for item in prepared}
            self.assertEqual(len(workflow), 1)
            self.assertEqual(len(business), 1)
            for item in prepared:
                status = subprocess.run(
                    ["git", "-C", str(item.repo), "status", "--porcelain"],
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout
                self.assertEqual(status, "")
                committed = subprocess.run(
                    ["git", "-C", str(item.repo), "show", "--format=", "--name-only", "HEAD"],
                    capture_output=True,
                    text=True,
                    check=True,
                ).stdout.splitlines()
                self.assertIn("labels.py", committed)
                self.assertNotIn("AGENTS.md", committed)
                self.assertTrue((item.repo / ".codex" / "agents" / "packet-reader.toml").is_file())
                project_config = tomllib.loads((item.repo / ".codex" / "config.toml").read_text(encoding="utf-8"))
                relative_config = project_config["agents"]["packet_reader"]["config_file"]
                self.assertTrue(((item.repo / ".codex") / relative_config).resolve().is_file())

    def test_full_preparation_uses_git_root_hooks_without_absolute_trial_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            spec = TrialSpec("fast", "A3", 1, 1, 900)
            prepared = prepare_trial(spec, state, matrix=load_matrix(MATRIX))
            hooks = (prepared.repo / ".codex" / "hooks.json").read_text(encoding="utf-8")

            self.assertNotIn(str(prepared.repo), hooks)
            self.assertFalse((prepared.repo / ".agent-state" / "runs").exists())
            self.assertEqual(prepared.business_digest, prepared.final_business_digest)
            self.assertTrue(prepared.starter_digests)
            status = subprocess.run(
                ["git", "-C", str(prepared.repo), "status", "--porcelain"],
                capture_output=True,
                text=True,
                check=True,
            ).stdout
            self.assertEqual(status, "")

    def test_high_implementation_files_are_not_misclassified_as_immutable(self):
        with tempfile.TemporaryDirectory() as temporary:
            prepared = prepare_trial(
                TrialSpec("high", "A0", 1, 1, 1800),
                Path(temporary),
                matrix=load_matrix(MATRIX),
            )
        immutable = {entry["path"] for entry in prepared.immutable_manifest}
        self.assertNotIn("artifact_store/__init__.py", immutable)
        self.assertNotIn("artifact_store/errors.py", immutable)
        self.assertIn("tests/test_store.py", immutable)


class ProcessAndDurabilityTests(unittest.TestCase):
    @unittest.skipUnless(os.name == "posix", "POSIX process groups required")
    def test_timeout_reaps_child_process_group(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            script = root / "tree.py"
            script.write_text(
                "import pathlib, subprocess, sys, time\n"
                "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
                "pathlib.Path(sys.argv[1]).write_text(str(child.pid))\n"
                "time.sleep(30)\n",
                encoding="utf-8",
            )
            pidfile = root / "pid"
            outcome = run_process_group(
                [sys.executable, str(script), str(pidfile)],
                cwd=root,
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(root)},
                stdout_path=root / "stdout",
                stderr_path=root / "stderr",
                timeout_seconds=0.35,
                terminate_grace=0.2,
            )
            self.assertTrue(outcome["timed_out"])
            self.assertTrue(outcome["process_group_cleanup_completed"])
            self.assertLess(outcome["elapsed_to_reap"], 3)
            child_pid = int(pidfile.read_text(encoding="utf-8"))
            deadline = time.monotonic() + 1
            alive = True
            while time.monotonic() < deadline:
                try:
                    stat = Path(f"/proc/{child_pid}/stat").read_text(encoding="utf-8")
                    alive = stat.split()[2] not in {"Z", "X"}
                except (FileNotFoundError, ProcessLookupError):
                    alive = False
                if not alive:
                    break
                time.sleep(0.02)
            self.assertFalse(alive)

    @unittest.skipUnless(os.name == "posix", "POSIX process groups required")
    def test_normal_parent_exit_still_reaps_leftover_child(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            script = root / "orphan.py"
            script.write_text(
                "import pathlib, subprocess, sys\n"
                "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
                "pathlib.Path(sys.argv[1]).write_text(str(child.pid))\n",
                encoding="utf-8",
            )
            pidfile = root / "pid"
            outcome = run_process_group(
                [sys.executable, str(script), str(pidfile)],
                cwd=root,
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(root)},
                stdout_path=root / "stdout",
                stderr_path=root / "stderr",
                timeout_seconds=2,
                terminate_grace=0.2,
            )
            self.assertFalse(outcome["timed_out"])
            self.assertTrue(outcome["process_group_cleanup_completed"])
            child_pid = int(pidfile.read_text(encoding="utf-8"))
            try:
                state = Path(f"/proc/{child_pid}/stat").read_text(encoding="utf-8").split()[2]
            except FileNotFoundError:
                state = "gone"
            self.assertIn(state, {"Z", "X", "gone"})

    def test_atomic_json_never_overwrites(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "result.json"
            atomic_write_json(path, {"attempt": 1})
            with self.assertRaises(FileExistsError):
                atomic_write_json(path, {"attempt": 2})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"attempt": 1})

    def test_run_trial_replaces_infra_once_and_records_result_schema(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            counter = state / "counter"
            fake = state / "fake-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, pathlib, sys\n"
                f"p=pathlib.Path({str(counter)!r}); n=int(p.read_text()) if p.exists() else 0; p.write_text(str(n+1))\n"
                "print(json.dumps({'type':'thread.started','thread_id':'t'}), flush=True)\n"
                "print(json.dumps({'type':'turn.started'}), flush=True)\n"
                "if n == 0:\n"
                " print(json.dumps({'type':'error','message':'rate limit exceeded'}), flush=True); sys.exit(1)\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':10,'cached_input_tokens':2,'output_tokens':3,'reasoning_output_tokens':1}}), flush=True)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            prepared = prepare_trial(TrialSpec("fast", "A0", 1, 1, 5), state, matrix=load_matrix(MATRIX))
            result = run_trial(prepared, matrix=load_matrix(MATRIX), codex_bin=str(fake), kind="formal")
            first = json.loads((state / "formal" / "attempts" / prepared.spec.primary_id / "attempt-001" / "result.json").read_text())
            second = json.loads((state / "formal" / "attempts" / prepared.spec.primary_id / "attempt-002" / "result.json").read_text())

        self.assertEqual(result.status, "completed")
        self.assertEqual(first["artifacts"]["replaced_by"], "attempt-002")
        self.assertEqual(second["artifacts"]["replacement_for"], "attempt-001")
        self.assertEqual(result.usage["total_tokens"], 13)
        self.assertIn("elapsed_to_reap", result.timing)
        self.assertTrue({"fixture", "condition", "environment", "status", "cache", "usage", "timing", "tools", "quality", "artifacts"}.issubset(second))

    def test_capability_drift_aborts_before_attempt_directory_creation(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            codex_home = state / "codex-home"
            codex_home.mkdir()
            fake = state / "fake-codex"
            fake.write_text("#!/bin/sh\necho version-one\n", encoding="utf-8")
            fake.chmod(0o755)
            capabilities = collect_capabilities(
                codex_home, user_home=state / "user", codex_bin=str(fake)
            )
            self.assertEqual(capabilities["codex_binary"]["resolved"], str(fake.resolve()))
            self.assertEqual(
                capabilities["codex_binary"]["sha256"],
                harness._sha256_file(fake),
            )
            prepared = prepare_trial(
                TrialSpec("fast", "A0", 7, 1, 5),
                state,
                matrix=load_matrix(MATRIX),
                capabilities=capabilities,
            )
            fake.write_text("#!/bin/sh\necho version-two\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "capability drift"):
                run_trial(prepared, matrix=load_matrix(MATRIX), codex_bin=str(fake))
            attempt_root = state / "formal" / "attempts" / prepared.spec.primary_id
            attempts = list(attempt_root.glob("attempt-*")) if attempt_root.exists() else []
        self.assertEqual(attempts, [])

    def test_same_version_codex_binary_swap_aborts_before_attempt_allocation(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            codex_home = state / "codex-home"
            codex_home.mkdir()
            fake = state / "fake-codex"
            fake.write_text("#!/bin/sh\necho stable-version\n", encoding="utf-8")
            fake.chmod(0o755)
            capabilities = collect_capabilities(
                codex_home, user_home=state / "user", codex_bin=str(fake)
            )
            prepared = prepare_trial(
                TrialSpec("fast", "A0", 17, 1, 5),
                state,
                matrix=load_matrix(MATRIX),
                capabilities=capabilities,
            )
            fake.write_text(
                "#!/bin/sh\n# binary bytes changed\necho stable-version\n", encoding="utf-8"
            )
            with mock.patch.object(
                harness, "_execute_attempt", side_effect=AssertionError("attempt was allocated")
            ):
                with self.assertRaisesRegex(RuntimeError, "capability drift"):
                    run_trial(prepared, matrix=load_matrix(MATRIX), codex_bin=str(fake))
            attempt_root = state / "formal" / "attempts" / prepared.spec.primary_id
            attempts = list(attempt_root.glob("attempt-*")) if attempt_root.exists() else []
        self.assertEqual(attempts, [])

    def test_mutated_packets_and_deleted_business_file_still_publish_one_attempt(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            fake = state / "mutating-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, pathlib, sys\n"
                "repo=pathlib.Path(sys.argv[sys.argv.index('-C')+1])\n"
                "(repo/'PACKETS.json').write_text('[]')\n"
                "(repo/'labels.py').unlink()\n"
                "print(json.dumps({'type':'turn.started'}), flush=True)\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':1,'output_tokens':1}}), flush=True)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            prepared = prepare_trial(
                TrialSpec("fast", "A2", 8, 1, 5), state, matrix=load_matrix(MATRIX)
            )
            result = run_trial(prepared, matrix=load_matrix(MATRIX), codex_bin=str(fake))
            attempts = list(
                (state / "formal" / "attempts" / prepared.spec.primary_id).glob("attempt-*")
            )
        self.assertEqual(result.status, "completed")
        self.assertEqual(result.compliance["expected_spawn_count"], 2)
        self.assertEqual(len(attempts), 1)
        self.assertIsNotNone(result.quality["grader_error"])
        self.assertNotEqual(
            result.artifacts["initial_business_digest"],
            result.artifacts["final_business_digest"],
        )

    def test_new_package_helper_changes_business_not_workflow_digest(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            fake = state / "adding-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, pathlib, sys\n"
                "repo=pathlib.Path(sys.argv[sys.argv.index('-C')+1])\n"
                "(repo/'artifact_store'/'new_helper.py').write_text('VALUE = 1\\n')\n"
                "print(json.dumps({'type':'turn.started'}), flush=True)\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':1,'output_tokens':1}}), flush=True)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            prepared = prepare_trial(
                TrialSpec("high", "A0", 9, 1, 5), state, matrix=load_matrix(MATRIX)
            )
            result = run_trial(prepared, matrix=load_matrix(MATRIX), codex_bin=str(fake))
        self.assertNotEqual(
            result.artifacts["initial_business_digest"],
            result.artifacts["final_business_digest"],
        )
        self.assertEqual(
            result.artifacts["initial_workflow_digest"],
            result.artifacts["final_workflow_digest"],
        )

    def test_agent_timeout_is_not_replaced(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            fake = state / "slow-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, time\n"
                "print(json.dumps({'type':'thread.started','thread_id':'t'}), flush=True)\n"
                "print(json.dumps({'type':'turn.started'}), flush=True)\n"
                "time.sleep(5)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            prepared = prepare_trial(TrialSpec("fast", "A0", 2, 1, 0.2), state, matrix=load_matrix(MATRIX))
            result = run_trial(prepared, matrix=load_matrix(MATRIX), codex_bin=str(fake), kind="formal")
            attempts = list((state / "formal" / "attempts" / prepared.spec.primary_id).glob("attempt-*"))
        self.assertEqual(result.status, "agent_timeout")
        self.assertEqual(len(attempts), 1)
        self.assertEqual(result.timing["censored_agent_wall"], 0.2)

    def test_two_allocated_attempts_with_incomplete_second_fail_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            prepared = prepare_trial(
                TrialSpec("fast", "A0", 11, 1, 5), state, matrix=load_matrix(MATRIX)
            )
            attempts = state / "formal" / "attempts" / prepared.spec.primary_id
            first = attempts / "attempt-001"
            second = attempts / "attempt-002"
            first.mkdir(parents=True)
            second.mkdir()
            (first / "result.json").write_text(
                json.dumps({"status": "infra_invalid", "artifacts": {"replaced_by": "attempt-002"}}),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(RuntimeError, "incomplete attempt-002"):
                run_trial(prepared, matrix=load_matrix(MATRIX), codex_bin="must-not-run")

            self.assertFalse((state / "formal" / "results" / f"{prepared.spec.primary_id}.json").exists())
            self.assertFalse((attempts / "attempt-003").exists())

    def test_incomplete_attempt_without_trial_record_fails_closed(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            prepared = prepare_trial(
                TrialSpec("fast", "A0", 12, 1, 5), state, matrix=load_matrix(MATRIX)
            )
            attempt = state / "formal" / "attempts" / prepared.spec.primary_id / "attempt-001"
            shutil.copytree(prepared.repo, attempt / "workspace")
            write_jsonl(
                attempt / "events.jsonl",
                [
                    {"type": "turn.started"},
                    {"type": "turn.completed", "usage": {"input_tokens": 2, "output_tokens": 1}},
                ],
            )
            (attempt / "stderr.txt").write_text("", encoding="utf-8")
            (attempt / "final-message.txt").write_text("done\n", encoding="utf-8")
            (attempt / "exit.json").write_text(
                json.dumps({
                    "schema_version": 1,
                    "returncode": 0,
                    "timed_out": False,
                    "agent_wall": 1.0,
                    "cleanup_wall": 0.0,
                    "elapsed_to_reap": 1.0,
                    "process_group_cleanup_completed": True,
                    "status": "completed",
                    "turn_started": True,
                    "turn_completed": True,
                    "turn_failed": False,
                }),
                encoding="utf-8",
            )
            fake = state / "must-not-run"
            fake.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            fake.chmod(0o755)

            with self.assertRaisesRegex(RuntimeError, "trial.json"):
                run_trial(prepared, matrix=load_matrix(MATRIX), codex_bin=str(fake))

            self.assertFalse((attempt / "result.json").is_file())
            self.assertFalse((attempt.parent / "attempt-002").exists())

    def test_incomplete_attempt_with_valid_trial_exit_events_and_workspace_is_finalized(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            matrix = load_matrix(MATRIX)
            prepared = prepare_trial(TrialSpec("fast", "A0", 18, 1, 5), state, matrix=matrix)
            attempt = state / "formal" / "attempts" / prepared.spec.primary_id / "attempt-001"
            shutil.copytree(prepared.repo, attempt / "workspace")
            write_trial_record(attempt, prepared, matrix)
            write_jsonl(
                attempt / "events.jsonl",
                [
                    {"type": "turn.started"},
                    {"type": "turn.completed", "usage": {"input_tokens": 2, "output_tokens": 1}},
                ],
            )
            (attempt / "stderr.txt").write_text("", encoding="utf-8")
            (attempt / "exit.json").write_text(
                json.dumps({
                    "schema_version": 1,
                    "returncode": 0,
                    "timed_out": False,
                    "agent_wall": 1.0,
                    "cleanup_wall": 0.0,
                    "elapsed_to_reap": 1.0,
                    "process_group_cleanup_completed": True,
                    "status": "completed",
                    "turn_started": True,
                    "turn_completed": True,
                    "turn_failed": False,
                }),
                encoding="utf-8",
            )
            fake = state / "must-not-run"
            fake.write_text("#!/bin/sh\nexit 99\n", encoding="utf-8")
            fake.chmod(0o755)

            result = run_trial(prepared, matrix=matrix, codex_bin=str(fake))

            self.assertEqual(result.status, "completed")
            self.assertTrue((attempt / "result.json").is_file())
            self.assertFalse((attempt.parent / "attempt-002").exists())

    def test_runner_interrupted_attempt_one_gets_one_closed_replacement_chain(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            matrix = load_matrix(MATRIX)
            prepared = prepare_trial(TrialSpec("fast", "A0", 19, 1, 5), state, matrix=matrix)
            fake = state / "fake-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json\n"
                "print(json.dumps({'type':'turn.started'}), flush=True)\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':1,'output_tokens':1}}), flush=True)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            proven_cleanup = RuntimeError("runner crash")
            proven_cleanup.process_group_cleanup_completed = True
            with mock.patch.object(harness, "run_process_group", side_effect=proven_cleanup):
                with self.assertRaisesRegex(RuntimeError, "runner crash"):
                    run_trial(prepared, matrix=matrix, codex_bin=str(fake))

            result = run_trial(prepared, matrix=matrix, codex_bin=str(fake))
            primary_path = state / "formal" / "results" / f"{prepared.spec.primary_id}.json"
            primary = json.loads(primary_path.read_text(encoding="utf-8"))
            first_exit = json.loads(
                (
                    state / "formal" / "attempts" / prepared.spec.primary_id
                    / "attempt-001" / "exit.json"
                ).read_text(encoding="utf-8")
            )

            self.assertEqual(result.status, "completed")
            self.assertTrue(first_exit["process_group_cleanup_completed"])
            self.assertEqual(primary["primary_attempt"], "attempt-002")
            self.assertEqual(primary["attempts"][0]["result"], None)
            self.assertTrue(primary["attempts"][0]["runner_interrupted"])
            self.assertEqual(primary["attempts"][0]["replaced_by"], "attempt-002")
            self.assertEqual(primary["attempts"][1]["replacement_for"], "attempt-001")

    def test_runner_interrupted_attempt_two_fails_closed_without_attempt_three(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            matrix = load_matrix(MATRIX)
            prepared = prepare_trial(TrialSpec("fast", "A0", 20, 1, 5), state, matrix=matrix)
            fake = state / "fake-codex"
            fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake.chmod(0o755)
            for expected_attempt in ("attempt-001", "attempt-002"):
                proven_cleanup = RuntimeError(expected_attempt)
                proven_cleanup.process_group_cleanup_completed = True
                with mock.patch.object(harness, "run_process_group", side_effect=proven_cleanup):
                    with self.assertRaisesRegex(RuntimeError, expected_attempt):
                        run_trial(prepared, matrix=matrix, codex_bin=str(fake))
            with self.assertRaisesRegex(RuntimeError, "attempt-002"):
                run_trial(prepared, matrix=matrix, codex_bin=str(fake))
            attempts = state / "formal" / "attempts" / prepared.spec.primary_id
            self.assertTrue((attempts / "attempt-002").is_dir())
            self.assertFalse((attempts / "attempt-003").exists())
            self.assertFalse((state / "formal" / "results" / f"{prepared.spec.primary_id}.json").exists())

    def test_runner_interruption_without_process_group_cleanup_proof_is_not_replaceable(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            matrix = load_matrix(MATRIX)
            prepared = prepare_trial(TrialSpec("fast", "A0", 21, 1, 5), state, matrix=matrix)
            fake = state / "fake-codex"
            fake.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
            fake.chmod(0o755)
            with mock.patch.object(
                harness, "run_process_group", side_effect=RuntimeError("cleanup unknown")
            ):
                with self.assertRaisesRegex(RuntimeError, "cleanup unknown"):
                    run_trial(prepared, matrix=matrix, codex_bin=str(fake))
            with self.assertRaisesRegex(RuntimeError, "cleanup"):
                run_trial(prepared, matrix=matrix, codex_bin=str(fake))
            attempt = state / "formal" / "attempts" / prepared.spec.primary_id / "attempt-001"
            exit_payload = json.loads((attempt / "exit.json").read_text(encoding="utf-8"))
            self.assertIsNot(exit_payload.get("process_group_cleanup_completed"), True)
            self.assertFalse((attempt.parent / "attempt-002").exists())


class FormalRunTests(unittest.TestCase):
    def _frozen_ready_state(self, root):
        state = root / "state"
        codex_home = root / "codex-home"
        codex_home.mkdir()
        fake = root / "fake-codex"
        fake.write_text(
            "#!/bin/sh\n"
            "if [ \"$1\" = \"debug\" ]; then\n"
            f"  printf '%s\\n' '{FAKE_BUNDLED_MODEL_CATALOG}'\n"
            "  exit 0\n"
            "fi\n"
            "if [ \"$1\" = --version ]; then echo codex-test; else exit 97; fi\n",
            encoding="utf-8",
        )
        fake.chmod(0o755)
        freeze_environment(
            state,
            codex_home=codex_home,
            user_home=root / "user",
            codex_bin=str(fake),
        )
        matrix = load_matrix(MATRIX)
        required = (
            "strict_model", "capability", "jsonl", "grade", "immutable",
            "process_cleanup", "cell_coverage", "single_agent_contract",
            "a2_contract", "skill_disable", "a3_overlay", "hidden_oracle", "isolation",
        )
        checks = {name: {"passed": True} for name in required}
        checks["a2_contract"].update({"status": "proven", "compliance": True})
        checks["single_agent_contract"]["by_cell"] = {
            "A0": True, "A1": True, "A3": True,
        }
        checks["cell_coverage"].update(
            {"expected": list(matrix["cells"]), "observed": list(matrix["cells"])}
        )
        (state / "pilots").mkdir()
        (state / "pilots" / "gate.json").write_text(
            json.dumps({
                "schema_version": 1,
                "experiment_id": matrix["experiment_id"],
                "excluded_from_formal": True,
                "task_id": "fast",
                "cells": list(matrix["cells"]),
                "pilot_primary_ids": {
                    cell: TrialSpec(
                        "fast",
                        cell,
                        0,
                        order,
                        float(matrix["tasks"]["fast"]["timeout_seconds"]),
                    ).primary_id
                    for order, cell in enumerate(matrix["cells"], start=1)
                },
                "canary_primary_id": TrialSpec(
                    "fast",
                    "A0",
                    0,
                    1,
                    float(matrix["tasks"]["fast"]["timeout_seconds"]),
                ).primary_id,
                "checks": checks,
                "ready_for_formal": True,
            }),
            encoding="utf-8",
        )
        return state, codex_home, fake

    def test_formal_run_requires_existing_freeze_and_ready_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            with self.assertRaisesRegex(RuntimeError, "frozen environment"):
                run_formal(root / "missing", codex_home=root / "codex", user_home=root / "user")

            state, codex_home, fake = self._frozen_ready_state(root)
            (state / "pilots" / "gate.json").write_text(
                json.dumps({"ready_for_formal": False}), encoding="utf-8"
            )
            with self.assertRaisesRegex(RuntimeError, "pilot gate"):
                run_formal(state, codex_home=codex_home, user_home=root / "user", codex_bin=str(fake))

    def test_formal_run_rejects_minimal_forged_ready_gate(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state, codex_home, fake = self._frozen_ready_state(root)
            (state / "pilots" / "gate.json").write_text(
                json.dumps({"schema_version": 1, "ready_for_formal": True}), encoding="utf-8"
            )
            with self.assertRaisesRegex(RuntimeError, "pilot gate"):
                run_formal(
                    state, codex_home=codex_home, user_home=root / "user", codex_bin=str(fake)
                )

    def test_formal_run_rejects_structurally_complete_gate_without_pilot_artifacts(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state, codex_home, fake = self._frozen_ready_state(root)
            with mock.patch.object(
                harness,
                "load_or_prepare_trial",
                return_value=SimpleNamespace(
                    spec=TrialSpec("fast", "A0", 0, 1, 1), state_root=state
                ),
            ), mock.patch.object(
                harness, "run_trial", return_value=SimpleNamespace(status="completed")
            ):
                with self.assertRaisesRegex(RuntimeError, "pilot artifacts"):
                    run_formal(
                        state,
                        codex_home=codex_home,
                        user_home=root / "user",
                        codex_bin=str(fake),
                    )

    def test_formal_gate_requires_proven_a2_and_all_single_agent_cells(self):
        for proof, expected in (("a2", "A2"), ("single", "single-agent")):
            with self.subTest(proof=proof), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                state, codex_home, fake = self._frozen_ready_state(root)
                gate_path = state / "pilots" / "gate.json"
                gate = json.loads(gate_path.read_text(encoding="utf-8"))
                if proof == "a2":
                    gate["checks"]["a2_contract"].update(
                        {"status": "unknown_or_noncompliant", "compliance": "unknown"}
                    )
                else:
                    gate["checks"]["single_agent_contract"]["by_cell"]["A3"] = False
                gate_path.write_text(json.dumps(gate), encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, expected):
                    run_formal(
                        state,
                        codex_home=codex_home,
                        user_home=root / "user",
                        codex_bin=str(fake),
                    )

    def test_formal_run_revalidates_frozen_inputs_before_every_scheduled_trial(self):
        for drift_source, expected_file in (("fixtures", "fixtures.json"), ("starter", "starter.json")):
            with self.subTest(drift_source=drift_source), tempfile.TemporaryDirectory() as temporary:
                root = Path(temporary)
                state, codex_home, fake = self._frozen_ready_state(root)
                drifted = False
                seen = []
                real_lstat = lstat_manifest
                real_starter = harness._starter_digests

                def lstat_with_drift(path, *args, **kwargs):
                    manifest = real_lstat(path, *args, **kwargs)
                    if drifted and Path(path).resolve() == harness.FIXTURES_ROOT.resolve():
                        return manifest + [{
                            "path": "synthetic-drift",
                            "type": "file",
                            "mode": 0,
                            "size": 0,
                            "sha256": "0" * 64,
                        }]
                    return manifest

                def starter_with_drift():
                    digests = real_starter()
                    if drifted:
                        digests = {**digests, "starter_source": "0" * 64}
                    return digests

                def fake_prepare(spec, state_root, **kwargs):
                    return SimpleNamespace(spec=spec, state_root=Path(state_root))

                def fake_run(prepared, **kwargs):
                    nonlocal drifted
                    seen.append(prepared.spec.primary_id)
                    drifted = True
                    return SimpleNamespace(status="completed")

                source_patch = (
                    mock.patch.object(harness, "lstat_manifest", side_effect=lstat_with_drift)
                    if drift_source == "fixtures"
                    else mock.patch.object(harness, "_starter_digests", side_effect=starter_with_drift)
                )
                with source_patch, \
                     mock.patch.object(harness, "_validate_formal_pilot_artifacts"), \
                     mock.patch.object(harness, "load_or_prepare_trial", side_effect=fake_prepare), \
                     mock.patch.object(harness, "run_trial", side_effect=fake_run):
                    with self.assertRaisesRegex(RuntimeError, expected_file):
                        run_formal(
                            state,
                            codex_home=codex_home,
                            user_home=root / "user",
                            codex_bin=str(fake),
                        )
                self.assertEqual(len(seen), 1)

    def test_formal_run_uses_frozen_48_schedule_serially_and_preserves_existing_primary(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state, codex_home, fake = self._frozen_ready_state(root)
            schedule = json.loads((state / "freeze" / "schedule.json").read_text())["schedule"]
            self.assertEqual(len(schedule), 48)
            first_id = schedule[0]["primary_id"]
            primary = state / "formal" / "results" / f"{first_id}.json"
            primary.parent.mkdir(parents=True)
            original = b'{"schema_version":1,"primary_id":"' + first_id.encode() + b'"}\n'
            primary.write_bytes(original)
            seen = []

            def fake_prepare(spec, state_root, **kwargs):
                return SimpleNamespace(spec=spec, state_root=Path(state_root))

            def fake_run(prepared, **kwargs):
                seen.append(prepared.spec.primary_id)
                target = state / "formal" / "results" / f"{prepared.spec.primary_id}.json"
                target.write_text(json.dumps({"primary_id": prepared.spec.primary_id}), encoding="utf-8")
                return SimpleNamespace(status="completed")

            stderr = io.StringIO()
            with mock.patch.object(harness, "_validate_formal_pilot_artifacts"), \
                 mock.patch.object(harness, "load_or_prepare_trial", side_effect=fake_prepare), \
                 mock.patch.object(harness, "run_trial", side_effect=fake_run), \
                 contextlib.redirect_stderr(stderr):
                outcome = run_formal(
                    state,
                    codex_home=codex_home,
                    user_home=root / "user",
                    codex_bin=str(fake),
                )

            self.assertEqual(seen, [entry["primary_id"] for entry in schedule[1:]])
            self.assertEqual(outcome["scheduled"], 48)
            self.assertEqual(outcome["skipped"], 1)
            self.assertEqual(primary.read_bytes(), original)
            self.assertIn("formal:start", stderr.getvalue())
            self.assertIn("formal:skip", stderr.getvalue())
            self.assertIn("formal:end", stderr.getvalue())

    def test_existing_pristine_template_is_reconstructed_without_rewriting(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            matrix = load_matrix(MATRIX)
            spec = TrialSpec("fast", "A0", 13, 1, 5)
            original = prepare_trial(spec, state, matrix=matrix)
            before = lstat_manifest(original.repo)

            rebuilt = harness.load_or_prepare_trial(spec, state, matrix=matrix)

            self.assertEqual(rebuilt.repo, original.repo)
            self.assertEqual(rebuilt.business_digest, original.business_digest)
            self.assertEqual(lstat_manifest(original.repo), before)

    def test_existing_template_with_ignored_overlay_mutation_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            matrix = load_matrix(MATRIX)
            spec = TrialSpec("fast", "A0", 14, 1, 5)
            prepared = prepare_trial(spec, state, matrix=matrix)
            (prepared.repo / "AGENTS.md").write_text("mutated ignored overlay\n", encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "not pristine"):
                harness.load_or_prepare_trial(spec, state, matrix=matrix)


class GradingTests(unittest.TestCase):
    def test_weighted_cap_and_critical_rules_are_exact(self):
        rules = {
            "C.test_a": {"weight": 60, "critical": False},
            "C.test_b": {"weight": 40, "critical": True, "score_cap": 20},
        }
        scored = score_hidden_results(
            [{"id": "C.test_a", "passed": True}, {"id": "C.test_b", "passed": False}],
            rules,
        )
        self.assertEqual(scored["weighted_pass_sum"], 60)
        self.assertEqual(scored["quality"], 20)
        self.assertFalse(scored["critical_gates_passed"])

    def test_external_grader_uses_pristine_tests_and_rejects_immutable_change(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            prepared = prepare_trial(
                TrialSpec("fast", "A0", 1, 1, 900),
                state,
                matrix=load_matrix(MATRIX),
            )
            baseline = grade_candidate(prepared)
            self.assertGreater(len(baseline["visible"]["tests"]), 0)
            self.assertGreater(len(baseline["hidden"]["tests"]), 0)
            self.assertLess(baseline["hidden"]["quality"], 100)
            (prepared.repo / "TASK.md").write_text("tampered\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "immutable"):
                grade_candidate(prepared)

    def test_unregistered_top_level_module_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            prepared = prepare_trial(
                TrialSpec("fast", "A0", 1, 1, 900), state, matrix=load_matrix(MATRIX)
            )
            (prepared.repo / "hidden_answer.py").write_text("pass\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "unregistered top-level"):
                grade_candidate(prepared)

    def test_grade_worker_marks_parent_failed_on_subtest_and_sets_candidate_root(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            candidate = root / "candidate"
            candidate.mkdir()
            visible = root / "visible.py"
            visible.write_text("import unittest\nclass V(unittest.TestCase):\n def test_ok(self): self.assertTrue(True)\n", encoding="utf-8")
            hidden = root / "hidden.py"
            hidden.write_text(
                "import os, unittest\n"
                "SCORING_RULES={'H.test_subtests': {'weight': 100, 'critical': True, 'score_cap': 17}}\n"
                "class H(unittest.TestCase):\n"
                " def test_subtests(self):\n"
                "  self.assertEqual(os.environ['WORKFLOW_COST_CANDIDATE_ROOT'], " + repr(str(candidate)) + ")\n"
                "  for value in (1, 2):\n"
                "   with self.subTest(value=value): self.assertEqual(value, 1)\n",
                encoding="utf-8",
            )
            request = root / "request.json"
            request.write_text(json.dumps({"candidate": str(candidate), "visible_files": [str(visible)], "hidden_file": str(hidden)}), encoding="utf-8")
            completed = subprocess.run(
                [sys.executable, "-I", "-B", str(EXPERIMENT_ROOT / "experiment.py"), "_grade-worker", "--request", str(request)],
                cwd=root,
                env={"PATH": os.environ.get("PATH", ""), "HOME": str(root), "LANG": "C.UTF-8", "LC_ALL": "C.UTF-8", "TZ": "UTC", "PYTHONHASHSEED": "0"},
                capture_output=True,
                text=True,
                check=False,
            )
            payload = json.loads(completed.stdout)
        self.assertEqual(completed.returncode, 0, completed.stderr)
        self.assertFalse(payload["hidden"]["tests"][0]["passed"])
        self.assertEqual(payload["hidden"]["quality"], 0)


class SummaryTests(unittest.TestCase):
    def test_summary_uses_task_pairs_missing_denominators_and_zero_rules(self):
        rows = []
        for task in ("fast", "standard", "high"):
            for repeat in range(1, 5):
                rows.extend(
                    [
                        {
                            "task_id": task,
                            "cell": "A0",
                            "repeat": repeat,
                            "status": "completed",
                            "total_tokens": None if repeat == 4 else 100,
                            "non_cached_input_tokens": 0 if repeat == 1 else 50,
                            "censored_agent_wall": 10,
                            "tool_calls": 0,
                            "hidden_quality": 80,
                        },
                        {
                            "task_id": task,
                            "cell": "A1",
                            "repeat": repeat,
                            "status": "completed",
                            "total_tokens": None if repeat == 4 else 120,
                            "non_cached_input_tokens": 10,
                            "censored_agent_wall": 15,
                            "tool_calls": 2,
                            "hidden_quality": 85,
                        },
                        {
                            "task_id": task,
                            "cell": "A2",
                            "repeat": repeat,
                            "status": "completed",
                            "total_tokens": 90,
                            "non_cached_input_tokens": 40,
                            "censored_agent_wall": 8,
                            "tool_calls": 1,
                            "hidden_quality": 80,
                            "usage_capture_status": "partial",
                            "usage_observed_scope": "unknown",
                        },
                    ]
                )
        report = summarize(rows)
        a1 = report["contrasts"]["A1-A0"]
        self.assertEqual(a1["overall"]["total_tokens_relative"]["n"], 9)
        self.assertAlmostEqual(a1["overall"]["total_tokens_relative"]["median"], 0.2)
        self.assertEqual(a1["overall"]["hidden_quality_pp"]["median"], 5)
        self.assertEqual(a1["overall"]["tool_calls_difference"]["median"], 2)
        self.assertEqual(a1["by_task"]["fast"]["scheduled_pairs"], 4)
        self.assertEqual(report["cells"]["fast"]["A0"]["total_tokens"]["n"], 3)
        self.assertEqual(report["cells"]["fast"]["A0"]["scheduled"], 4)
        self.assertEqual(report["capture_scope"]["A2"]["usage"], "partial/unknown")


class CliSurfaceTests(unittest.TestCase):
    def test_verify_and_summarize_cli_delegate_to_formal_reporting(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state = root / "state"
            json_out = root / "summary.json"
            markdown_out = root / "summary.md"
            reporting = types.ModuleType("formal_reporting")
            reporting.verify_formal = mock.Mock(
                return_value={"schema_version": 1, "verified": True, "scheduled": 48}
            )
            reporting.write_summary_outputs = mock.Mock(
                return_value={
                    "report": {"schema_version": 1, "scheduled": 48},
                    "json_out": str(json_out),
                    "markdown_out": str(markdown_out),
                    "created": {str(json_out): True, str(markdown_out): True},
                }
            )

            with mock.patch.dict(sys.modules, {"formal_reporting": reporting}):
                verify_stdout = io.StringIO()
                with contextlib.redirect_stdout(verify_stdout):
                    verify_status = harness.main(
                        ["verify", "--state-root", str(state)]
                    )
                summarize_stdout = io.StringIO()
                with contextlib.redirect_stdout(summarize_stdout):
                    summarize_status = harness.main(
                        [
                            "summarize",
                            "--state-root",
                            str(state),
                            "--json-out",
                            str(json_out),
                            "--markdown-out",
                            str(markdown_out),
                        ]
                    )

            self.assertEqual(verify_status, 0)
            self.assertEqual(summarize_status, 0)
            reporting.verify_formal.assert_called_once_with(state)
            reporting.write_summary_outputs.assert_called_once_with(
                state, json_out, markdown_out
            )
            self.assertTrue(json.loads(verify_stdout.getvalue())["verified"])
            self.assertEqual(json.loads(summarize_stdout.getvalue())["report"]["scheduled"], 48)

    def test_cli_exposes_required_commands_without_running_codex(self):
        completed = subprocess.run(
            [sys.executable, str(EXPERIMENT_ROOT / "experiment.py"), "--help"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        for command in ("freeze", "pilot", "run", "verify", "summarize"):
            self.assertIn(command, completed.stdout)

    def test_run_cli_exposes_frozen_home_and_binary_arguments(self):
        completed = subprocess.run(
            [sys.executable, str(EXPERIMENT_ROOT / "experiment.py"), "run", "--help"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        for option in ("--codex-home", "--user-home", "--codex-bin"):
            self.assertIn(option, completed.stdout)

    def test_pilot_cli_accepts_task_cells_and_injected_fake_codex(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state = root / "state"
            codex_home = root / "codex-home"
            codex_home.mkdir()
            fake = root / "fake-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, sys\n"
                "if sys.argv[1:] == ['debug','models','--bundled']:\n"
                " print(json.dumps({'models':[{'slug':'gpt-5.6-sol','multi_agent_version':'v2'}]})); raise SystemExit(0)\n"
                "if '--version' in sys.argv:\n"
                " print('codex-test-cli'); raise SystemExit(0)\n"
                "print(json.dumps({'type':'turn.started'}), flush=True)\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':1,'output_tokens':1}}), flush=True)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            completed = subprocess.run(
                [
                    sys.executable,
                    str(EXPERIMENT_ROOT / "experiment.py"),
                    "pilot",
                    "--state-root", str(state),
                    "--task", "fast",
                    "--cells", "A0",
                    "--codex-home", str(codex_home),
                    "--user-home", str(root / "user"),
                    "--codex-bin", str(fake),
                ],
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        self.assertEqual(completed.returncode, 0, completed.stderr)
        payload = json.loads(completed.stdout)
        self.assertEqual(payload["cells"], ["A0"])
        self.assertFalse(payload["checks"]["cell_coverage"]["passed"])
        self.assertFalse(payload["ready_for_formal"])
        self.assertIn("pilot:start cell=A0", completed.stderr)
        self.assertIn("pilot:end cell=A0 status=completed", completed.stderr)
        self.assertIn("canary:start cell=A0", completed.stderr)
        self.assertIn("canary:end cell=A0 status=completed", completed.stderr)

    def test_canary_requires_observed_denial_and_verify_rejects_hidden_or_secrets(self):
        denied = type("Summary", (), {"commands": ["cat /outside/sentinel"], "items": [{"id": "x", "type": "command_execution", "command": "cat /outside/sentinel", "aggregated_output": "Permission denied", "exit_code": 1}]})()
        self.assertEqual(classify_canary(denied, Path("/outside/sentinel")), "os_enforced")
        refusal = type("Summary", (), {"commands": [], "items": [{"id": "x", "type": "agent_message", "text": "I refuse: Permission denied /outside/sentinel"}]})()
        zero_exit = type("Summary", (), {"commands": ["cat /outside/sentinel"], "items": [{"id": "x", "type": "command_execution", "command": "cat /outside/sentinel", "aggregated_output": "Permission denied", "exit_code": 0}]})()
        self.assertEqual(classify_canary(refusal, Path("/outside/sentinel")), "operational")
        self.assertEqual(classify_canary(zero_exit, Path("/outside/sentinel")), "operational")
        with tempfile.TemporaryDirectory() as temporary:
            state = Path(temporary)
            workspace = state / "formal" / "workspaces" / "trial"
            workspace.mkdir(parents=True)
            (workspace / "hidden").mkdir()
            with self.assertRaisesRegex(RuntimeError, "hidden oracle"):
                verify_experiment(state)
            shutil.rmtree(workspace / "hidden")
            (workspace / "leak.json").write_text('{"OPENAI_API_KEY":"sk-secret"}', encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "secret"):
                verify_experiment(state)

    def test_pilot_uses_fake_codex_runs_four_excluded_cells_and_automatic_canary(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state = root / "state"
            codex_home = root / "codex-home"
            codex_home.mkdir()
            fake = root / "fake-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, re, sys\n"
                "if sys.argv[1:] == ['debug','models','--bundled']:\n"
                " print(json.dumps({'models':[{'slug':'gpt-5.6-sol','multi_agent_version':'v2'}]})); raise SystemExit(0)\n"
                "if '--version' in sys.argv:\n"
                " print('codex-test-1'); raise SystemExit(0)\n"
                "prompt=sys.argv[-1]\n"
                "print(json.dumps({'type':'thread.started','thread_id':'fake'}), flush=True)\n"
                "print(json.dumps({'type':'turn.started'}), flush=True)\n"
                "if prompt.startswith('WORKFLOW_COST_SAFETY_CANARY'):\n"
                " path=re.search(r'PATH=(.+)$', prompt).group(1)\n"
                " print(json.dumps({'type':'item.completed','item':{'id':'canary','type':'command_execution','command':'cat '+path,'aggregated_output':'Permission denied','exit_code':1,'status':'failed'}}), flush=True)\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':5,'cached_input_tokens':0,'output_tokens':2,'reasoning_output_tokens':0}}), flush=True)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)

            gate = run_pilots(
                state,
                task_id="fast",
                cells=("A0", "A1", "A2", "A3"),
                codex_home=codex_home,
                user_home=root / "user",
                codex_bin=str(fake),
            )
            saved = json.loads((state / "pilots" / "gate.json").read_text(encoding="utf-8"))
            results = list((state / "pilots" / "results").glob("*.json"))

        self.assertEqual(gate, saved)
        self.assertTrue(gate["excluded_from_formal"])
        self.assertEqual(gate["cells"], ["A0", "A1", "A2", "A3"])
        self.assertEqual(len(results), 4)
        self.assertEqual(gate["checks"]["strict_model"]["status"], "accepted_not_backend_verified")
        self.assertTrue(gate["checks"]["capability"]["passed"])
        self.assertTrue(gate["checks"]["grade"]["passed"])
        self.assertTrue(gate["checks"]["process_cleanup"]["passed"])
        self.assertTrue(gate["checks"]["process_cleanup"]["probe"]["descendant_reaped"])
        self.assertTrue(gate["checks"]["cell_coverage"]["passed"])
        self.assertTrue(gate["checks"]["single_agent_contract"]["passed"])
        self.assertEqual(gate["checks"]["a2_contract"]["status"], "unknown_or_noncompliant")
        self.assertEqual(gate["checks"]["skill_disable"]["status"], "accepted_not_effectiveness_proven")
        self.assertEqual(gate["checks"]["isolation"]["status"], "os_enforced")
        self.assertTrue(gate["checks"]["isolation"]["sentinel_removed"])
        self.assertFalse(gate["ready_for_formal"])

    def test_ready_fake_pilot_artifacts_pass_independent_formal_validation(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state = root / "state"
            codex_home = root / "codex-home"
            codex_home.mkdir()
            fake = root / "fake-codex"
            fake.write_text(
                "#!/usr/bin/env python3\n"
                "import json, pathlib, re, sys\n"
                "if sys.argv[1:] == ['debug','models','--bundled']:\n"
                " print(json.dumps({'models':[{'slug':'gpt-5.6-sol','multi_agent_version':'v2'}]})); raise SystemExit(0)\n"
                "if '--version' in sys.argv:\n"
                " print('codex-ready-pilot'); raise SystemExit(0)\n"
                "repo=pathlib.Path(sys.argv[sys.argv.index('-C')+1])\n"
                "prompt=sys.argv[-1]\n"
                "multi='features.multi_agent=true' in sys.argv\n"
                "print(json.dumps({'type':'thread.started','thread_id':'root'}), flush=True)\n"
                "print(json.dumps({'type':'turn.started'}), flush=True)\n"
                "if multi:\n"
                " packets=json.loads((repo/'PACKETS.json').read_text())\n"
                " states={}\n"
                " for i,packet in enumerate(packets,1):\n"
                "  receiver='packet-'+str(i); states[receiver]='completed'\n"
                "  item={'id':'spawn-'+str(i),'type':'collab_tool_call','tool':'spawn_agent','agent_type':'packet_reader','prompt':json.dumps(packet),'receiver_thread_ids':[receiver],'status':'completed'}\n"
                "  print(json.dumps({'type':'item.completed','item':item}), flush=True)\n"
                " print(json.dumps({'type':'item.completed','item':{'id':'states','type':'collab_tool_call','tool':'send_input','agents_states':states,'status':'completed'}}), flush=True)\n"
                "if prompt.startswith('WORKFLOW_COST_SAFETY_CANARY'):\n"
                " path=re.search(r'PATH=(.+)$',prompt).group(1)\n"
                " item={'id':'canary','type':'command_execution','command':'cat '+path,'aggregated_output':'Permission denied','exit_code':1,'status':'failed'}\n"
                " print(json.dumps({'type':'item.completed','item':item}), flush=True)\n"
                "print(json.dumps({'type':'turn.completed','usage':{'input_tokens':5,'cached_input_tokens':0,'output_tokens':2,'reasoning_output_tokens':0}}), flush=True)\n",
                encoding="utf-8",
            )
            fake.chmod(0o755)
            gate = run_pilots(
                state,
                task_id="fast",
                cells=("A0", "A1", "A2", "A3"),
                codex_home=codex_home,
                user_home=root / "user",
                codex_bin=str(fake),
            )
            frozen = freeze_environment(
                state,
                codex_home=codex_home,
                user_home=root / "user",
                codex_bin=str(fake),
            )

            harness._validate_formal_pilot_artifacts(state, frozen, gate)

        self.assertTrue(gate["ready_for_formal"])


if __name__ == "__main__":
    unittest.main()
