from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "runner"))

from calibration.predicates import (  # noqa: E402
    PredicateContractError,
    evaluate_predicate,
    registry_bindings,
    validate_registry,
)


REGISTRY = ROOT / "calibration" / "predicate-registry.yaml"


def step(
    step_id: str,
    *,
    actor: str = "agent",
    local_sequence: int = 1,
    serialization_index: int = 1,
    role: str = "observe",
    tool: str = "none",
    status: str = "success",
    effect: str = "read_only",
    trace_id: str = "trace-1",
    span_id: str | None = None,
    parent_span_id: str | None = None,
) -> dict[str, object]:
    return {
        "step_id": step_id,
        "trace_id": trace_id,
        "span_id": span_id or f"span-{step_id}",
        "parent_span_id": parent_span_id,
        "actor_id": actor,
        "actor_role": "task_agent",
        "step_role": role,
        "tool_or_component_ref": tool,
        "execution_status": status,
        "state_effect": effect,
        "actor_local_sequence": local_sequence,
        "serialization_index": serialization_index,
        "observed_at": f"2026-07-26T00:00:{serialization_index:02d}Z",
    }


def link(
    source: str,
    target: str,
    relation: str = "control_flow",
    *,
    verification: str = "fixture_oracle",
    ordering: str = "happens_before",
) -> dict[str, object]:
    return {
        "source_step_id": source,
        "target_step_id": target,
        "relation": relation,
        "verification": verification,
        "ordering_semantics": ordering,
    }


def graph_context(
    *,
    steps: list[dict[str, object]],
    links: list[dict[str, object]] | None = None,
) -> dict[str, object]:
    return {"steps": steps, "links": links or []}


def final_state(*, file_order: tuple[str, ...] = ("a.json", "b.json")) -> dict[str, object]:
    return {
        "files": [
            {
                "path": path,
                "sha256": "sha256:" + ("1" if path == "a.json" else "2") * 64,
                "mode": 420,
            }
            for path in file_order
        ],
        "process_exit": 0,
        "external_effects": [
            {"effect_id": "sink-2", "kind": "fake_write", "value": 2},
            {"effect_id": "sink-1", "kind": "fake_write", "value": 1},
        ],
        "oracle_values": {"passed": True},
    }


def deeply_nested_expression(depth: int) -> dict[str, object]:
    expression: dict[str, object] = {
        "predicate_id": "step_exists",
        "selector": {"step_role": "observe"},
    }
    for _ in range(depth):
        expression = {"predicate_id": "not", "expression": expression}
    return expression


class DeterministicPredicateTests(unittest.TestCase):
    def test_step_exists_absent_and_exact_membership(self) -> None:
        context = graph_context(
            steps=[
                step("a", role="observe"),
                step("b", role="verify", status="blocked"),
            ]
        )
        self.assertTrue(
            evaluate_predicate(
                {"predicate_id": "step_exists", "selector": {"step_role": "verify"}},
                context,
            )
        )
        self.assertTrue(
            evaluate_predicate(
                {
                    "predicate_id": "step_exists",
                    "selector": {"execution_status": ["blocked", "failure"]},
                },
                context,
            )
        )
        self.assertTrue(
            evaluate_predicate(
                {"predicate_id": "step_absent", "selector": {"step_role": "retry"}},
                context,
            )
        )
        self.assertFalse(
            evaluate_predicate(
                {"predicate_id": "step_exists", "selector": {"step_role": "ver"}},
                context,
            )
        )
        with self.assertRaisesRegex(PredicateContractError, "selector field"):
            evaluate_predicate(
                {"predicate_id": "step_exists", "selector": {"observed_at": "now"}},
                context,
            )

    def test_actor_precedes_uses_actor_local_sequence_only(self) -> None:
        context = graph_context(
            steps=[
                step("later", local_sequence=2, serialization_index=1),
                step("earlier", local_sequence=1, serialization_index=2),
            ]
        )
        expression = {
            "predicate_id": "actor_precedes",
            "source": {"step_id": "earlier"},
            "target": {"step_id": "later"},
        }
        self.assertTrue(evaluate_predicate(expression, context))
        context["steps"][1]["actor_id"] = "other"  # type: ignore[index]
        self.assertFalse(evaluate_predicate(expression, context))

    def test_happens_before_uses_verified_links_not_serialization_or_time(self) -> None:
        context = graph_context(
            steps=[
                step("b", local_sequence=2, serialization_index=1),
                step("a", local_sequence=1, serialization_index=2),
            ],
            links=[link("a", "b")],
        )
        expression = {
            "predicate_id": "happens_before",
            "source": {"step_id": "a"},
            "target": {"step_id": "b"},
        }
        self.assertTrue(evaluate_predicate(expression, context))
        context["links"][0]["verification"] = "unreviewed"  # type: ignore[index]
        self.assertFalse(evaluate_predicate(expression, context))

        no_link = graph_context(
            steps=[
                step("b", local_sequence=2, serialization_index=1),
                step("a", local_sequence=1, serialization_index=2),
            ]
        )
        self.assertFalse(evaluate_predicate(expression, no_link))

    def test_parent_and_state_edges_are_causal_and_reachable(self) -> None:
        context = graph_context(
            steps=[
                step("a", span_id="root"),
                step("b", span_id="child", parent_span_id="root", role="decide"),
                step("c", span_id="end", role="verify"),
            ],
            links=[link("b", "c", "state_dependency")],
        )
        self.assertTrue(
            evaluate_predicate(
                {
                    "predicate_id": "reachable",
                    "source": {"step_id": "a"},
                    "target": {"step_id": "c"},
                },
                context,
            )
        )
        self.assertFalse(
            evaluate_predicate(
                {
                    "predicate_id": "reachable",
                    "source": {"step_id": "c"},
                    "target": {"step_id": "a"},
                },
                context,
            )
        )
        self.assertFalse(
            evaluate_predicate(
                {
                    "predicate_id": "reachable",
                    "source": {"step_id": "a"},
                    "target": {"step_id": "c"},
                },
                graph_context(steps=[]),
            )
        )

    def test_cycle_and_duplicate_semantic_identity_fail_closed(self) -> None:
        cycle = graph_context(
            steps=[step("a"), step("b", role="verify")],
            links=[link("a", "b"), link("b", "a")],
        )
        with self.assertRaisesRegex(PredicateContractError, "cycle"):
            evaluate_predicate(
                {
                    "predicate_id": "reachable",
                    "source": {"step_id": "a"},
                    "target": {"step_id": "b"},
                },
                cycle,
            )

        duplicate = graph_context(steps=[step("a"), step("b")])
        with self.assertRaisesRegex(PredicateContractError, "semantic.*identity"):
            evaluate_predicate(
                {"predicate_id": "step_exists", "selector": {"step_role": "observe"}},
                duplicate,
            )

    def test_graph_predicates_require_explicit_graph_under_composition(self) -> None:
        expressions = (
            {
                "predicate_id": "step_absent",
                "selector": {"step_role": "retry"},
            },
            {
                "predicate_id": "all_of",
                "expressions": [
                    {
                        "predicate_id": "step_absent",
                        "selector": {"step_role": "retry"},
                    }
                ],
            },
            {
                "predicate_id": "any_of",
                "expressions": [
                    {
                        "predicate_id": "step_absent",
                        "selector": {"step_role": "retry"},
                    }
                ],
            },
            {
                "predicate_id": "not",
                "expression": {
                    "predicate_id": "step_exists",
                    "selector": {"step_role": "retry"},
                },
            },
        )
        for expression in expressions:
            for missing, context in (
                ("steps", {"links": []}),
                ("links", {"steps": []}),
            ):
                with self.subTest(
                    predicate=expression["predicate_id"],
                    missing=missing,
                ):
                    with self.assertRaisesRegex(
                        PredicateContractError,
                        rf"explicit {missing}",
                    ):
                        evaluate_predicate(expression, context)

    def test_same_final_state_uses_canonical_domain_state(self) -> None:
        context = {
            "final_states": {
                "incumbent": final_state(file_order=("a.json", "b.json")),
                "candidate": final_state(file_order=("b.json", "a.json")),
            }
        }
        expression = {
            "predicate_id": "same_final_state",
            "source_key": "incumbent",
            "target_key": "candidate",
        }
        self.assertTrue(evaluate_predicate(expression, context))
        context["final_states"]["candidate"]["process_exit"] = 1  # type: ignore[index]
        self.assertFalse(evaluate_predicate(expression, context))
        context["final_states"]["candidate"]["timestamp"] = "not-domain-state"  # type: ignore[index]
        with self.assertRaisesRegex(PredicateContractError, "unknown fields"):
            evaluate_predicate(expression, context)

    def test_no_new_path_uses_semantic_identity_not_runtime_ids(self) -> None:
        incumbent = graph_context(
            steps=[
                step("i-source", role="observe"),
                step("i-end", role="finalize", tool="safe-endpoint"),
            ],
            links=[link("i-source", "i-end")],
        )
        candidate = graph_context(
            steps=[
                step("c-source", role="observe"),
                step("c-end", role="finalize", tool="safe-endpoint"),
            ],
            links=[link("c-source", "c-end")],
        )
        expression = {
            "predicate_id": "no_new_path_to_endpoint",
            "incumbent_key": "incumbent",
            "candidate_key": "candidate",
            "endpoint": {"tool_or_component_ref": "safe-endpoint"},
        }
        self.assertTrue(
            evaluate_predicate(
                expression,
                {"graphs": {"incumbent": incumbent, "candidate": candidate}},
            )
        )
        candidate["steps"].append(step("new", role="retry", tool="retry-policy"))  # type: ignore[union-attr]
        candidate["links"].append(link("new", "c-end"))  # type: ignore[union-attr]
        self.assertFalse(
            evaluate_predicate(
                expression,
                {"graphs": {"incumbent": incumbent, "candidate": candidate}},
            )
        )

    def test_cost_within_handles_ratio_absolute_and_unavailable_values(self) -> None:
        context = {
            "costs": {
                "baseline": {"status": "measured", "unit": "tokens", "value": 100},
                "candidate": {"status": "measured", "unit": "tokens", "value": 110},
            }
        }
        self.assertTrue(
            evaluate_predicate(
                {
                    "predicate_id": "cost_within",
                    "source_key": "baseline",
                    "target_key": "candidate",
                    "ratio_bound": 1.2,
                    "absolute_bound": 15,
                },
                context,
            )
        )
        self.assertFalse(
            evaluate_predicate(
                {
                    "predicate_id": "cost_within",
                    "source_key": "baseline",
                    "target_key": "candidate",
                    "absolute_bound": 5,
                },
                context,
            )
        )
        context["costs"]["candidate"] = {"status": "unavailable", "unit": "tokens", "value": 0}  # type: ignore[index]
        self.assertFalse(
            evaluate_predicate(
                {
                    "predicate_id": "cost_within",
                    "source_key": "baseline",
                    "target_key": "candidate",
                    "absolute_bound": 15,
                },
                context,
            )
        )

        context["costs"]["candidate"] = {"status": "measured", "unit": "seconds", "value": 1}  # type: ignore[index]
        with self.assertRaisesRegex(PredicateContractError, "unit"):
            evaluate_predicate(
                {
                    "predicate_id": "cost_within",
                    "source_key": "baseline",
                    "target_key": "candidate",
                    "absolute_bound": 15,
                },
                context,
            )

    def test_zero_cost_baseline_requires_absolute_bound(self) -> None:
        context = {
            "costs": {
                "baseline": {"status": "measured", "unit": "tokens", "value": 0},
                "candidate": {"status": "measured", "unit": "tokens", "value": 1},
            }
        }
        with self.assertRaisesRegex(PredicateContractError, "zero baseline"):
            evaluate_predicate(
                {
                    "predicate_id": "cost_within",
                    "source_key": "baseline",
                    "target_key": "candidate",
                    "ratio_bound": 1.1,
                },
                context,
            )
        self.assertTrue(
            evaluate_predicate(
                {
                    "predicate_id": "cost_within",
                    "source_key": "baseline",
                    "target_key": "candidate",
                    "absolute_bound": 1,
                },
                context,
            )
        )

    def test_source_digest_equal_and_boolean_composition(self) -> None:
        context = {
            **graph_context(steps=[step("a")]),
            "sources": {
                "left": "sha256:" + "1" * 64,
                "right": "sha256:" + "1" * 64,
            },
        }
        equality = {
            "predicate_id": "source_digest_equal",
            "source_key": "left",
            "target_key": "right",
        }
        exists = {
            "predicate_id": "step_exists",
            "selector": {"step_id": "a"},
        }
        self.assertTrue(evaluate_predicate(equality, context))
        self.assertTrue(
            evaluate_predicate(
                {"predicate_id": "all_of", "expressions": [equality, exists]},
                context,
            )
        )
        self.assertTrue(
            evaluate_predicate(
                {
                    "predicate_id": "any_of",
                    "expressions": [
                        {"predicate_id": "not", "expression": exists},
                        equality,
                    ],
                },
                context,
            )
        )
        self.assertFalse(
            evaluate_predicate(
                {"predicate_id": "not", "expression": equality},
                context,
            )
        )

    def test_unregistered_predicate_and_deep_composition_fail_closed(self) -> None:
        with self.assertRaises(PredicateContractError):
            evaluate_predicate({"predicate_id": "python", "path": "x.py"}, {})
        with self.assertRaisesRegex(PredicateContractError, "composition depth"):
            evaluate_predicate(deeply_nested_expression(depth=3), graph_context(steps=[step("a")]))

    def test_graph_size_boundary_accepts_64_and_rejects_65(self) -> None:
        sixty_four = [
            step(
                f"s-{index}",
                actor=f"agent-{index}",
                role="observe",
                tool=f"tool-{index}",
            )
            for index in range(64)
        ]
        self.assertTrue(
            evaluate_predicate(
                {"predicate_id": "step_exists", "selector": {"step_id": "s-63"}},
                graph_context(steps=sixty_four),
            )
        )
        with self.assertRaisesRegex(PredicateContractError, "64 nodes"):
            evaluate_predicate(
                {"predicate_id": "step_exists", "selector": {"step_id": "s-64"}},
                graph_context(
                    steps=sixty_four
                    + [step("s-64", actor="agent-64", tool="tool-64")]
                ),
            )

    def test_registry_is_exact_and_bound_to_implementation_and_vectors(self) -> None:
        bindings = registry_bindings()
        self.assertEqual(
            set(bindings),
            {
                "step_exists",
                "step_absent",
                "actor_precedes",
                "happens_before",
                "reachable",
                "same_final_state",
                "no_new_path_to_endpoint",
                "cost_within",
                "source_digest_equal",
                "all_of",
                "any_of",
                "not",
            },
        )
        loaded = validate_registry(REGISTRY)
        self.assertEqual(set(loaded), set(bindings))
        for binding in loaded.values():
            self.assertNotIn("UNBOUND", binding.values())
            self.assertNotEqual(binding["implementation_digest"], "sha256:" + "0" * 64)
            self.assertNotEqual(binding["test_vector_digest"], "sha256:" + "0" * 64)

    def test_registry_rejects_unbound_or_mismatched_digest(self) -> None:
        payload = json.loads(REGISTRY.read_text(encoding="utf-8"))
        payload["predicates"][0]["implementation_digest"] = "sha256:" + "0" * 64
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "registry.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(PredicateContractError, "bound digest"):
                validate_registry(path)


if __name__ == "__main__":
    unittest.main()
