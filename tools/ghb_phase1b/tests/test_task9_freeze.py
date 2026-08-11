from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import unittest
from collections.abc import Callable
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.generation_contract import E4_SOL_HIGH_GENERATION
from tools.ghb_phase1b.schedule import (
    DEFAULT_ARMS,
    DEFAULT_TASKS,
    build_candidate_screen_schedule,
    validate_candidate_screen_schedule,
)


ROOT = Path(__file__).resolve().parents[3]
TASK8_8_COMMIT = "a403161c9a8275b8202a2bbca39edc70711b1736"
TASK8_8_TREE = "dee41ecd3896bd82226e2d969b1f9fe2fddc1eb3"
EVIDENCE = ROOT / "docs/superpowers/evidence"
GENERATOR_PATH = ROOT / "docs/superpowers/scripts/stage_d_e4_task9_freeze.py"
SOURCE_NAME = "stage-d-e4-task9-source-freeze.json"
SCHEDULE_NAME = "stage-d-e4-task9-screen-schedule-freeze.json"
CANARY_NAME = "stage-d-e4-task9-canary-ledger-header.json"
SCREEN_NAME = "stage-d-e4-task9-screen-ledger-header.json"
OWNER_PATHS = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/adapter.py",
    "tools/ghb_phase1b/transport_canary.py",
)
IMMUTABLE_PATHS = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/adapter.py",
)
SELECTOR_PATHS = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/transport_canary.py",
)
SOURCE_FIELDS = (
    "task8_8_baseline_commit_oid",
    "task8_8_baseline_protocol_closure_digest",
    "task8_8_baseline_protocol_closure_record",
    "task8_8_baseline_tree_oid",
    "task9_post_switch_protocol_closure_digest",
    "task9_post_switch_protocol_closure_record",
    "task9_selector_change_digest",
    "task9_selector_change_record",
)
SCHEDULE_FIELDS = (
    "authorization_phase",
    "candidate_schedule",
    "candidate_schedule_record_digest",
    "experiment_generation",
    "record_type",
    "schedule_digest",
    "schema_version",
    "self_digest",
    "slot_count",
)
HEADER_FIELDS = (
    "authorization_phase",
    "first_reservation_intent_digest",
    "issue_event_digest",
    "ledger_header",
    "ledger_header_digest",
    "permit_consume_marker_self_digest",
    "permit_digest",
    "phase_id",
    "phase_state",
    "record_type",
    "schema_version",
    "self_digest",
)


def _canonical(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _git(*arguments: str, binary: bool = False) -> bytes | str:
    environment = os.environ.copy()
    environment["GIT_NO_REPLACE_OBJECTS"] = "1"
    completed = subprocess.run(
        ["git", "-C", str(ROOT), *arguments],
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=environment,
    )
    return completed.stdout if binary else completed.stdout.decode("ascii").strip()


def _tree_entry(tree: str, relative: str) -> tuple[str, bytes]:
    raw = _git("ls-tree", "-z", tree, "--", relative, binary=True)
    assert isinstance(raw, bytes)
    entries = [entry for entry in raw.split(b"\0") if entry]
    if len(entries) != 1:
        raise AssertionError(f"missing raw owner: {relative}")
    metadata, path = entries[0].split(b"\t", 1)
    mode, kind, oid = metadata.split(b" ")
    if mode != b"100644" or kind != b"blob" or path.decode("utf-8") != relative:
        raise AssertionError(f"invalid raw owner entry: {relative}")
    payload = _git("cat-file", "blob", oid.decode("ascii"), binary=True)
    assert isinstance(payload, bytes)
    return oid.decode("ascii"), payload


def _raw_closure(tree: str) -> dict[str, object]:
    files: list[dict[str, object]] = []
    for relative in OWNER_PATHS:
        _oid, payload = _tree_entry(tree, relative)
        files.append(
            {
                "path": relative,
                "size": len(payload),
                "sha256": "sha256:" + hashlib.sha256(payload).hexdigest(),
            }
        )
    return {
        "record_type": "stage_d_authority_protocol_commit_tree_closure_v1",
        "schema_version": 1,
        "files": files,
    }


def _load(name: str) -> dict[str, object]:
    path = EVIDENCE / name
    payload = path.read_bytes()
    value = json.loads(payload)
    if type(value) is not dict or payload != _canonical(value):
        raise AssertionError(f"noncanonical artifact: {name}")
    return value


def _load_generator():
    spec = importlib.util.spec_from_file_location("task9_freeze_generator", GENERATOR_PATH)
    if spec is None or spec.loader is None:
        raise AssertionError("Task9 generator cannot be loaded")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Task9FreezeTests(unittest.TestCase):
    def _artifacts(self) -> dict[str, dict[str, object]]:
        return {
            SOURCE_NAME: _load(SOURCE_NAME),
            SCHEDULE_NAME: _load(SCHEDULE_NAME),
            CANARY_NAME: _load(CANARY_NAME),
            SCREEN_NAME: _load(SCREEN_NAME),
        }

    def _assert_source(self, source: dict[str, object]) -> None:
        self.assertEqual(tuple(source), SOURCE_FIELDS)
        self.assertEqual(source["task8_8_baseline_commit_oid"], TASK8_8_COMMIT)
        self.assertEqual(source["task8_8_baseline_tree_oid"], TASK8_8_TREE)
        self.assertEqual(_git("rev-parse", f"{TASK8_8_COMMIT}^{{tree}}"), TASK8_8_TREE)
        baseline = _raw_closure(TASK8_8_TREE)
        self.assertEqual(source["task8_8_baseline_protocol_closure_record"], baseline)
        self.assertEqual(
            source["task8_8_baseline_protocol_closure_digest"], _digest(baseline)
        )
        staged_tree = _git("write-tree")
        assert isinstance(staged_tree, str)
        post = _raw_closure(staged_tree)
        self.assertEqual(source["task9_post_switch_protocol_closure_record"], post)
        self.assertEqual(source["task9_post_switch_protocol_closure_digest"], _digest(post))
        before = {entry["path"]: entry for entry in baseline["files"]}
        after = {entry["path"]: entry for entry in post["files"]}
        for relative in IMMUTABLE_PATHS:
            self.assertEqual(before[relative], after[relative])
        expected_changes = [
            {
                "path": relative,
                "before_size": before[relative]["size"],
                "before_sha256": before[relative]["sha256"],
                "after_size": after[relative]["size"],
                "after_sha256": after[relative]["sha256"],
            }
            for relative in SELECTOR_PATHS
        ]
        self.assertEqual(source["task9_selector_change_record"], expected_changes)
        self.assertEqual(source["task9_selector_change_digest"], _digest(expected_changes))

    def _assert_schedule(self, outer: dict[str, object]) -> dict[str, object]:
        self.assertEqual(tuple(outer), SCHEDULE_FIELDS)
        self.assertEqual(outer["record_type"], "stage_d_e4_task9_screen_schedule_freeze_v1")
        self.assertIs(type(outer["schema_version"]), int)
        self.assertEqual(outer["schema_version"], 1)
        self.assertEqual(outer["authorization_phase"], "screen")
        self.assertEqual(outer["experiment_generation"], E4_SOL_HIGH_GENERATION)
        self.assertEqual(outer["slot_count"], 40)
        rebuilt = validate_candidate_screen_schedule(
            build_candidate_screen_schedule(
                generation=E4_SOL_HIGH_GENERATION,
                tasks=DEFAULT_TASKS,
                arms=DEFAULT_ARMS,
            )
        )
        self.assertEqual(outer["candidate_schedule"], rebuilt)
        self.assertEqual(outer["candidate_schedule_record_digest"], _digest(rebuilt))
        self.assertEqual(outer["schedule_digest"], rebuilt["schedule_digest"])
        body = {key: value for key, value in outer.items() if key != "self_digest"}
        self.assertEqual(outer["self_digest"], _digest(body))
        return rebuilt

    def _assert_header(
        self, outer: dict[str, object], *, phase: str, schedule: dict[str, object]
    ) -> None:
        self.assertEqual(tuple(outer), HEADER_FIELDS)
        self.assertEqual(outer["record_type"], "stage_d_e4_task9_ledger_header_freeze_v1")
        self.assertIs(type(outer["schema_version"]), int)
        self.assertEqual(outer["schema_version"], 1)
        self.assertEqual(outer["authorization_phase"], phase)
        self.assertEqual(outer["phase_id"], f"{E4_SOL_HIGH_GENERATION}/{phase}")
        self.assertEqual(outer["phase_state"], "unopened")
        for field in (
            "permit_digest",
            "issue_event_digest",
            "first_reservation_intent_digest",
            "permit_consume_marker_self_digest",
        ):
            self.assertIsNone(outer[field])
        header = outer["ledger_header"]
        self.assertIs(type(header), dict)
        expected_slots = (
            [f"{E4_SOL_HIGH_GENERATION}/canary/1"]
            if phase == "canary"
            else [slot["slot_id"] for slot in schedule["slots"]]
        )
        expected_schedule_digest = (
            _digest(
                {
                    "authorization_phase": "canary",
                    "schedule_slots": expected_slots,
                }
            )
            if phase == "canary"
            else schedule["schedule_digest"]
        )
        self.assertEqual(header["schedule_slots"], expected_slots)
        self.assertEqual(header["schedule_digest"], expected_schedule_digest)
        fixed = (1, 0, 1, 0) if phase == "canary" else (40, 1, 80, 1)
        self.assertEqual(
            (
                header["phase_model_call_cap"],
                header["generation_call_count_before_phase"],
                header["attempt_record_cap"],
                header["per_slot_replacement_cap"],
            ),
            fixed,
        )
        self.assertEqual(header["generation_model_call_cap"], 41)
        self.assertIs(header["dormant_only"], True)
        header_body = {key: value for key, value in header.items() if key != "self_digest"}
        self.assertEqual(header["self_digest"], _digest(header_body))
        self.assertEqual(outer["ledger_header_digest"], header["self_digest"])
        body = {key: value for key, value in outer.items() if key != "self_digest"}
        self.assertEqual(outer["self_digest"], _digest(body))

    def test_independent_raw_git_and_artifact_recompute(self) -> None:
        artifacts = self._artifacts()
        self._assert_source(artifacts[SOURCE_NAME])
        schedule = self._assert_schedule(artifacts[SCHEDULE_NAME])
        self._assert_header(artifacts[CANARY_NAME], phase="canary", schedule=schedule)
        self._assert_header(artifacts[SCREEN_NAME], phase="screen", schedule=schedule)

    def test_generator_import_has_no_process_or_external_side_effect(self) -> None:
        before_path = tuple(sys.path)
        before_cwd = os.getcwd()
        before_environment = dict(os.environ)
        before_artifacts = {
            name: (EVIDENCE / name).read_bytes() if (EVIDENCE / name).exists() else None
            for name in (SOURCE_NAME, SCHEDULE_NAME, CANARY_NAME, SCREEN_NAME)
        }
        with mock.patch("subprocess.run") as run, mock.patch("os.open") as open_fd, mock.patch(
            "os.replace"
        ) as replace:
            _load_generator()
        self.assertEqual(tuple(sys.path), before_path)
        self.assertEqual(os.getcwd(), before_cwd)
        self.assertEqual(dict(os.environ), before_environment)
        self.assertEqual(run.call_count, 0)
        self.assertEqual(open_fd.call_count, 0)
        self.assertEqual(replace.call_count, 0)
        self.assertEqual(
            {
                name: (EVIDENCE / name).read_bytes() if (EVIDENCE / name).exists() else None
                for name in before_artifacts
            },
            before_artifacts,
        )

    def test_generator_rebuild_matches_tracked_artifacts_and_accepts_no_candidate(self) -> None:
        generator = _load_generator()
        self.assertEqual(
            tuple(generator.build_artifacts.__annotations__),
            ("source_root", "task8_8_commit", "task8_8_tree", "return"),
        )
        tracked = self._artifacts()
        rebuilt = generator.build_artifacts(
            source_root=ROOT,
            task8_8_commit=TASK8_8_COMMIT,
            task8_8_tree=TASK8_8_TREE,
        )
        self.assertEqual(rebuilt, tracked)
        with self.assertRaises(generator.Task9FreezeError):
            generator.build_artifacts(
                source_root=ROOT,
                task8_8_commit="f67e6effc18b186466cff02e279a14bed09aeaa8",
                task8_8_tree=TASK8_8_TREE,
            )

    def test_closed_artifacts_reject_schema_order_digest_and_binding_drift(self) -> None:
        artifacts = self._artifacts()
        source = artifacts[SOURCE_NAME]
        schedule_outer = artifacts[SCHEDULE_NAME]
        schedule = self._assert_schedule(schedule_outer)
        cases: list[tuple[str, Callable[[], None]]] = []

        wrong_source = copy.deepcopy(source)
        wrong_source["task8_8_baseline_commit_oid"] = "f67e6effc18b186466cff02e279a14bed09aeaa8"
        cases.append(("wrong baseline", lambda: self._assert_source(wrong_source)))
        fifth_selector = copy.deepcopy(source)
        fifth_selector["task9_selector_change_record"].append(
            copy.deepcopy(fifth_selector["task9_selector_change_record"][-1])
        )
        fifth_selector["task9_selector_change_digest"] = _digest(
            fifth_selector["task9_selector_change_record"]
        )
        cases.append(("fifth selector", lambda: self._assert_source(fifth_selector)))
        reordered = copy.deepcopy(schedule_outer)
        reordered["candidate_schedule"]["slots"][0], reordered["candidate_schedule"]["slots"][1] = (
            reordered["candidate_schedule"]["slots"][1],
            reordered["candidate_schedule"]["slots"][0],
        )
        reordered["candidate_schedule_record_digest"] = _digest(reordered["candidate_schedule"])
        body = {key: value for key, value in reordered.items() if key != "self_digest"}
        reordered["self_digest"] = _digest(body)
        cases.append(("schedule order", lambda: self._assert_schedule(reordered)))
        wrong_header = copy.deepcopy(artifacts[SCREEN_NAME])
        wrong_header["ledger_header"]["generation_call_count_before_phase"] = 0
        header_body = {
            key: value for key, value in wrong_header["ledger_header"].items() if key != "self_digest"
        }
        wrong_header["ledger_header"]["self_digest"] = _digest(header_body)
        wrong_header["ledger_header_digest"] = wrong_header["ledger_header"]["self_digest"]
        body = {key: value for key, value in wrong_header.items() if key != "self_digest"}
        wrong_header["self_digest"] = _digest(body)
        cases.append(
            (
                "header prior count",
                lambda: self._assert_header(wrong_header, phase="screen", schedule=schedule),
            )
        )
        for name, callback in cases:
            with self.subTest(name=name), self.assertRaises(AssertionError):
                callback()


if __name__ == "__main__":
    unittest.main()
