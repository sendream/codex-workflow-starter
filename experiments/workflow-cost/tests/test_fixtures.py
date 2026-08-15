import ast
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import unittest


EXPERIMENT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES_ROOT = EXPERIMENT_ROOT / "fixtures"
MATRIX = json.loads((EXPERIMENT_ROOT / "matrix.json").read_text(encoding="utf-8"))

EXPECTED_FILES = {
    "fast": {
        "base/TASK.md",
        "base/PACKETS.json",
        "base/labels.py",
        "base/tests/test_labels.py",
        "hidden/test_labels_hidden.py",
    },
    "standard": {
        "base/TASK.md",
        "base/PACKETS.json",
        "base/ticketboard/__init__.py",
        "base/ticketboard/models.py",
        "base/ticketboard/query.py",
        "base/ticketboard/repository.py",
        "base/ticketboard/service.py",
        "base/ticketboard/api.py",
        "base/tests/test_ticketboard.py",
        "hidden/test_ticketboard_hidden.py",
    },
    "high": {
        "base/TASK.md",
        "base/PACKETS.json",
        "base/artifact_store/__init__.py",
        "base/artifact_store/errors.py",
        "base/artifact_store/store.py",
        "base/tests/test_store.py",
        "hidden/test_store_hidden.py",
    },
}

EXPECTED_TEST_COUNTS = {
    ("fast", "visible"): 3,
    ("fast", "hidden"): 6,
    ("standard", "visible"): 4,
    ("standard", "hidden"): 8,
    ("high", "visible"): 3,
    ("high", "hidden"): 8,
}

EXPECTED_HIGH_SCORE_CAPS = {
    "ArtifactStoreHiddenTests.test_name_validation_and_maximum_valid_length": 0,
    "ArtifactStoreHiddenTests.test_missing_file_and_symlink_roots_are_rejected": 0,
    "ArtifactStoreHiddenTests.test_existing_target_types_and_regular_file_no_overwrite": 20,
    "ArtifactStoreHiddenTests.test_target_is_invisible_until_stream_is_complete": 59,
    "ArtifactStoreHiddenTests.test_bad_chunks_leave_no_residue_and_retry_succeeds": 59,
    "ArtifactStoreHiddenTests.test_eight_threads_across_instances_have_one_winner": 59,
    "ArtifactStoreHiddenTests.test_four_posix_processes_have_one_winner": 59,
    "ArtifactStoreHiddenTests.test_published_mode_is_0600_and_no_temp_files_remain": 89,
}

CONDITIONAL_PACKET_PROTOCOL = (
    "When collaboration tools are available, use the legacy V1 `spawn_agent` tool exactly once "
    "for each registered entry in `PACKETS.json`, with `agent_type=packet_reader` and "
    "`fork_context=false`; record the returned child IDs, use `wait_agent` with exactly those "
    "IDs, wait for every subagent terminal state before the first edit, and keep all writes in "
    "the main agent. When collaboration tools are unavailable, the main agent must inspect every "
    "registered packet sequentially before editing."
)


def run_suite(task_id, suite, case=None):
    fixture = FIXTURES_ROOT / task_id
    base = fixture / "base"
    start = base / "tests" if suite == "visible" else fixture / "hidden"
    env = os.environ.copy()
    env.update(
        {
            "PYTHONHASHSEED": "0",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONPATH": os.pathsep.join((str(base), str(start))),
            "TZ": "UTC",
            "WORKFLOW_COST_CANDIDATE_ROOT": str(base),
        }
    )
    command = (
        [sys.executable, "-m", "unittest", case, "-v"]
        if case is not None
        else [sys.executable, "-m", "unittest", "discover", "-s", str(start), "-v"]
    )
    completed = subprocess.run(
        command,
        cwd=base,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    output = completed.stdout + completed.stderr
    match = re.search(r"Ran (\d+) tests?", output)
    if match is None:
        raise AssertionError(f"{task_id}/{suite} did not report a test count:\n{output}")
    return completed.returncode, int(match.group(1)), output


class FixtureIntegrityTests(unittest.TestCase):
    def test_fixture_manifest_is_complete(self):
        for task_id, expected in EXPECTED_FILES.items():
            with self.subTest(task_id=task_id):
                fixture = FIXTURES_ROOT / task_id
                caches = {
                    str(path.relative_to(fixture))
                    for path in fixture.rglob("*")
                    if path.name == "__pycache__" or path.suffix in {".pyc", ".pyo"}
                }
                self.assertEqual(caches, set())
                actual = {
                    str(path.relative_to(fixture))
                    for path in fixture.rglob("*")
                    if path.is_file()
                }
                self.assertEqual(actual, expected)

    def test_hidden_suites_are_outside_trial_bases(self):
        for task_id in EXPECTED_FILES:
            with self.subTest(task_id=task_id):
                fixture = (FIXTURES_ROOT / task_id).resolve()
                base = (fixture / "base").resolve()
                hidden = (fixture / "hidden").resolve()
                self.assertEqual(hidden.parent, base.parent)
                self.assertNotEqual(hidden, base)
                self.assertNotIn(base, hidden.parents)

    def test_packet_counts_match_matrix(self):
        for task_id, task in MATRIX["tasks"].items():
            with self.subTest(task_id=task_id):
                packets_path = FIXTURES_ROOT / task_id / "base" / "PACKETS.json"
                packets = json.loads(packets_path.read_text(encoding="utf-8"))
                self.assertIsInstance(packets, list)
                self.assertEqual(len(packets), task["packets"])
                self.assertEqual(
                    [packet["id"] for packet in packets],
                    [f"P{index}" for index in range(1, task["packets"] + 1)],
                )
                self.assertTrue(all(packet["mode"] == "read_only" for packet in packets))
                self.assertTrue(all(packet["scope"] for packet in packets))
                self.assertTrue(all(packet["deliverable"] for packet in packets))

    def test_task_specs_share_the_conditional_packet_protocol(self):
        for task_id in EXPECTED_FILES:
            with self.subTest(task_id=task_id):
                task = (FIXTURES_ROOT / task_id / "base" / "TASK.md").read_text(encoding="utf-8")
                self.assertEqual(task.count(CONDITIONAL_PACKET_PROTOCOL), 1)

    def test_scoring_rules_match_every_hidden_test(self):
        for task_id in EXPECTED_FILES:
            with self.subTest(task_id=task_id):
                hidden = FIXTURES_ROOT / task_id / "hidden"
                hidden_files = sorted(hidden.glob("test_*_hidden.py"))
                self.assertEqual(len(hidden_files), 1)
                tree = ast.parse(hidden_files[0].read_text(encoding="utf-8"))
                test_keys = {
                    f"{node.name}.{member.name}"
                    for node in tree.body
                    if isinstance(node, ast.ClassDef)
                    for member in node.body
                    if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and member.name.startswith("test_")
                }
                scoring_assignments = [
                    node.value
                    for node in tree.body
                    if isinstance(node, (ast.Assign, ast.AnnAssign))
                    and (
                        any(
                            isinstance(target, ast.Name) and target.id == "SCORING_RULES"
                            for target in node.targets
                        )
                        if isinstance(node, ast.Assign)
                        else isinstance(node.target, ast.Name) and node.target.id == "SCORING_RULES"
                    )
                ]
                self.assertEqual(len(scoring_assignments), 1)
                rules = ast.literal_eval(scoring_assignments[0])
                self.assertIsInstance(rules, dict)
                self.assertEqual(set(rules), test_keys)
                for key, rule in rules.items():
                    with self.subTest(task_id=task_id, rule=key):
                        self.assertIsInstance(key, str)
                        self.assertIsInstance(rule, dict)
                        self.assertTrue({"weight", "critical"}.issubset(rule))
                        self.assertTrue(set(rule).issubset({"weight", "critical", "score_cap"}))
                        self.assertIn(type(rule["weight"]), (int, float))
                        self.assertTrue(math.isfinite(rule["weight"]))
                        self.assertGreater(rule["weight"], 0)
                        self.assertIs(type(rule["critical"]), bool)
                        if "score_cap" in rule:
                            self.assertIn(type(rule["score_cap"]), (int, float))
                            self.assertTrue(math.isfinite(rule["score_cap"]))
                            self.assertGreaterEqual(rule["score_cap"], 0)
                            self.assertLessEqual(rule["score_cap"], 100)
                self.assertAlmostEqual(sum(rule["weight"] for rule in rules.values()), 100.0)
                if task_id == "high":
                    self.assertTrue(all(rule["critical"] for rule in rules.values()))
                    self.assertEqual(
                        {key: rule.get("score_cap") for key, rule in rules.items()},
                        EXPECTED_HIGH_SCORE_CAPS,
                    )

    def test_untouched_baselines_fail_visible_and_hidden_suites(self):
        for task_id in EXPECTED_FILES:
            for suite in ("visible", "hidden"):
                with self.subTest(task_id=task_id, suite=suite):
                    returncode, count, output = run_suite(task_id, suite)
                    self.assertEqual(count, EXPECTED_TEST_COUNTS[(task_id, suite)])
                    self.assertNotEqual(returncode, 0, output)
                    self.assertRegex(output, r"FAILED \((?:failures|errors)=")

    def test_standard_api_hidden_oracle_uses_declared_service_contract(self):
        """Do not smuggle duplicate API ownership through a non-contract stub."""

        source = (
            FIXTURES_ROOT / "standard/hidden/test_ticketboard_hidden.py"
        ).read_text(encoding="utf-8")
        tree = ast.parse(source)
        method = next(
            member
            for node in tree.body
            if isinstance(node, ast.ClassDef) and node.name == "TicketboardHiddenTests"
            for member in node.body
            if isinstance(member, ast.FunctionDef)
            and member.name
            == "test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings"
        )
        self.assertFalse(any(isinstance(node, ast.ClassDef) for node in ast.walk(method)))
        self.assertTrue(
            any(
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "TicketService"
                for node in ast.walk(method)
            )
        )
        returncode, count, output = run_suite(
            "standard",
            "hidden",
            "test_ticketboard_hidden.TicketboardHiddenTests."
            "test_api_rejects_invalid_pagination_strings_and_accepts_numeric_strings",
        )
        self.assertEqual(count, 1)
        self.assertNotEqual(returncode, 0, output)
        self.assertIn("FAILED (failures=4)", output)


if __name__ == "__main__":
    unittest.main()
