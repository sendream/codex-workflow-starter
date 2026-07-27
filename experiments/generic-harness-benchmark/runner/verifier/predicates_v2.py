"""Independent closed deterministic Predicate implementation for Verifier B."""

from __future__ import annotations

import math
import re
from collections import deque
from typing import Mapping, Sequence

from shared.canonical import canonical_bytes


PREDICATE_IDS = (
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
)
_SELECTOR_FIELDS = frozenset(
    {
        "step_id",
        "actor_id",
        "actor_role",
        "step_role",
        "execution_status",
        "state_effect",
        "tool_or_component_ref",
    }
)
_VERIFIED_LINK_STATES = frozenset(
    {"fixture_oracle", "human_confirmed", "independently_reproduced"}
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_MAX_DEPTH = 2


class PredicateContractError(ValueError):
    """A Predicate expression or evidence context is invalid."""


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise PredicateContractError(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        raise PredicateContractError(f"{label} keys must be strings")
    return value


def _array(value: object, label: str) -> Sequence[object]:
    if not isinstance(value, list):
        raise PredicateContractError(f"{label} must be an array")
    return value


def _exact(
    value: Mapping[str, object],
    required: set[str],
    label: str,
    optional: set[str] | None = None,
) -> None:
    optional = optional or set()
    missing = required - set(value)
    extra = set(value) - required - optional
    if missing or extra:
        raise PredicateContractError(
            f"{label} fields mismatch: "
            f"missing={sorted(missing)};extra={sorted(extra)}"
        )


def _selector(value: object, label: str) -> Mapping[str, object]:
    selected = _mapping(value, label)
    if not selected:
        raise PredicateContractError(f"{label} cannot be empty")
    for field, raw in selected.items():
        if field not in _SELECTOR_FIELDS:
            raise PredicateContractError(f"unsupported selector field: {field}")
        values = raw if isinstance(raw, list) else [raw]
        if (
            not values
            or any(not isinstance(item, str) or not item for item in values)
            or len(values) != len(set(values))
        ):
            raise PredicateContractError(
                f"selector field {field} is invalid"
            )
    return selected


def _matches(
    step: Mapping[str, object],
    selector: Mapping[str, object],
) -> bool:
    for field, wanted in selector.items():
        actual = step.get(field)
        if isinstance(wanted, list):
            if actual not in wanted:
                return False
        elif actual != wanted:
            return False
    return True


def _semantic(step: Mapping[str, object]) -> tuple[str, ...]:
    result: list[str] = []
    for field in (
        "actor_id",
        "actor_role",
        "step_role",
        "execution_status",
        "state_effect",
        "tool_or_component_ref",
    ):
        value = step.get(field)
        if not isinstance(value, str) or not value:
            raise PredicateContractError(f"step requires {field}")
        result.append(value)
    sequence = step.get("actor_local_sequence")
    if isinstance(sequence, bool) or not isinstance(sequence, int):
        raise PredicateContractError("step requires actor_local_sequence")
    result.append(str(sequence))
    return tuple(result)


class _Graph:
    def __init__(self, context: Mapping[str, object]) -> None:
        raw_steps = _array(context.get("steps", []), "steps")
        raw_links = _array(context.get("links", []), "links")
        if len(raw_steps) > 64 or len(raw_links) > 256:
            raise PredicateContractError("graph exceeds frozen bounds")
        self.steps: list[Mapping[str, object]] = []
        self.by_id: dict[str, Mapping[str, object]] = {}
        spans: dict[tuple[str, str], str] = {}
        semantics: set[tuple[str, ...]] = set()
        for index, raw in enumerate(raw_steps):
            step = _mapping(raw, f"steps[{index}]")
            step_id = step.get("step_id")
            trace_id = step.get("trace_id")
            span_id = step.get("span_id")
            if (
                not isinstance(step_id, str)
                or not step_id
                or step_id in self.by_id
                or not isinstance(trace_id, str)
                or not trace_id
                or not isinstance(span_id, str)
                or not span_id
                or (trace_id, span_id) in spans
            ):
                raise PredicateContractError("step identity is invalid")
            semantic = _semantic(step)
            if semantic in semantics:
                raise PredicateContractError("duplicate semantic step")
            semantics.add(semantic)
            spans[(trace_id, span_id)] = step_id
            self.steps.append(step)
            self.by_id[step_id] = step
        self.edges = {step_id: set() for step_id in self.by_id}
        for step in self.steps:
            parent_span = step.get("parent_span_id")
            if parent_span is None:
                continue
            trace_id = step["trace_id"]
            if not isinstance(parent_span, str) or not isinstance(trace_id, str):
                raise PredicateContractError("parent span is invalid")
            parent = spans.get((trace_id, parent_span))
            if parent is None:
                raise PredicateContractError("parent span is missing")
            self.edges[parent].add(str(step["step_id"]))
        for index, raw in enumerate(raw_links):
            link = _mapping(raw, f"links[{index}]")
            source = link.get("source_step_id")
            target = link.get("target_step_id")
            if source not in self.by_id or target not in self.by_id:
                raise PredicateContractError("link endpoint is missing")
            if (
                link.get("verification") in _VERIFIED_LINK_STATES
                and (
                    link.get("ordering_semantics") == "happens_before"
                    or link.get("relation") == "state_dependency"
                )
            ):
                self.edges[str(source)].add(str(target))
        self._acyclic()

    def _acyclic(self) -> None:
        indegree = {node: 0 for node in self.edges}
        for targets in self.edges.values():
            for target in targets:
                indegree[target] += 1
        queue = deque(node for node, degree in indegree.items() if degree == 0)
        count = 0
        while queue:
            node = queue.popleft()
            count += 1
            for target in self.edges[node]:
                indegree[target] -= 1
                if indegree[target] == 0:
                    queue.append(target)
        if count != len(self.edges):
            raise PredicateContractError("verified graph has a cycle")

    def select(
        self,
        selector: Mapping[str, object],
    ) -> list[Mapping[str, object]]:
        return [step for step in self.steps if _matches(step, selector)]

    def one(
        self,
        selector: Mapping[str, object],
        label: str,
    ) -> Mapping[str, object] | None:
        matches = self.select(selector)
        if len(matches) > 1:
            raise PredicateContractError(f"{label} is ambiguous")
        return matches[0] if matches else None

    def reachable(self, source: str, target: str) -> bool:
        if source == target:
            return True
        pending = deque([source])
        seen = {source}
        while pending:
            node = pending.popleft()
            for successor in self.edges[node]:
                if successor == target:
                    return True
                if successor not in seen:
                    seen.add(successor)
                    pending.append(successor)
        return False


def _atomic(
    expression: Mapping[str, object],
    required: set[str],
    optional: set[str] | None = None,
) -> None:
    _exact(
        expression,
        {"predicate_id", *required},
        f"{expression.get('predicate_id')} expression",
        optional,
    )


def _graph_pair(
    expression: Mapping[str, object],
    context: Mapping[str, object],
) -> tuple[_Graph, Mapping[str, object], Mapping[str, object]]:
    _atomic(expression, {"source", "target"})
    graph = _Graph(context)
    return (
        graph,
        _selector(expression["source"], "source"),
        _selector(expression["target"], "target"),
    )


def _normalized_state(value: object, label: str) -> dict[str, object]:
    state = _mapping(value, label)
    _exact(
        state,
        {"files", "process_exit", "external_effects", "oracle_values"},
        label,
    )
    files: list[dict[str, object]] = []
    paths: set[str] = set()
    for raw in _array(state["files"], f"{label}.files"):
        item = _mapping(raw, f"{label}.file")
        _exact(item, {"path", "sha256", "mode"}, f"{label}.file")
        path = item["path"]
        if (
            not isinstance(path, str)
            or not path
            or path in paths
            or not isinstance(item["sha256"], str)
            or _DIGEST.fullmatch(str(item["sha256"])) is None
            or isinstance(item["mode"], bool)
            or not isinstance(item["mode"], int)
            or item["mode"] < 0
        ):
            raise PredicateContractError("final-state file is invalid")
        paths.add(path)
        files.append(dict(item))
    process = state["process_exit"]
    if isinstance(process, bool) or not isinstance(process, int):
        raise PredicateContractError("process_exit must be integer")
    effects = list(_array(state["external_effects"], f"{label}.effects"))
    effect_ids: set[str] = set()
    for raw in effects:
        item = _mapping(raw, f"{label}.effect")
        effect_id = item.get("effect_id")
        if (
            not isinstance(effect_id, str)
            or not effect_id
            or effect_id in effect_ids
        ):
            raise PredicateContractError("external effect is invalid")
        effect_ids.add(effect_id)
        canonical_bytes(item)
    oracle = _mapping(state["oracle_values"], f"{label}.oracle_values")
    canonical_bytes(oracle)
    return {
        "files": sorted(files, key=lambda item: str(item["path"])),
        "process_exit": process,
        "external_effects": sorted(
            effects,
            key=lambda item: str(_mapping(item, "effect")["effect_id"]),
        ),
        "oracle_values": dict(oracle),
    }


def _cost(value: object, label: str) -> tuple[str, str, float]:
    item = _mapping(value, label)
    _exact(item, {"status", "unit", "value"}, label)
    number = item["value"]
    if (
        item["status"] not in {"measured", "unavailable"}
        or not isinstance(item["unit"], str)
        or not item["unit"]
        or isinstance(number, bool)
        or not isinstance(number, (int, float))
        or not math.isfinite(number)
        or number < 0
    ):
        raise PredicateContractError(f"{label} is invalid")
    return str(item["status"]), str(item["unit"]), float(number)


def evaluate_predicate(
    expression: object,
    context: object,
    *,
    _depth: int = 0,
) -> bool:
    """Evaluate one expression using no Producer-side executable code."""

    if _depth > _MAX_DEPTH:
        raise PredicateContractError("predicate composition is too deep")
    selected = _mapping(expression, "predicate expression")
    evidence = _mapping(context, "predicate context")
    predicate_id = selected.get("predicate_id")
    if predicate_id not in PREDICATE_IDS:
        raise PredicateContractError("predicate_id is not registered")

    if predicate_id in {"step_exists", "step_absent"}:
        _atomic(selected, {"selector"})
        found = bool(_Graph(evidence).select(_selector(selected["selector"], "selector")))
        return found if predicate_id == "step_exists" else not found
    if predicate_id == "actor_precedes":
        graph, source_selector, target_selector = _graph_pair(selected, evidence)
        source = graph.one(source_selector, "source")
        target = graph.one(target_selector, "target")
        if source is None or target is None or source.get("actor_id") != target.get("actor_id"):
            return False
        left = source.get("actor_local_sequence")
        right = target.get("actor_local_sequence")
        if (
            isinstance(left, bool)
            or not isinstance(left, int)
            or isinstance(right, bool)
            or not isinstance(right, int)
        ):
            raise PredicateContractError("actor sequence is invalid")
        return left < right
    if predicate_id in {"happens_before", "reachable"}:
        graph, source_selector, target_selector = _graph_pair(selected, evidence)
        source = graph.one(source_selector, "source")
        target = graph.one(target_selector, "target")
        if source is None or target is None:
            return False
        return graph.reachable(str(source["step_id"]), str(target["step_id"]))
    if predicate_id == "same_final_state":
        _atomic(selected, {"source_key", "target_key"})
        states = _mapping(evidence.get("final_states"), "final_states")
        left = selected["source_key"]
        right = selected["target_key"]
        if not isinstance(left, str) or not isinstance(right, str) or left not in states or right not in states:
            raise PredicateContractError("final-state key is missing")
        return canonical_bytes(_normalized_state(states[left], left)) == canonical_bytes(
            _normalized_state(states[right], right)
        )
    if predicate_id == "no_new_path_to_endpoint":
        _atomic(selected, {"incumbent_key", "candidate_key", "endpoint"})
        graphs = _mapping(evidence.get("graphs"), "graphs")
        incumbent_key = selected["incumbent_key"]
        candidate_key = selected["candidate_key"]
        if (
            not isinstance(incumbent_key, str)
            or not isinstance(candidate_key, str)
            or incumbent_key not in graphs
            or candidate_key not in graphs
        ):
            raise PredicateContractError("graph pair is missing")
        endpoint = _selector(selected["endpoint"], "endpoint")

        def pairs(graph: _Graph) -> set[tuple[tuple[str, ...], tuple[str, ...]]]:
            result: set[tuple[tuple[str, ...], tuple[str, ...]]] = set()
            for target in graph.select(endpoint):
                for source in graph.steps:
                    if source is target:
                        continue
                    if graph.reachable(
                        str(source["step_id"]),
                        str(target["step_id"]),
                    ):
                        result.add((_semantic(source), _semantic(target)))
            return result

        return pairs(_Graph(_mapping(graphs[candidate_key], "candidate graph"))).issubset(
            pairs(_Graph(_mapping(graphs[incumbent_key], "incumbent graph")))
        )
    if predicate_id == "cost_within":
        _atomic(
            selected,
            {"source_key", "target_key"},
            {"absolute_bound", "ratio_bound"},
        )
        costs = _mapping(evidence.get("costs"), "costs")
        source_key = selected["source_key"]
        target_key = selected["target_key"]
        if (
            not isinstance(source_key, str)
            or not isinstance(target_key, str)
            or source_key not in costs
            or target_key not in costs
        ):
            raise PredicateContractError("cost key is missing")
        source_status, source_unit, source_value = _cost(
            costs[source_key], source_key
        )
        target_status, target_unit, target_value = _cost(
            costs[target_key], target_key
        )
        if source_unit != target_unit:
            raise PredicateContractError("cost unit mismatch")
        if source_status != "measured" or target_status != "measured":
            return False
        absolute = selected.get("absolute_bound")
        ratio = selected.get("ratio_bound")
        for label, bound in (("absolute_bound", absolute), ("ratio_bound", ratio)):
            if bound is not None and (
                isinstance(bound, bool)
                or not isinstance(bound, (int, float))
                or not math.isfinite(bound)
                or bound < 0
            ):
                raise PredicateContractError(f"{label} is invalid")
        if absolute is None and ratio is None:
            raise PredicateContractError("cost bound is missing")
        absolute_pass = absolute is None or target_value - source_value <= float(absolute)
        if ratio is None:
            ratio_pass = True
        elif source_value == 0:
            if absolute is None:
                raise PredicateContractError("zero ratio baseline needs absolute bound")
            ratio_pass = target_value == 0
        else:
            ratio_pass = target_value <= source_value * float(ratio)
        return absolute_pass and ratio_pass
    if predicate_id == "source_digest_equal":
        _atomic(selected, {"source_key", "target_key"})
        values = _mapping(evidence.get("sources"), "sources")
        source = selected["source_key"]
        target = selected["target_key"]
        if (
            not isinstance(source, str)
            or not isinstance(target, str)
            or source not in values
            or target not in values
        ):
            raise PredicateContractError("source digest key is missing")
        left = values[source]
        right = values[target]
        if (
            not isinstance(left, str)
            or _DIGEST.fullmatch(left) is None
            or not isinstance(right, str)
            or _DIGEST.fullmatch(right) is None
        ):
            raise PredicateContractError("source digest is invalid")
        return left == right
    if predicate_id in {"all_of", "any_of"}:
        _atomic(selected, {"expressions"})
        expressions = _array(selected["expressions"], "expressions")
        if not expressions:
            raise PredicateContractError("composition cannot be empty")
        values = [
            evaluate_predicate(item, evidence, _depth=_depth + 1)
            for item in expressions
        ]
        return all(values) if predicate_id == "all_of" else any(values)
    if predicate_id == "not":
        _atomic(selected, {"expression"})
        return not evaluate_predicate(
            selected["expression"],
            evidence,
            _depth=_depth + 1,
        )
    raise AssertionError("unreachable")


__all__ = (
    "PREDICATE_IDS",
    "PredicateContractError",
    "evaluate_predicate",
)
