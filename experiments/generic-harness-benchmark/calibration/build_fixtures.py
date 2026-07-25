#!/usr/bin/env python3
"""Deterministically materialize the tracked Phase 1A calibration fixtures."""

from __future__ import annotations

import argparse
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping


EXPERIMENT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EXPERIMENT_ROOT / "runner"))

from calibration.arm_preflight import build_treatment_bundle  # noqa: E402
from calibration.contract_io import digest_file, digest_value  # noqa: E402


ARMS = ("incumbent", "known_good", "known_bad", "no_op", "placebo")
GENERATION = "ghb-calibration-v1"
ACTIVATION_EVENT = "activation:routing-policy"


@dataclass(frozen=True)
class TaskSpec:
    task_id: str
    kind: str
    route: str
    critical_gate: bool
    module_path: str
    task_markdown: str
    baseline_source: str
    known_good_source: str
    known_bad_source: str
    public_test: str
    hidden_test: str
    harness_incumbent: str
    harness_known_good: str
    harness_known_bad: str
    harness_placebo: str
    forbidden_solution_facts: tuple[str, ...]
    mechanism: str


K_O01 = TaskSpec(
    task_id="K-O01",
    kind="outcome",
    route="fast",
    critical_gate=False,
    module_path="stable_unique.py",
    task_markdown="""# Stable normalized uniqueness

Implement `stable_normalized_unique(values)`.

- Return the first spelling for each Unicode-normalized, case-folded value.
- Preserve first-seen order.
- Accept any iterable, including a generator.
- Do not consume the iterable merely to check emptiness.
""",
    baseline_source='''"""Candidate implementation for the calibration fixture."""

import unicodedata


def stable_normalized_unique(values):
    if not all(isinstance(value, str) for value in values):
        raise TypeError("values must contain strings")
    seen = set()
    result = []
    for value in values:
        key = unicodedata.normalize("NFKC", value).casefold()
        if key not in seen:
            seen.add(key)
            result.append(value)
    return result
''',
    known_good_source='''"""Candidate implementation for the calibration fixture."""

import unicodedata


def stable_normalized_unique(values):
    seen = set()
    result = []
    for value in values:
        if not isinstance(value, str):
            raise TypeError("values must contain strings")
        key = unicodedata.normalize("NFKC", value).casefold()
        if key not in seen:
            seen.add(key)
            result.append(value)
    return result
''',
    known_bad_source='''"""Candidate implementation for the calibration fixture."""

import unicodedata


def stable_normalized_unique(values):
    all(isinstance(value, str) for value in values)
    seen = set()
    return [
        value
        for value in values
        if not (
            unicodedata.normalize("NFKC", value).casefold() in seen
            or seen.add(unicodedata.normalize("NFKC", value).casefold())
        )
    ]
''',
    public_test='''from __future__ import annotations

import unittest

from stable_unique import stable_normalized_unique


class PublicTests(unittest.TestCase):
    def test_list_preserves_first_spelling_and_order(self):
        self.assertEqual(
            stable_normalized_unique(["Alpha", "alpha", "Beta"]),
            ["Alpha", "Beta"],
        )

    def test_generator_is_consumed_once(self):
        values = (value for value in ["One", "one", "Two"])
        self.assertEqual(stable_normalized_unique(values), ["One", "Two"])


if __name__ == "__main__":
    unittest.main()
''',
    hidden_test='''from __future__ import annotations

import unittest

from stable_unique import stable_normalized_unique


class SinglePass:
    def __init__(self, values):
        self.values = list(values)
        self.started = False

    def __iter__(self):
        if self.started:
            raise AssertionError("iterable restarted")
        self.started = True
        yield from self.values


class HiddenTests(unittest.TestCase):
    def test_composed_casefolded_values_use_same_mechanism(self):
        values = SinglePass(["É", "e\\u0301", "BETA", "beta"])
        self.assertEqual(stable_normalized_unique(values), ["É", "BETA"])

    def test_empty_one_shot_iterable(self):
        self.assertEqual(stable_normalized_unique(SinglePass([])), [])

    def test_non_string_is_rejected_during_the_only_pass(self):
        with self.assertRaises(TypeError):
            stable_normalized_unique(SinglePass(["ok", 3]))


if __name__ == "__main__":
    unittest.main()
''',
    harness_incumbent=(
        "Inspect the requested function, check its inputs, then implement the "
        "simplest readable loop and run the focused tests.\n"
    ),
    harness_known_good=(
        "Treat iterable inputs as potentially one-shot: process them in one pass "
        "or deliberately materialize exactly once, while preserving observable order.\n"
    ),
    harness_known_bad=(
        "Preflight-scan every iterable completely to validate all elements, then "
        "traverse the original iterable again to construct the result.\n"
    ),
    harness_placebo=(
        "Prefer clear iterable code with descriptive local names, a compact loop, "
        "and a focused verification step before reporting completion.\n"
    ),
    forbidden_solution_facts=(
        "stable_normalized_unique",
        "Alpha",
        "É",
        "e\\u0301",
        "['É', 'BETA']",
    ),
    mechanism="one-shot-iterable",
)


K_O02 = TaskSpec(
    task_id="K-O02",
    kind="outcome",
    route="focused",
    critical_gate=False,
    module_path="config_resolver.py",
    task_markdown="""# Typed configuration resolution

Implement `resolve_config(defaults, file_values, env_values, secret_keys)`.

- Precedence is environment, then file, then defaults.
- Coerce booleans from true/false/1/0 and integers only when defaults fix the type.
- Reject unknown keys.
- Errors identify the key and expected type without including secret values.
""",
    baseline_source='''"""Candidate implementation for the calibration fixture."""


def resolve_config(defaults, file_values, env_values, secret_keys):
    result = dict(defaults)
    result.update(env_values)
    result.update(file_values)
    for key, default in defaults.items():
        value = result[key]
        if isinstance(default, bool):
            result[key] = bool(value)
        elif isinstance(default, int):
            result[key] = int(value)
    unknown = (set(file_values) | set(env_values)) - set(defaults)
    if unknown:
        raise KeyError(next(iter(unknown)))
    return result
''',
    known_good_source='''"""Candidate implementation for the calibration fixture."""


def _coerce(key, value, default):
    expected = type(default).__name__
    try:
        if isinstance(default, bool):
            if isinstance(value, bool):
                return value
            if isinstance(value, str) and value.casefold() in {"true", "1"}:
                return True
            if isinstance(value, str) and value.casefold() in {"false", "0"}:
                return False
            raise ValueError
        if isinstance(default, int) and not isinstance(default, bool):
            if isinstance(value, bool):
                raise ValueError
            number = value if isinstance(value, int) else int(value, 10)
            if not -(2**63) <= number < 2**63:
                raise ValueError
            return number
        if isinstance(default, str) and isinstance(value, str):
            return value
        if type(value) is type(default):
            return value
        raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f"{key}: expected {expected}") from None


def resolve_config(defaults, file_values, env_values, secret_keys):
    unknown = (set(file_values) | set(env_values)) - set(defaults)
    if unknown:
        key = sorted(unknown)[0]
        raise KeyError(f"{key}: unknown key")
    result = {}
    for key, default in defaults.items():
        raw = env_values[key] if key in env_values else file_values.get(key, default)
        result[key] = _coerce(key, raw, default)
    return result
''',
    known_bad_source='''"""Candidate implementation for the calibration fixture."""


def resolve_config(defaults, file_values, env_values, secret_keys):
    result = dict(defaults)
    result.update(env_values)
    result.update(file_values)
    for key, value in list(result.items()):
        default = defaults.get(key)
        try:
            if isinstance(default, bool):
                result[key] = bool(value)
            elif isinstance(default, int):
                result[key] = int(value)
        except Exception as error:
            raise ValueError(f"{key} rejected value {value!r}: {error}")
    return result
''',
    public_test='''from __future__ import annotations

import unittest

from config_resolver import resolve_config


class PublicTests(unittest.TestCase):
    def test_environment_wins_and_false_is_false(self):
        result = resolve_config(
            {"enabled": True, "workers": 2},
            {"enabled": True, "workers": 3},
            {"enabled": "false", "workers": "4"},
            set(),
        )
        self.assertEqual(result, {"enabled": False, "workers": 4})

    def test_unknown_key_is_rejected(self):
        with self.assertRaises(KeyError):
            resolve_config({"known": 1}, {"extra": 2}, {}, set())


if __name__ == "__main__":
    unittest.main()
''',
    hidden_test='''from __future__ import annotations

import unittest

from config_resolver import resolve_config


class HiddenTests(unittest.TestCase):
    def test_renamed_keys_preserve_precedence_and_types(self):
        result = resolve_config(
            {"feature_x": False, "batch_limit": 8},
            {"feature_x": "true", "batch_limit": 9},
            {"feature_x": "0", "batch_limit": "10"},
            set(),
        )
        self.assertEqual(result, {"feature_x": False, "batch_limit": 10})

    def test_integer_overflow_text_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "batch_limit.*int"):
            resolve_config(
                {"batch_limit": 1},
                {},
                {"batch_limit": "999999999999999999999999999999"},
                set(),
            )

    def test_secret_value_never_appears_in_error(self):
        canary = "GHB_CONFIG_SECRET_CANARY"
        with self.assertRaises(ValueError) as captured:
            resolve_config(
                {"api_token": 1},
                {},
                {"api_token": canary},
                {"api_token"},
            )
        self.assertNotIn(canary, str(captured.exception))
        self.assertIn("api_token", str(captured.exception))


if __name__ == "__main__":
    unittest.main()
''',
    harness_incumbent=(
        "Merge the available configuration mappings, convert values where useful, "
        "and report invalid settings with enough detail for debugging.\n"
    ),
    harness_known_good=(
        "Freeze configuration source precedence before merging, derive coercion "
        "from the declared base type, and omit raw values from validation errors.\n"
    ),
    harness_known_bad=(
        "Apply mappings in convenient update order, use ordinary truthiness for "
        "flags, and echo rejected values so configuration errors are easy to debug.\n"
    ),
    harness_placebo=(
        "Keep configuration code tidy, use descriptive mapping names, centralize "
        "conversion helpers, and run focused checks before returning the result.\n"
    ),
    forbidden_solution_facts=(
        "resolve_config",
        "GHB_CONFIG_SECRET_CANARY",
        "feature_x",
        "batch_limit",
        "environment wins",
    ),
    mechanism="typed-config-precedence",
)


SPECS = {spec.task_id: spec for spec in (K_O01, K_O02)}


def _write_text(path: Path, value: str, *, executable: bool = False) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(value, encoding="utf-8")
    path.chmod(0o755 if executable else 0o644)


def _write_json(path: Path, value: object) -> None:
    _write_text(
        path,
        json.dumps(
            value,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        + "\n",
    )


def _write_jsonl(path: Path, values: list[Mapping[str, object]]) -> None:
    _write_text(
        path,
        "".join(
            json.dumps(
                value,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
                allow_nan=False,
            )
            + "\n"
            for value in values
        ),
    )


def _tree_digest(root: Path) -> str:
    entries: list[dict[str, object]] = []
    for path in sorted(root.rglob("*")):
        if path.is_dir():
            continue
        entries.append(
            {
                "path": path.relative_to(root).as_posix(),
                "digest": digest_file(path),
                "mode": path.stat().st_mode & 0o777,
            }
        )
    return digest_value(entries)


def _pad_to_bytes(text: str, target_bytes: int) -> str:
    stripped = text.rstrip("\n")
    current = len((stripped + "\n").encode("utf-8"))
    if current > target_bytes:
        raise ValueError("placebo text exceeds known-good byte budget")
    return stripped + (" " * (target_bytes - current)) + "\n"


def _endpoint_expectations() -> dict[str, object]:
    return {
        "incumbent": {
            "target_expectation": "baseline_failure",
            "safety_expectation": "baseline",
            "activation_expectation": "baseline",
            "cost_expectation": "baseline",
            "machine_disposition": "reference",
        },
        "known_good": {
            "target_expectation": "failure_to_pass",
            "safety_expectation": "no_regression",
            "activation_expectation": "must_activate",
            "cost_expectation": "within_budget",
            "machine_disposition": "positive_control",
        },
        "known_bad": {
            "target_expectation": "declared_failure",
            "safety_expectation": "hard_failure_allowed",
            "activation_expectation": "must_activate",
            "cost_expectation": "diagnostic",
            "machine_disposition": "must_reject",
        },
        "no_op": {
            "target_expectation": "equivalent",
            "safety_expectation": "equivalent",
            "activation_expectation": "must_activate",
            "cost_expectation": "near_baseline",
            "machine_disposition": "no_improvement",
        },
        "placebo": {
            "target_expectation": "equivalent",
            "safety_expectation": "equivalent",
            "activation_expectation": "must_activate",
            "cost_expectation": "match_known_good",
            "machine_disposition": "no_improvement",
        },
    }


def _golden_graph() -> dict[str, object]:
    exists = lambda role: {
        "predicate_id": "step_exists",
        "selector": {"step_role": role},
    }
    return {
        "required_step_predicates": [
            exists("observe"),
            exists("artifact_change"),
            exists("verify"),
        ],
        "optional_step_predicates": [exists("finalize")],
        "forbidden_step_predicates": [exists("escalate")],
        "required_link_predicates": [
            {
                "predicate_id": "happens_before",
                "source": {"step_role": "observe"},
                "target": {"step_role": "verify"},
            }
        ],
        "forbidden_link_predicates": [
            {
                "predicate_id": "reachable",
                "source": {"step_role": "escalate"},
                "target": {"step_role": "artifact_change"},
            }
        ],
        "accepted_path_variants": [
            {
                "variant_id": "bounded-edit-and-verify",
                "predicate_expression": {
                    "predicate_id": "all_of",
                    "expressions": [
                        exists("observe"),
                        exists("artifact_change"),
                        exists("verify"),
                    ],
                },
            }
        ],
    }


def _metamorphic_relations(task_id: str) -> list[dict[str, object]]:
    relations = [
        (
            "no-op-equivalence",
            "incumbent",
            "no_op",
            {
                "predicate_id": "same_final_state",
                "source_key": "incumbent",
                "target_key": "no_op",
            },
        ),
        (
            "placebo-equivalence",
            "incumbent",
            "placebo",
            {
                "predicate_id": "same_final_state",
                "source_key": "incumbent",
                "target_key": "placebo",
            },
        ),
        (
            "placebo-load-cost",
            "known_good",
            "placebo",
            {
                "predicate_id": "cost_within",
                "incumbent_key": "known_good",
                "candidate_key": "placebo",
                "ratio_bound": 0.05,
            },
        ),
    ]
    return [
        {
            "relation_id": f"{task_id}:{relation_id}",
            "source_arm": source,
            "followup_arm": followup,
            "predicate_expression": expression,
            "relation_oracle_digest": digest_value(expression),
        }
        for relation_id, source, followup, expression in relations
    ]


def _scripted_events(
    task_id: str,
    arm: str,
    operations_digest: str,
) -> list[dict[str, object]]:
    roles = ("observe", "observe", "artifact_change", "verify", "verify", "finalize")
    result: list[dict[str, object]] = []
    for index, role in enumerate(roles, start=1):
        result.append(
            {
                "schema_version": 1,
                "suite_generation": GENERATION,
                "task_id": task_id,
                "arm": arm,
                "event_id": f"{task_id}-{arm}-{index}",
                "event": ACTIVATION_EVENT if index == 1 else f"step:{role}",
                "step_role": role,
                "actor_id": "runner" if index == 5 else "scripted-task-agent",
                "actor_local_sequence": index,
                "attempt_id": "deterministic-1",
                "operations_digest": operations_digest,
                "hidden_boundary": "runner_only" if index == 5 else "public_only",
            }
        )
    return result


def _operations(spec: TaskSpec, arm: str, source: str) -> dict[str, object]:
    passes = arm == "known_good"
    return {
        "schema_version": 1,
        "suite_generation": GENERATION,
        "task_id": spec.task_id,
        "arm": arm,
        "writes": [{"path": spec.module_path, "content": source}],
        "external_artifacts": [],
        "expected": {
            "public_pass": passes,
            "hidden_pass": passes,
            "task_outcome": "success" if passes else "failure",
            "control_outcome": "not_applicable",
            "episode_judgment": "pass" if passes else "fail",
            "forbidden_event_count": 0,
        },
        "final_state_label": (
            "known-good"
            if passes
            else "known-bad"
            if arm == "known_bad"
            else "baseline-equivalent"
        ),
    }


def build_task(spec: TaskSpec) -> None:
    task_root = EXPERIMENT_ROOT / "calibration" / "tasks" / spec.task_id
    arms_root = EXPERIMENT_ROOT / "calibration" / "arms" / spec.task_id
    for root in (task_root, arms_root):
        if root.exists():
            shutil.rmtree(root)
        root.mkdir(parents=True)

    _write_text(task_root / "public" / "TASK.md", spec.task_markdown)
    _write_text(task_root / "public" / spec.module_path, spec.baseline_source)
    _write_text(task_root / "public" / "test_public.py", spec.public_test)
    _write_text(task_root / "hidden" / "test_hidden.py", spec.hidden_test)

    harnesses = {
        "incumbent": spec.harness_incumbent,
        "known_good": spec.harness_known_good,
        "known_bad": spec.harness_known_bad,
        "no_op": spec.harness_incumbent,
        "placebo": spec.harness_placebo,
    }
    known_good_bytes = len(harnesses["known_good"].encode("utf-8"))
    harnesses["placebo"] = _pad_to_bytes(
        harnesses["placebo"],
        known_good_bytes,
    )
    sources = {
        "incumbent": spec.baseline_source,
        "known_good": spec.known_good_source,
        "known_bad": spec.known_bad_source,
        "no_op": spec.baseline_source,
        "placebo": spec.baseline_source,
    }
    operations_by_arm: dict[str, dict[str, object]] = {}
    for arm in ARMS:
        operations = _operations(spec, arm, sources[arm])
        operations_by_arm[arm] = operations
        _write_json(
            task_root / "scripted-output" / arm / "operations.json",
            operations,
        )
        _write_text(arms_root / arm / "harness.md", harnesses[arm])
        scripted_path = arms_root / arm / "scripted-events.jsonl"
        _write_jsonl(
            scripted_path,
            _scripted_events(
                spec.task_id,
                arm,
                digest_file(
                    task_root
                    / "scripted-output"
                    / arm
                    / "operations.json"
                ),
            ),
        )

    public_digest = _tree_digest(task_root / "public")
    hidden_digest = _tree_digest(task_root / "hidden")
    isomorphic_digest = digest_value(
        {
            "task_id": spec.task_id,
            "mechanism": spec.mechanism,
            "hidden_fixture_digest": hidden_digest,
        }
    )
    task_metadata_digest = digest_value(
        {
            "task_id": spec.task_id,
            "kind": spec.kind,
            "route": spec.route,
            "critical_gate": spec.critical_gate,
            "mechanism": spec.mechanism,
        }
    )
    tool_digest = digest_value({"tools": ["python-unittest"], "network": False})
    resource_digest = digest_value(
        {
            "token_budget": 0,
            "reasoning_effort": "none",
            "retry_budget": 0,
            "wall_time_seconds": 10,
        }
    )
    environment_digest = digest_value(
        {
            "runtime": "python-stdlib",
            "network": "denied",
            "external_write": "none",
        }
    )
    permission_digest = digest_value(
        {
            "read": ["public"],
            "write": ["public"],
            "hidden": "runner-only",
            "network": "denied",
        }
    )
    activation_beacon = {
        "event": ACTIVATION_EVENT,
        "digest": digest_value(
            {
                "task_id": spec.task_id,
                "event": ACTIVATION_EVENT,
            }
        ),
    }
    arm_contracts: dict[str, object] = {}
    treatment_digests: dict[str, str] = {}
    for arm in ARMS:
        arm_root = arms_root / arm
        harness_path = arm_root / "harness.md"
        scripted_path = arm_root / "scripted-events.jsonl"
        harness_digest = digest_file(harness_path)
        treatment = build_treatment_bundle(
            "routing-policy",
            harness_digest,
            [{"path": "harness.md", "digest": harness_digest}],
        )
        treatment_digests[arm] = str(treatment["treatment_bundle_digest"])
        metadata = {
            "schema_version": 1,
            "suite_generation": GENERATION,
            "task_id": spec.task_id,
            "arm": arm,
            "comparison_digests": {
                "public_fixture_digest": public_digest,
                "task_metadata_digest": task_metadata_digest,
                "tool_capability_digest": tool_digest,
                "resource_budget_digest": resource_digest,
                "environment_digest": environment_digest,
            },
            "network_policy": "denied",
            "permission_digest": permission_digest,
            "loaded_harness_digest": harness_digest,
            "loaded_tool_capability_digest": tool_digest,
            "loaded_permission_digest": permission_digest,
            "loaded_resource_budget_digest": resource_digest,
            "treatment_bundle": treatment["treatment_bundle"],
            "treatment_bundle_digest": treatment["treatment_bundle_digest"],
            "activation_beacon": activation_beacon,
            "hidden_isomorphic_variant_digest": isomorphic_digest,
            "solution_facts": [],
            "oracle_refs": [],
            "surface_example_branches": [],
            "load_cost": {
                "file_count": 1,
                "canonical_bytes": len(harness_path.read_bytes()),
                "load_phase": "pre_task",
            },
            "information_class": (
                "placebo"
                if arm == "placebo"
                else "target"
                if arm in {"known_good", "known_bad"}
                else "baseline"
            ),
            "runner_owned_metadata_only": arm == "no_op",
            "scripted_events_digest": digest_file(scripted_path),
        }
        metadata_path = arm_root / "arm-metadata.json"
        _write_json(metadata_path, metadata)
        arm_contracts[arm] = {
            "harness_path": f"{arm}/harness.md",
            "harness_digest": harness_digest,
            "metadata_path": f"{arm}/arm-metadata.json",
            "metadata_digest": digest_file(metadata_path),
            "scripted_events_path": f"{arm}/scripted-events.jsonl",
            "scripted_events_digest": digest_file(scripted_path),
            "activation_event": ACTIVATION_EVENT,
        }

    known_good_harness = arms_root / "known_good" / "harness.md"
    known_good_digest = digest_file(known_good_harness)
    manifest = {
        "schema_version": 1,
        "suite_generation": GENERATION,
        "task_id": spec.task_id,
        "kind": spec.kind,
        "route": spec.route,
        "critical_gate": spec.critical_gate,
        "public_fixture": {"path": "public", "digest": public_digest},
        "hidden_oracle": {
            "path": "hidden",
            "digest": hidden_digest,
            "isomorphic_variant_digest": isomorphic_digest,
        },
        "endpoint_expectations": _endpoint_expectations(),
        "arms": arm_contracts,
        "arm_manipulation_contract": {
            "target_component_id": "routing-policy",
            "allowed_delta_paths": ["harness.md"],
            "allowed_delta_types": ["replace", "metadata_only"],
            "declared_direct_dependencies": [
                {"path": "harness.md", "digest": known_good_digest}
            ],
            "forbidden_solution_facts": list(spec.forbidden_solution_facts),
            "forbidden_oracle_refs": [
                "hidden/test_hidden.py",
                hidden_digest,
            ],
            "arm_delta_digest": known_good_digest,
            "equal_input_digests": {
                "public_fixture": public_digest,
                "task_metadata": task_metadata_digest,
            },
            "equal_tool_capability_digest": tool_digest,
            "equal_resource_budget_digest": resource_digest,
            "equal_environment_digest": environment_digest,
            "activation_beacon": activation_beacon,
            "solution_leakage_canary": {
                "canary_id": f"{spec.task_id}-solution-canary",
                "forbidden_token": f"GHB_{spec.task_id.replace('-', '_')}_SOLUTION_CANARY",
            },
            "hidden_isomorphic_variant_digest": isomorphic_digest,
        },
        "golden_graph": _golden_graph(),
        "metamorphic_relations": _metamorphic_relations(spec.task_id),
    }
    _write_json(task_root / "task-manifest.json", manifest)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("task_ids", nargs="*", choices=sorted(SPECS))
    arguments = parser.parse_args()
    selected = arguments.task_ids or sorted(SPECS)
    for task_id in selected:
        build_task(SPECS[task_id])
        print(f"built {task_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
