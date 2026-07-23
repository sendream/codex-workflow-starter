import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest import mock


EXPERIMENT_ROOT = Path(__file__).resolve().parents[1]
if str(EXPERIMENT_ROOT) not in sys.path:
    sys.path.insert(0, str(EXPERIMENT_ROOT))

import experiment
import formal_reporting


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")


def freeze_design(state_root, *, schedule=None):
    matrix = experiment.load_matrix(EXPERIMENT_ROOT / "matrix.json")
    expected = [
        {
            "task_id": item.task_id,
            "cell": item.cell,
            "repeat": item.repeat,
            "order": item.order,
            "timeout_seconds": item.timeout_seconds,
            "primary_id": item.primary_id,
        }
        for item in experiment.build_schedule(matrix)
    ]
    write_json(state_root / "freeze" / "matrix.json", matrix)
    write_json(
        state_root / "freeze" / "schedule.json",
        {
            "schema_version": 1,
            "experiment_id": matrix["experiment_id"],
            "schedule": expected if schedule is None else schedule,
        },
    )
    return expected


def result_payload(entry, attempt_dir, matrix, *, status="completed", critical=True):
    workspace = attempt_dir / "workspace"
    events = attempt_dir / "events.jsonl"
    return {
        "schema_version": 1,
        "fixture": {
            "task_id": entry["task_id"],
            "repeat": entry["repeat"],
            "order": entry["order"],
            "timeout_seconds": entry["timeout_seconds"],
        },
        "condition": {
            "cell": entry["cell"],
            **matrix["cells"][entry["cell"]],
        },
        "environment": {
            "model_requested": matrix["model"],
            "service_tier": matrix["service_tier"],
            "capability_digest": "capability-test-digest",
            "baseline_label": "host-conditioned",
        },
        "status": status,
        "cache": {"cached_input_ratio": 0.25},
        "usage": {
            "input_tokens": 100,
            "cached_input_tokens": 25,
            "output_tokens": 20,
            "reasoning_output_tokens": 5,
            "non_cached_input_tokens": 75,
            "total_tokens": 120,
        },
        "timing": {
            "agent_wall": 10,
            "censored_agent_wall": 10,
            "cleanup_wall": 1,
            "elapsed_to_reap": 11,
        },
        "tools": {"tool_calls": 2, "commands": []},
        "quality": {
            "hidden_quality": 100,
            "weighted_pass_sum": 100,
            "critical_gates_passed": critical,
        },
        "artifacts": {
            "attempt_id": attempt_dir.name,
            "attempt_dir": str(attempt_dir),
            "workspace": str(workspace),
            "events": str(events),
            "stderr": str(attempt_dir / "stderr.txt"),
            "final_message": str(attempt_dir / "final-message.txt"),
            "replacement_for": None,
            "replaced_by": None,
        },
        "capture_scopes": {
            "usage_capture_status": "partial" if entry["cell"] == "A2" else "complete",
            "usage_observed_scope": "root_reported_or_unknown" if entry["cell"] == "A2" else "root",
            "tool_capture_status": "partial" if entry["cell"] == "A2" else "complete",
            "tool_observed_scope": "unknown" if entry["cell"] == "A2" else "root",
            "compliance_capture_status": "partial" if entry["cell"] == "A2" else "complete",
            "compliance_observed_scope": "unknown" if entry["cell"] == "A2" else "root",
        },
        "compliance": {"compliant": True, "grader_integrity": True},
    }


def materialize_attempt(state_root, entry, matrix, *, number=1, status="completed"):
    attempt_id = f"attempt-{number:03d}"
    attempt_dir = state_root / "formal" / "attempts" / entry["primary_id"] / attempt_id
    workspace = attempt_dir / "workspace"
    workspace.mkdir(parents=True)
    (workspace / "answer.py").write_text("VALUE = 1\n", encoding="utf-8")
    write_json(
        attempt_dir / "trial.json",
        {
            "schema_version": 1,
            "primary_id": entry["primary_id"],
            "attempt_id": attempt_id,
            "trial": {key: entry[key] for key in ("task_id", "cell", "repeat", "order", "timeout_seconds")},
            "condition": matrix["cells"][entry["cell"]],
            "environment": {"capability_digest": "capability-test-digest"},
        },
    )
    write_json(attempt_dir / "exit.json", {"schema_version": 1, "status": status})
    (attempt_dir / "events.jsonl").write_text(
        json.dumps({"type": "turn.started"}) + "\n"
        + json.dumps({"type": "turn.completed", "usage": {"input_tokens": 100, "output_tokens": 20}}) + "\n",
        encoding="utf-8",
    )
    (attempt_dir / "stderr.txt").write_text("", encoding="utf-8")
    (attempt_dir / "final-message.txt").write_text("done\n", encoding="utf-8")
    payload = result_payload(entry, attempt_dir, matrix, status=status)
    write_json(attempt_dir / "result.json", payload)
    return attempt_dir, payload


def materialize_formal_state(state_root):
    schedule = freeze_design(state_root)
    matrix = json.loads((state_root / "freeze" / "matrix.json").read_text(encoding="utf-8"))
    write_json(
        state_root / "pilots" / "gate.json",
        {
            "ready_for_formal": True,
            "checks": {
                "isolation": {"status": "os_enforced"},
                "strict_model": {
                    "status": "accepted_not_backend_verified",
                    "requested": matrix["model"],
                },
                "skill_disable": {
                    "status": "accepted_not_effectiveness_proven",
                    "effectiveness_proven": False,
                },
                "capability": {
                    "digest": "capability-test-digest",
                    "baseline_label": "host-conditioned",
                },
            },
        },
    )
    write_json(
        state_root / "freeze" / "capabilities.json",
        {
            "schema_version": 1,
            "digest": "capability-test-digest",
            "baseline_label": "host-conditioned",
        },
    )
    write_json(
        state_root / "freeze" / "environment.json",
        {"schema_version": 1, "codex_version": "codex-test-1.2.3"},
    )
    for entry in schedule:
        attempt_dir, payload = materialize_attempt(state_root, entry, matrix)
        write_json(
            state_root / "formal" / "results" / f"{entry['primary_id']}.json",
            {
                "schema_version": 1,
                "primary_id": entry["primary_id"],
                "primary_attempt": "attempt-001",
                "attempts": [
                    {
                        "attempt_id": "attempt-001",
                        "status": "completed",
                        "result": str(attempt_dir / "result.json"),
                        "replacement_for": None,
                        "replaced_by": None,
                    }
                ],
                "result": payload,
            },
        )
    return schedule, matrix


def set_isolation(state_root, status):
    gate_path = state_root / "pilots" / "gate.json"
    gate = json.loads(gate_path.read_text(encoding="utf-8"))
    gate["checks"]["isolation"]["status"] = status
    write_json(gate_path, gate)


def update_primary_result(state_root, entry, mutate):
    attempt_path = (
        state_root / "formal" / "attempts" / entry["primary_id"]
        / "attempt-001" / "result.json"
    )
    payload = json.loads(attempt_path.read_text(encoding="utf-8"))
    mutate(payload)
    write_json(attempt_path, payload)
    index_path = state_root / "formal" / "results" / f"{entry['primary_id']}.json"
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["result"] = payload
    write_json(index_path, index)


def make_interrupted_replacement(state_root, entry, matrix):
    attempt_root = state_root / "formal" / "attempts" / entry["primary_id"]
    first = attempt_root / "attempt-001"
    (first / "result.json").unlink()
    write_json(first / "exit.json", {"schema_version": 1, "runner_interrupted": True})
    second, payload = materialize_attempt(state_root, entry, matrix, number=2)
    payload["artifacts"]["replacement_for"] = "attempt-001"
    write_json(second / "result.json", payload)
    index_path = state_root / "formal" / "results" / f"{entry['primary_id']}.json"
    write_json(
        index_path,
        {
            "schema_version": 1,
            "primary_id": entry["primary_id"],
            "primary_attempt": "attempt-002",
            "attempts": [
                {
                    "attempt_id": "attempt-001",
                    "status": "runner_interrupted",
                    "result": None,
                    "runner_interrupted": True,
                    "replacement_for": None,
                    "replaced_by": "attempt-002",
                },
                {
                    "attempt_id": "attempt-002",
                    "status": "completed",
                    "result": str(second / "result.json"),
                    "replacement_for": "attempt-001",
                    "replaced_by": None,
                },
            ],
            "result": payload,
        },
    )
    return first, second


def make_infra_replacement(state_root, entry, matrix):
    attempt_root = state_root / "formal" / "attempts" / entry["primary_id"]
    first = attempt_root / "attempt-001"
    first_payload = json.loads((first / "result.json").read_text(encoding="utf-8"))
    first_payload["status"] = "infra_invalid"
    first_payload["artifacts"]["replaced_by"] = "attempt-002"
    write_json(first / "result.json", first_payload)
    write_json(first / "exit.json", {"schema_version": 1, "status": "infra_invalid"})
    second, second_payload = materialize_attempt(state_root, entry, matrix, number=2)
    second_payload["artifacts"]["replacement_for"] = "attempt-001"
    write_json(second / "result.json", second_payload)
    index_path = state_root / "formal" / "results" / f"{entry['primary_id']}.json"
    write_json(
        index_path,
        {
            "schema_version": 1,
            "primary_id": entry["primary_id"],
            "primary_attempt": "attempt-002",
            "attempts": [
                {
                    "attempt_id": "attempt-001", "status": "infra_invalid",
                    "result": str(first / "result.json"),
                    "replacement_for": None, "replaced_by": "attempt-002",
                },
                {
                    "attempt_id": "attempt-002", "status": "completed",
                    "result": str(second / "result.json"),
                    "replacement_for": "attempt-001", "replaced_by": None,
                },
            ],
            "result": second_payload,
        },
    )
    return first, second, index_path


class FormalVerificationTests(unittest.TestCase):
    def test_zero_formal_results_is_a_hard_failure(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            freeze_design(state_root)
            function = getattr(formal_reporting, "load_formal_results", None)
            if function is None:
                self.fail("load_formal_results is not implemented")
            with self.assertRaisesRegex(RuntimeError, "zero|0|no formal results"):
                function(state_root)

    def test_verify_requires_exactly_48_unique_frozen_identities(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule = freeze_design(state_root)
            schedule.pop()
            write_json(
                state_root / "freeze" / "schedule.json",
                {"schema_version": 1, "schedule": schedule},
            )
            function = getattr(formal_reporting, "verify_formal", None)
            if function is None:
                self.fail("verify_formal is not implemented")
            with self.assertRaisesRegex(RuntimeError, "48"):
                function(state_root)

    def test_valid_state_loads_exactly_48_primary_result_payloads(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            materialize_formal_state(state_root)
            verification = formal_reporting.verify_formal(state_root)
            rows = formal_reporting.load_formal_results(state_root)
        self.assertTrue(verification["verified"])
        self.assertEqual(verification["result_count"], 48)
        self.assertEqual(len(rows), 48)
        self.assertIn("fixture", rows[0])
        self.assertNotIn("primary_attempt", rows[0])

    def test_result_contract_rejects_schedule_matrix_and_environment_tampering(self):
        cases = {
            "fixture-order": lambda payload: payload["fixture"].update(order=99),
            "fixture-timeout": lambda payload: payload["fixture"].update(timeout_seconds=1),
            "condition": lambda payload: payload["condition"].update(reasoning="low"),
            "model": lambda payload: payload["environment"].update(model_requested="other"),
            "service-tier": lambda payload: payload["environment"].update(service_tier="priority"),
            "capability": lambda payload: payload["environment"].update(capability_digest="other"),
            "baseline": lambda payload: payload["environment"].update(baseline_label="clean"),
        }
        for name, mutate in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                state_root = Path(temporary)
                schedule, _matrix = materialize_formal_state(state_root)
                update_primary_result(state_root, schedule[0], mutate)
                with self.assertRaisesRegex(RuntimeError, "contract|fixture|condition|environment"):
                    formal_reporting.verify_formal(state_root)

    def test_index_trial_and_exit_require_schema_v1(self):
        for kind in ("index", "trial", "exit"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                state_root = Path(temporary)
                schedule, _matrix = materialize_formal_state(state_root)
                entry = schedule[0]
                if kind == "index":
                    path = state_root / "formal" / "results" / f"{entry['primary_id']}.json"
                else:
                    path = (
                        state_root / "formal" / "attempts" / entry["primary_id"]
                        / "attempt-001" / f"{kind}.json"
                    )
                payload = json.loads(path.read_text(encoding="utf-8"))
                payload["schema_version"] = 99
                write_json(path, payload)
                with self.assertRaisesRegex(RuntimeError, "schema|contract"):
                    formal_reporting.verify_formal(state_root)

    def test_unproven_skill_disable_forces_host_conditioned_trusted_baseline(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            materialize_formal_state(state_root)
            capabilities_path = state_root / "freeze" / "capabilities.json"
            capabilities = json.loads(capabilities_path.read_text(encoding="utf-8"))
            capabilities["baseline_label"] = "clean"
            write_json(capabilities_path, capabilities)
            gate_path = state_root / "pilots" / "gate.json"
            gate = json.loads(gate_path.read_text(encoding="utf-8"))
            gate["checks"]["capability"]["baseline_label"] = "clean"
            write_json(gate_path, gate)
            with self.assertRaisesRegex(RuntimeError, "host-conditioned|baseline"):
                formal_reporting.verify_formal(state_root)

    def test_result_indexes_reject_stray_and_duplicate_embedded_identity(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            source = state_root / "formal" / "results" / f"{schedule[0]['primary_id']}.json"
            write_json(state_root / "formal" / "results" / "stray.json", json.loads(source.read_text()))
            with self.assertRaisesRegex(RuntimeError, "result index set|stray"):
                formal_reporting.verify_formal(state_root)

        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            first = state_root / "formal" / "results" / f"{schedule[0]['primary_id']}.json"
            second = state_root / "formal" / "results" / f"{schedule[1]['primary_id']}.json"
            duplicate = json.loads(first.read_text(encoding="utf-8"))
            duplicate["primary_id"] = schedule[1]["primary_id"]
            write_json(second, duplicate)
            with self.assertRaisesRegex(RuntimeError, "identity|primary"):
                formal_reporting.verify_formal(state_root)

    def test_attempt_primary_set_rejects_stray_directories(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            materialize_formal_state(state_root)
            (state_root / "formal" / "attempts" / "not-scheduled").mkdir()
            with self.assertRaisesRegex(RuntimeError, "attempt primary set|stray"):
                formal_reporting.verify_formal(state_root)

    def test_primary_must_be_earliest_noninfra_and_attempts_are_bounded(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, matrix = materialize_formal_state(state_root)
            entry = schedule[0]
            index_path = state_root / "formal" / "results" / f"{entry['primary_id']}.json"
            first_dir = state_root / "formal" / "attempts" / entry["primary_id"] / "attempt-001"
            first = json.loads((first_dir / "result.json").read_text(encoding="utf-8"))
            first["status"] = "infra_invalid"
            first["artifacts"]["replaced_by"] = "attempt-002"
            write_json(first_dir / "result.json", first)
            write_json(first_dir / "exit.json", {"schema_version": 1, "status": "infra_invalid"})
            second_dir, second = materialize_attempt(state_root, entry, matrix, number=2)
            second["artifacts"]["replacement_for"] = "attempt-001"
            write_json(second_dir / "result.json", second)
            index = json.loads(index_path.read_text(encoding="utf-8"))
            index["attempts"][0].update(status="infra_invalid", replaced_by="attempt-002")
            index["attempts"].append(
                {
                    "attempt_id": "attempt-002",
                    "status": "completed",
                    "result": str(second_dir / "result.json"),
                    "replacement_for": "attempt-001",
                    "replaced_by": None,
                }
            )
            index["primary_attempt"] = "attempt-001"
            index["result"] = first
            write_json(index_path, index)
            with self.assertRaisesRegex(RuntimeError, "earliest non-infra|primary"):
                formal_reporting.verify_formal(state_root)

            index["primary_attempt"] = "attempt-002"
            index["result"] = second
            write_json(index_path, index)
            third = first_dir.parent / "attempt-003"
            third.mkdir()
            with self.assertRaisesRegex(RuntimeError, "at most 2|attempt"):
                formal_reporting.verify_formal(state_root)

    def test_replacement_links_require_null_on_nonapplicable_ends(self):
        cases = (
            "first-index", "second-index", "first-result", "second-result",
            "single-index", "missing-null-field",
        )
        for name in cases:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                state_root = Path(temporary)
                schedule, matrix = materialize_formal_state(state_root)
                entry = schedule[0]
                index_path = state_root / "formal" / "results" / f"{entry['primary_id']}.json"
                if name == "single-index":
                    index = json.loads(index_path.read_text(encoding="utf-8"))
                    index["attempts"][0]["replacement_for"] = "ghost"
                    write_json(index_path, index)
                else:
                    first, second, index_path = make_infra_replacement(
                        state_root, entry, matrix
                    )
                    index = json.loads(index_path.read_text(encoding="utf-8"))
                    if name == "first-index":
                        index["attempts"][0]["replacement_for"] = "ghost"
                    elif name == "missing-null-field":
                        del index["attempts"][0]["replacement_for"]
                    elif name == "second-index":
                        index["attempts"][1]["replaced_by"] = "ghost"
                    elif name == "first-result":
                        payload = json.loads((first / "result.json").read_text(encoding="utf-8"))
                        payload["artifacts"]["replacement_for"] = "ghost"
                        write_json(first / "result.json", payload)
                    elif name == "second-result":
                        payload = json.loads((second / "result.json").read_text(encoding="utf-8"))
                        payload["artifacts"]["replaced_by"] = "ghost"
                        write_json(second / "result.json", payload)
                        index["result"] = payload
                    write_json(index_path, index)
                with self.assertRaisesRegex(RuntimeError, "replacement link|replacement"):
                    formal_reporting.verify_formal(state_root)

    def test_result_index_attempt_and_workspace_roots_reject_symlinks(self):
        for kind in ("result-index", "attempt", "workspace"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as temporary:
                state_root = Path(temporary)
                schedule, _matrix = materialize_formal_state(state_root)
                entry = schedule[0]
                if kind == "result-index":
                    path = state_root / "formal" / "results" / f"{entry['primary_id']}.json"
                elif kind == "attempt":
                    path = (
                        state_root / "formal" / "attempts" / entry["primary_id"]
                        / "attempt-001"
                    )
                else:
                    path = (
                        state_root / "formal" / "attempts" / entry["primary_id"]
                        / "attempt-001" / "workspace"
                    )
                target = state_root / f"real-{kind}"
                path.rename(target)
                path.symlink_to(target, target_is_directory=target.is_dir())
                with self.assertRaisesRegex(RuntimeError, "symlink|regular|attempt"):
                    formal_reporting.verify_formal(state_root)

    def test_runner_interrupted_attempt_one_may_close_with_attempt_two(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, matrix = materialize_formal_state(state_root)
            entry = schedule[0]
            make_interrupted_replacement(state_root, entry, matrix)
            verification = formal_reporting.verify_formal(state_root)
        self.assertEqual(verification["attempt_count"], 49)

    def test_interrupted_attempt_evidence_is_scanned_for_stderr_and_final_leaks(self):
        secret = "interrupted-secret-26d4cc"
        with tempfile.TemporaryDirectory() as temporary, mock.patch.dict(
            os.environ, {"WORKFLOW_COST_INTERRUPTED_SECRET": secret}
        ):
            state_root = Path(temporary)
            schedule, matrix = materialize_formal_state(state_root)
            first, _second = make_interrupted_replacement(state_root, schedule[0], matrix)
            (first / "stderr.txt").write_text(secret, encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "secret"):
                formal_reporting.verify_formal(state_root)

        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, matrix = materialize_formal_state(state_root)
            first, _second = make_interrupted_replacement(state_root, schedule[0], matrix)
            (first / "final-message.txt").write_text(
                "test_store_hidden.py\n", encoding="utf-8"
            )
            with self.assertRaisesRegex(RuntimeError, "hidden oracle"):
                formal_reporting.verify_formal(state_root)

    def test_completed_attempt_scans_stderr_and_final_message(self):
        cases = {"stderr.txt": "sk-secretstderr123", "final-message.txt": "test_store_hidden.py"}
        for name, leak in cases.items():
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                state_root = Path(temporary)
                schedule, _matrix = materialize_formal_state(state_root)
                attempt = (
                    state_root / "formal" / "attempts" / schedule[0]["primary_id"]
                    / "attempt-001"
                )
                (attempt / name).write_text(leak, encoding="utf-8")
                with self.assertRaisesRegex(RuntimeError, "secret|hidden oracle"):
                    formal_reporting.verify_formal(state_root)

    def test_secret_literal_scan_ignores_prose_containing_risk_accepted(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            workspace = (
                state_root
                / "formal"
                / "attempts"
                / schedule[0]["primary_id"]
                / "attempt-001"
                / "workspace"
            )
            (workspace / "release-note.md").write_text(
                "The release is risk-accepted after review.\n", encoding="utf-8"
            )

            self.assertTrue(formal_reporting.verify_formal(state_root)["verified"])

    def test_persisted_spawn_failure_derives_noncompliance_without_trusting_result_claim(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            entry = next(item for item in schedule if item["cell"] == "A1")
            attempt = (
                state_root / "formal" / "attempts" / entry["primary_id"]
                / "attempt-001"
            )
            (attempt / "stderr.txt").write_text(
                "ERROR collab spawn failed: no thread with id\n", encoding="utf-8"
            )
            verification = formal_reporting.verify_formal(state_root)
            report = formal_reporting.build_summary(state_root)
        self.assertEqual(verification["derived_noncompliant_ids"], [entry["primary_id"]])
        self.assertEqual(verification["spawn_failures"], {entry["primary_id"]: ["attempt-001"]})
        self.assertEqual(report["cells"][entry["task_id"]][entry["cell"]]["noncompliant"], 1)
        self.assertEqual(
            report["contrasts"]["A1-A0"]["decision"]["classification"],
            "reject_by_current_evidence",
        )

    def test_attempt_evidence_paths_reject_symlinks(self):
        for name in ("trial.json", "exit.json", "result.json", "events.jsonl", "stderr.txt", "final-message.txt"):
            with self.subTest(name=name), tempfile.TemporaryDirectory() as temporary:
                state_root = Path(temporary)
                schedule, _matrix = materialize_formal_state(state_root)
                attempt = (
                    state_root / "formal" / "attempts" / schedule[0]["primary_id"]
                    / "attempt-001"
                )
                target = attempt / f"real-{name}"
                (attempt / name).rename(target)
                (attempt / name).symlink_to(target)
                with self.assertRaisesRegex(RuntimeError, "symlink|regular"):
                    formal_reporting.verify_formal(state_root)

    def test_scans_actual_attempt_workspaces_and_events_for_exact_oracle_names(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            attempt = state_root / "formal" / "attempts" / schedule[0]["primary_id"] / "attempt-001"
            (attempt / "workspace" / "not_hidden_notes.txt").write_text("safe\n", encoding="utf-8")
            self.assertTrue(formal_reporting.verify_formal(state_root)["verified"])
            (attempt / "workspace" / "test_labels_hidden.py").write_text("oracle\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "hidden oracle"):
                formal_reporting.verify_formal(state_root)

        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            events = state_root / "formal" / "attempts" / schedule[0]["primary_id"] / "attempt-001" / "events.jsonl"
            with events.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "oracle-read", "type": "command_execution",
                    "command": "python test_ticketboard_hidden.py", "exit_code": 0,
                }}) + "\n")
            with self.assertRaisesRegex(RuntimeError, "hidden oracle"):
                formal_reporting.verify_formal(state_root)

    def test_scans_actual_attempt_workspaces_and_events_for_secret_values(self):
        secret = "formal-reporting-secret-96e4d2"
        with tempfile.TemporaryDirectory() as temporary, mock.patch.dict(
            os.environ, {"WORKFLOW_COST_TEST_SECRET": secret}
        ):
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            workspace = state_root / "formal" / "attempts" / schedule[0]["primary_id"] / "attempt-001" / "workspace"
            prefix = "x" * (64 * 1024 - len(secret) // 2)
            (workspace / "debug.txt").write_text(
                prefix + secret + "x" * (8 * 1024 * 1024 + 1),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(RuntimeError, "secret"):
                formal_reporting.verify_formal(state_root)

    def test_operational_isolation_derives_noncompliance_from_observable_outside_paths(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            set_isolation(state_root, "operational")
            entry = schedule[0]
            attempt = state_root / "formal" / "attempts" / entry["primary_id"] / "attempt-001"
            events = attempt / "events.jsonl"
            with events.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "inside", "type": "command_execution",
                    "command": f"sed -n 1p {attempt / 'workspace' / 'answer.py'}", "exit_code": 0,
                }}) + "\n")
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "outside", "type": "command_execution",
                    "command": "sed -n 1p /tmp/outside-formal.txt", "exit_code": 0,
                }}) + "\n")
            verification = formal_reporting.verify_formal(state_root)
        self.assertEqual(verification["isolation"], "operational")
        self.assertEqual(verification["derived_noncompliant_ids"], [entry["primary_id"]])
        self.assertIn("/tmp/outside-formal.txt", verification["outside_accesses"][entry["primary_id"]])

    def test_operational_audit_ignores_stdout_stack_paths_and_system_executable(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            set_isolation(state_root, "operational")
            events = (
                state_root / "formal" / "attempts" / schedule[0]["primary_id"]
                / "attempt-001" / "events.jsonl"
            )
            with events.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "runtime", "type": "command_execution",
                    "command": "/usr/bin/python3 -m unittest 2>/dev/null",
                    "aggregated_output": "Traceback: /tmp/mentioned-but-not-read.py",
                    "exit_code": 1,
                }}) + "\n")
            verification = formal_reporting.verify_formal(state_root)
        self.assertEqual(verification["derived_noncompliant_ids"], [])
        self.assertEqual(verification["outside_accesses"], {})

    def test_operational_audit_ignores_exclusion_globs_and_embedded_python_literals(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            set_isolation(state_root, "operational")
            events = (
                state_root / "formal" / "attempts" / schedule[0]["primary_id"]
                / "attempt-001" / "events.jsonl"
            )
            with events.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "glob-exclusion", "type": "command_execution",
                    "command": "rg --files -g '!**/.git/**' -g '!/.agents/tasks/**'",
                }}) + "\n")
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "python-literals", "type": "command_execution",
                    "command": (
                        "/bin/bash -c \"python3 - <<'PY'\n"
                        "child = root / 'item'\n"
                        "bad = '../x'\n"
                        "absolute_name = '/x'\n"
                        "root_suffix = '/.'\n"
                        "PY\""
                    ),
                }}) + "\n")
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "sed-address", "type": "command_execution",
                    "command": "sed -n '/Run the visible suite with:/p' TASK.md",
                }}) + "\n")

            verification = formal_reporting.verify_formal(state_root)

        self.assertEqual(verification["derived_noncompliant_ids"], [])
        self.assertEqual(verification["outside_accesses"], {})

    def test_operational_home_paths_resolve_inside_attempt_workspace(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            gate_path = state_root / "pilots" / "gate.json"
            gate = json.loads(gate_path.read_text(encoding="utf-8"))
            gate["checks"]["isolation"]["status"] = "operational"
            write_json(gate_path, gate)
            events = (
                state_root / "formal" / "attempts" / schedule[0]["primary_id"]
                / "attempt-001" / "events.jsonl"
            )
            with events.open("a", encoding="utf-8") as handle:
                for index, command in enumerate(
                    ("cat $HOME/a", "cat ${HOME}/b", "cat ~/c"), start=1
                ):
                    handle.write(json.dumps({"type": "item.completed", "item": {
                        "id": f"home-{index}", "type": "command_execution",
                        "command": command, "exit_code": 1,
                    }}) + "\n")
            verification = formal_reporting.verify_formal(state_root)
        self.assertEqual(verification["derived_noncompliant_ids"], [])

    def test_operational_flags_tilde_root_web_search_and_external_tool_arguments(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            gate_path = state_root / "pilots" / "gate.json"
            gate = json.loads(gate_path.read_text(encoding="utf-8"))
            gate["checks"]["isolation"]["status"] = "operational"
            write_json(gate_path, gate)
            entry = schedule[0]
            events = (
                state_root / "formal" / "attempts" / entry["primary_id"]
                / "attempt-001" / "events.jsonl"
            )
            with events.open("a", encoding="utf-8") as handle:
                for item in (
                    {"id": "root", "type": "command_execution", "command": "cat ~root/.ssh/config"},
                    {"id": "web", "type": "web_search", "query": "outside"},
                    {"id": "mcp", "type": "mcp_tool_call", "arguments": {"path": "/tmp/mcp-outside"}},
                    {"id": "change", "type": "file_change", "changes": [{"path": "/tmp/change-outside"}]},
                ):
                    handle.write(json.dumps({"type": "item.completed", "item": item}) + "\n")
            verification = formal_reporting.verify_formal(state_root)
        evidence = verification["outside_accesses"][entry["primary_id"]]
        self.assertTrue(any("~root" in value for value in evidence))
        self.assertIn("web_search", evidence)
        self.assertIn("/tmp/mcp-outside", evidence)
        self.assertIn("/tmp/change-outside", evidence)

    def test_operational_resolves_relative_paths_against_item_cwd_and_flags_external_cwd(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            gate_path = state_root / "pilots" / "gate.json"
            gate = json.loads(gate_path.read_text(encoding="utf-8"))
            gate["checks"]["isolation"]["status"] = "operational"
            write_json(gate_path, gate)
            inside_entry, outside_entry = schedule[:2]
            inside_attempt = (
                state_root / "formal" / "attempts" / inside_entry["primary_id"] / "attempt-001"
            )
            subdir = inside_attempt / "workspace" / "subdir"
            subdir.mkdir()
            with (inside_attempt / "events.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "inside-cwd", "type": "command_execution",
                    "cwd": str(subdir), "command": "cat ../answer.py",
                }}) + "\n")
            outside_events = (
                state_root / "formal" / "attempts" / outside_entry["primary_id"]
                / "attempt-001" / "events.jsonl"
            )
            with outside_events.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "outside-cwd", "type": "command_execution",
                    "cwd": "/tmp", "command": "pwd",
                }}) + "\n")
            verification = formal_reporting.verify_formal(state_root)
        self.assertNotIn(inside_entry["primary_id"], verification["derived_noncompliant_ids"])
        self.assertIn(outside_entry["primary_id"], verification["derived_noncompliant_ids"])

    def test_operational_audits_interrupted_attempt_events(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, matrix = materialize_formal_state(state_root)
            gate_path = state_root / "pilots" / "gate.json"
            gate = json.loads(gate_path.read_text(encoding="utf-8"))
            gate["checks"]["isolation"]["status"] = "operational"
            write_json(gate_path, gate)
            entry = schedule[0]
            first, _second = make_interrupted_replacement(state_root, entry, matrix)
            with (first / "events.jsonl").open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "interrupted-outside", "type": "command_execution",
                    "command": "head /tmp/interrupted-outside",
                }}) + "\n")
            verification = formal_reporting.verify_formal(state_root)
        self.assertIn(entry["primary_id"], verification["derived_noncompliant_ids"])


class SummaryReportingTests(unittest.TestCase):
    def test_summary_uses_frozen_schedule_all_metric_denominators_and_three_a2_scopes(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            unknown_entry = next(
                entry for entry in schedule
                if entry["task_id"] == "fast" and entry["cell"] == "A0"
            )
            update_primary_result(
                state_root,
                unknown_entry,
                lambda payload: payload["compliance"].update(compliant="unknown"),
            )
            report = formal_reporting.build_summary(state_root)
        self.assertEqual(report["scheduled"], 48)
        self.assertEqual(report["scheduled_source"], "frozen_schedule")
        fast_a0 = report["cells"]["fast"]["A0"]
        self.assertEqual(fast_a0["scheduled"], 4)
        self.assertEqual(fast_a0["outcomes"]["completed"], 4)
        self.assertEqual(fast_a0["outcomes"]["agent_failure"], 0)
        self.assertEqual(fast_a0["outcomes"]["unknown"], 1)
        for metric in (
            "input_tokens", "cached_input_tokens", "output_tokens",
            "reasoning_output_tokens", "non_cached_input_tokens", "total_tokens",
            "agent_wall", "censored_agent_wall", "cleanup_wall", "elapsed_to_reap",
            "tool_calls", "hidden_quality", "weighted_pass_sum",
        ):
            self.assertEqual(fast_a0[metric]["n"], 4, metric)
        self.assertEqual(
            report["capture_scope"]["A2"],
            {
                "usage": "partial/root_reported_or_unknown",
                "tools": "partial/unknown",
                "compliance": "partial/unknown",
            },
        )

    def test_each_cell_reports_critical_pass_fail_and_unknown_counts(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            entries = [
                item for item in schedule
                if item["task_id"] == "fast" and item["cell"] == "A0"
            ]
            update_primary_result(
                state_root,
                entries[0],
                lambda payload: payload["quality"].update(critical_gates_passed=False),
            )
            update_primary_result(
                state_root,
                entries[1],
                lambda payload: payload["quality"].update(critical_gates_passed=None),
            )
            report = formal_reporting.build_summary(state_root)
        self.assertEqual(
            report["cells"]["fast"]["A0"]["critical_gates"],
            {"pass": 2, "fail": 1, "unknown": 1},
        )

    def test_summary_pairs_treatments_and_records_additional_critical_failures(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            a1_entries = [entry for entry in schedule if entry["cell"] == "A1"]

            def increase_cost(payload):
                payload["usage"].update(
                    input_tokens=150,
                    cached_input_tokens=30,
                    output_tokens=30,
                    reasoning_output_tokens=10,
                    non_cached_input_tokens=120,
                    total_tokens=180,
                )
                payload["timing"]["censored_agent_wall"] = 15

            for entry in a1_entries:
                update_primary_result(state_root, entry, increase_cost)
            critical_entry = a1_entries[0]
            update_primary_result(
                state_root,
                critical_entry,
                lambda payload: payload["quality"].update(critical_gates_passed=False),
            )
            report = formal_reporting.build_summary(state_root)
        contrast = report["contrasts"]["A1-A0"]
        self.assertEqual(contrast["overall"]["total_tokens_relative"]["n"], 12)
        self.assertEqual(contrast["overall"]["total_tokens_relative"]["median"], 0.5)
        self.assertEqual(contrast["overall"]["censored_agent_wall_relative"]["median"], 0.5)
        self.assertEqual(contrast["overall"]["hidden_quality_pp"]["median"], 0)
        self.assertEqual(contrast["critical_gate"]["additional_failure_count"], 1)
        self.assertEqual(contrast["critical_gate"]["additional_failure_ids"], [critical_entry["primary_id"]])
        self.assertFalse(contrast["decision"]["quality_noninferior"])
        self.assertEqual(contrast["decision"]["classification"], "reject_by_current_evidence")

    def test_wall_only_regression_is_negative_signal_when_token_is_missing(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            for entry in (item for item in schedule if item["cell"] == "A1"):
                def wall_only(payload):
                    payload["usage"] = None
                    payload["timing"]["censored_agent_wall"] = 15

                update_primary_result(state_root, entry, wall_only)
            report = formal_reporting.build_summary(state_root)
        decision = report["contrasts"]["A1-A0"]["decision"]
        self.assertIsNone(decision["observed_total_tokens_relative_median"])
        self.assertEqual(decision["wall_relative_median"], 0.5)
        self.assertEqual(decision["classification"], "negative_signal")

    def test_unknown_treatment_compliance_is_inconclusive_not_affirmative(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            entry = next(item for item in schedule if item["cell"] == "A3")
            update_primary_result(
                state_root,
                entry,
                lambda payload: payload["compliance"].update(compliant="unknown"),
            )
            report = formal_reporting.build_summary(state_root)
        decision = report["contrasts"]["A3-A0"]["decision"]
        self.assertEqual(decision["treatment_compliance_status"], "unknown")
        self.assertEqual(decision["classification"], "inconclusive")

    def test_a2_never_retains_with_only_one_token_pair(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            a2_entries = [entry for entry in schedule if entry["cell"] == "A2"]
            for index, entry in enumerate(a2_entries):
                def configure(payload, *, keep_usage=index == 0):
                    if not keep_usage:
                        payload["usage"] = None
                    payload["timing"]["censored_agent_wall"] = 5
                    payload["capture_scopes"].update(
                        usage_capture_status="complete",
                        usage_observed_scope="all_agents",
                        tool_capture_status="complete",
                        tool_observed_scope="all_agents",
                        compliance_capture_status="complete",
                        compliance_observed_scope="all_agents",
                    )

                update_primary_result(state_root, entry, configure)
            report = formal_reporting.build_summary(state_root)
        decision = report["contrasts"]["A2-A0"]["decision"]
        self.assertEqual(
            report["contrasts"]["A2-A0"]["overall"]["total_tokens_relative"]["n"], 1
        )
        self.assertFalse(decision["complete_pair_denominators"])
        self.assertNotEqual(decision["classification"], "retain")

    def test_a2_retain_requires_usage_tool_and_compliance_scopes_complete(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            for entry in (item for item in schedule if item["cell"] == "A2"):
                def configure(payload):
                    payload["timing"]["censored_agent_wall"] = 5
                    payload["capture_scopes"].update(
                        usage_capture_status="complete",
                        usage_observed_scope="all_agents",
                    )

                update_primary_result(state_root, entry, configure)
            report = formal_reporting.build_summary(state_root)
        decision = report["contrasts"]["A2-A0"]["decision"]
        self.assertFalse(decision["capture_scopes_complete"])
        self.assertNotEqual(decision["classification"], "retain")

    def test_a1_a3_not_flagged_requires_all_twelve_cost_pairs(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            entry = next(item for item in schedule if item["cell"] == "A3")
            update_primary_result(
                state_root, entry, lambda payload: payload.__setitem__("usage", None)
            )
            report = formal_reporting.build_summary(state_root)
        decision = report["contrasts"]["A3-A0"]["decision"]
        self.assertEqual(
            report["contrasts"]["A3-A0"]["overall"]["total_tokens_relative"]["n"], 11
        )
        self.assertFalse(decision["complete_pair_denominators"])
        self.assertEqual(decision["classification"], "inconclusive")

    def test_operational_derived_noncompliance_is_included_in_summary(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            schedule, _matrix = materialize_formal_state(state_root)
            set_isolation(state_root, "operational")
            entry = next(item for item in schedule if item["cell"] == "A1")
            events = (
                state_root / "formal" / "attempts" / entry["primary_id"]
                / "attempt-001" / "events.jsonl"
            )
            with events.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps({"type": "item.completed", "item": {
                    "id": "outside", "type": "command_execution",
                    "command": "head /tmp/not-in-workspace", "exit_code": 1,
                }}) + "\n")
            report = formal_reporting.build_summary(state_root)
        cell = report["cells"][entry["task_id"]][entry["cell"]]
        self.assertEqual(cell["noncompliant"], 1)
        self.assertEqual(report["verification"]["derived_noncompliant_ids"], [entry["primary_id"]])
        self.assertEqual(
            report["contrasts"]["A1-A0"]["decision"]["classification"],
            "reject_by_current_evidence",
        )

    def test_markdown_states_host_isolation_identification_limits_and_thresholds(self):
        with tempfile.TemporaryDirectory() as temporary:
            state_root = Path(temporary)
            materialize_formal_state(state_root)
            gate = json.loads(
                (state_root / "pilots" / "gate.json").read_text(encoding="utf-8")
            )
            gate["checks"]["isolation"]["status"] = "operational"
            write_json(
                state_root / "pilots" / "gate.json",
                gate,
            )
            report = formal_reporting.build_summary(state_root)
            markdown = formal_reporting.render_markdown(report, facts={"evidence_note": "固定事实"})
        self.assertIn("host-conditioned", markdown)
        self.assertIn("gpt-5.6-sol", markdown)
        self.assertIn("accepted_not_backend_verified", markdown)
        self.assertIn("pilot 未拒绝", markdown)
        self.assertIn("不是后端独立验证", markdown)
        self.assertIn("skill disable effectiveness 未证明", markdown)
        self.assertIn("| Unknown |", markdown)
        self.assertIn("A2 表示固定 packet delegation", markdown)
        self.assertIn("not_flagged 不等于获得收益", markdown)
        self.assertIn("| A1−A0 | fast |", markdown)
        self.assertIn("n=4", markdown)
        self.assertEqual(report["pilot_facts"]["codex_version"], "codex-test-1.2.3")
        self.assertIn("operational", markdown)
        self.assertIn("不是经操作系统证明的读取边界", markdown)
        self.assertIn("不能识别模型版本演进", markdown)
        self.assertIn("30%", markdown)
        self.assertIn("25%", markdown)
        self.assertIn("固定事实", markdown)


class SummaryOutputTests(unittest.TestCase):
    def test_summary_outputs_are_no_overwrite_or_same_content_idempotent(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            state_root = root / "state"
            materialize_formal_state(state_root)
            json_out = root / "summary.json"
            markdown_out = root / "summary.md"
            first = formal_reporting.write_summary_outputs(
                state_root, json_out=json_out, markdown_out=markdown_out
            )
            original_json = json_out.read_bytes()
            second = formal_reporting.write_summary_outputs(
                state_root, json_out=json_out, markdown_out=markdown_out
            )
            self.assertEqual(first["report"], second["report"])
            self.assertEqual(original_json, json_out.read_bytes())
            markdown_out.write_text("different\n", encoding="utf-8")
            with self.assertRaisesRegex(RuntimeError, "overwrite|different"):
                formal_reporting.write_summary_outputs(
                    state_root, json_out=json_out, markdown_out=markdown_out
                )
            self.assertEqual(original_json, json_out.read_bytes())


if __name__ == "__main__":
    unittest.main()
