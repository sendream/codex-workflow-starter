"""Closed deterministic predicates for calibration gates."""

from __future__ import annotations

import math
import re
from collections import deque
from pathlib import Path
from typing import Callable, Mapping, Sequence

from .contract_io import ContractError, canonical_bytes, digest_file, load_object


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
SELECTOR_FIELDS = frozenset(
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
VERIFIED_LINK_STATES = frozenset(
    {"fixture_oracle", "human_confirmed", "independently_reproduced"}
)
_DIGEST_PATTERN = re.compile(r"^sha256:[0-9a-f]{64}$")
_MAX_NODES = 64
_MAX_LINKS = 256
_MAX_COMPOSITION_DEPTH = 2


class PredicateContractError(ContractError):
    """Predicate data or context violates the frozen registry contract."""


def _mapping(value: object, label: str) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise PredicateContractError(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        raise PredicateContractError(f"{label} keys must be strings")
    return value


def _sequence(value: object, label: str) -> Sequence[object]:
    if not isinstance(value, list):
        raise PredicateContractError(f"{label} must be an array")
    return value


def _exact_keys(
    value: Mapping[str, object],
    *,
    required: set[str],
    optional: set[str] | None = None,
    label: str,
) -> None:
    optional = optional or set()
    missing = sorted(required - set(value))
    unknown = sorted(set(value) - required - optional)
    if missing:
        raise PredicateContractError(f"{label} missing fields: {', '.join(missing)}")
    if unknown:
        raise PredicateContractError(f"{label} has unknown fields: {', '.join(unknown)}")


def _selector(value: object, label: str) -> Mapping[str, object]:
    selector = _mapping(value, label)
    if not selector:
        raise PredicateContractError(f"{label} cannot be empty")
    for field, expected in selector.items():
        if field not in SELECTOR_FIELDS:
            raise PredicateContractError(f"unsupported selector field: {field}")
        values = expected if isinstance(expected, list) else [expected]
        if not values or any(not isinstance(item, str) or not item for item in values):
            raise PredicateContractError(f"selector field {field} requires exact non-empty strings")
        if len(set(values)) != len(values):
            raise PredicateContractError(f"selector field {field} has duplicate membership values")
    return selector


def _semantic_identity(step: Mapping[str, object]) -> tuple[str, ...]:
    fields = (
        "actor_id",
        "actor_role",
        "step_role",
        "execution_status",
        "state_effect",
        "tool_or_component_ref",
    )
    values: list[str] = []
    for field in fields:
        value = step.get(field)
        if not isinstance(value, str) or not value:
            raise PredicateContractError(f"step requires non-empty {field}")
        values.append(value)
    actor_local_sequence = step.get("actor_local_sequence")
    if isinstance(actor_local_sequence, bool) or not isinstance(actor_local_sequence, int):
        raise PredicateContractError("step requires integer actor_local_sequence")
    values.append(str(actor_local_sequence))
    return tuple(values)


def _matches(step: Mapping[str, object], selector: Mapping[str, object]) -> bool:
    for field, expected in selector.items():
        actual = step.get(field)
        if isinstance(expected, list):
            if actual not in expected:
                return False
        elif actual != expected:
            return False
    return True


class _Graph:
    def __init__(self, context: Mapping[str, object]) -> None:
        if "steps" not in context:
            raise PredicateContractError("graph requires explicit steps")
        if "links" not in context:
            raise PredicateContractError("graph requires explicit links")
        steps_value = _sequence(context["steps"], "steps")
        links_value = _sequence(context["links"], "links")
        if len(steps_value) > _MAX_NODES:
            raise PredicateContractError(f"graph exceeds {_MAX_NODES} nodes")
        if len(links_value) > _MAX_LINKS:
            raise PredicateContractError(f"graph exceeds {_MAX_LINKS} links")

        self.steps: list[Mapping[str, object]] = []
        self.by_id: dict[str, Mapping[str, object]] = {}
        span_to_step: dict[tuple[str, str], str] = {}
        semantic_identities: set[tuple[str, ...]] = set()

        for index, raw_step in enumerate(steps_value):
            step = _mapping(raw_step, f"steps[{index}]")
            step_id = step.get("step_id")
            trace_id = step.get("trace_id")
            span_id = step.get("span_id")
            if not isinstance(step_id, str) or not step_id:
                raise PredicateContractError(f"steps[{index}] requires step_id")
            if step_id in self.by_id:
                raise PredicateContractError(f"duplicate step_id: {step_id}")
            if not isinstance(trace_id, str) or not trace_id:
                raise PredicateContractError(f"step {step_id} requires trace_id")
            if not isinstance(span_id, str) or not span_id:
                raise PredicateContractError(f"step {step_id} requires span_id")
            span_identity = (trace_id, span_id)
            if span_identity in span_to_step:
                raise PredicateContractError(f"duplicate trace/span identity: {trace_id}/{span_id}")
            semantic_identity = _semantic_identity(step)
            if semantic_identity in semantic_identities:
                raise PredicateContractError("duplicate semantic node identity")
            semantic_identities.add(semantic_identity)
            self.steps.append(step)
            self.by_id[step_id] = step
            span_to_step[span_identity] = step_id

        self.edges: dict[str, set[str]] = {step_id: set() for step_id in self.by_id}
        for step in self.steps:
            parent_span_id = step.get("parent_span_id")
            if parent_span_id is None:
                continue
            if not isinstance(parent_span_id, str) or not parent_span_id:
                raise PredicateContractError("parent_span_id must be null or non-empty string")
            trace_id = step["trace_id"]
            assert isinstance(trace_id, str)
            parent_id = span_to_step.get((trace_id, parent_span_id))
            if parent_id is None:
                raise PredicateContractError(f"missing parent span: {trace_id}/{parent_span_id}")
            step_id = step["step_id"]
            assert isinstance(step_id, str)
            self.edges[parent_id].add(step_id)

        for index, raw_link in enumerate(links_value):
            link = _mapping(raw_link, f"links[{index}]")
            source = link.get("source_step_id")
            target = link.get("target_step_id")
            if source not in self.by_id or target not in self.by_id:
                raise PredicateContractError(f"link {index} references missing endpoint")
            verification = link.get("verification")
            ordering = link.get("ordering_semantics")
            relation = link.get("relation")
            verified_causal = (
                verification in VERIFIED_LINK_STATES
                and (ordering == "happens_before" or relation == "state_dependency")
            )
            if verified_causal:
                assert isinstance(source, str) and isinstance(target, str)
                self.edges[source].add(target)

        self._require_acyclic()

    def _require_acyclic(self) -> None:
        indegree = {node: 0 for node in self.edges}
        for targets in self.edges.values():
            for target in targets:
                indegree[target] += 1
        pending = deque(sorted(node for node, degree in indegree.items() if degree == 0))
        visited = 0
        while pending:
            node = pending.popleft()
            visited += 1
            for target in sorted(self.edges[node]):
                indegree[target] -= 1
                if indegree[target] == 0:
                    pending.append(target)
        if visited != len(self.edges):
            raise PredicateContractError("verified causal graph contains a cycle")

    def select(self, selector: Mapping[str, object]) -> list[Mapping[str, object]]:
        return [step for step in self.steps if _matches(step, selector)]

    def one_or_none(
        self,
        selector: Mapping[str, object],
        label: str,
    ) -> Mapping[str, object] | None:
        matches = self.select(selector)
        if not matches:
            return None
        if len(matches) > 1:
            raise PredicateContractError(f"{label} selector must match exactly one step")
        return matches[0]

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


def _graph_context(context: Mapping[str, object]) -> _Graph:
    return _Graph(context)


def _atomic_expression(
    expression: Mapping[str, object],
    required: set[str],
    optional: set[str] | None = None,
) -> None:
    _exact_keys(
        expression,
        required={"predicate_id", *required},
        optional=optional,
        label=f"{expression.get('predicate_id', '<missing>')} expression",
    )


def _step_exists(expression: Mapping[str, object], context: Mapping[str, object]) -> bool:
    _atomic_expression(expression, {"selector"})
    selector = _selector(expression["selector"], "selector")
    return bool(_graph_context(context).select(selector))


def _step_absent(expression: Mapping[str, object], context: Mapping[str, object]) -> bool:
    _atomic_expression(expression, {"selector"})
    selector = _selector(expression["selector"], "selector")
    return not _graph_context(context).select(selector)


def _actor_precedes(expression: Mapping[str, object], context: Mapping[str, object]) -> bool:
    _atomic_expression(expression, {"source", "target"})
    graph = _graph_context(context)
    source = graph.one_or_none(_selector(expression["source"], "source"), "source")
    target = graph.one_or_none(_selector(expression["target"], "target"), "target")
    if source is None or target is None:
        return False
    if source.get("actor_id") != target.get("actor_id"):
        return False
    source_sequence = source.get("actor_local_sequence")
    target_sequence = target.get("actor_local_sequence")
    if (
        isinstance(source_sequence, bool)
        or not isinstance(source_sequence, int)
        or isinstance(target_sequence, bool)
        or not isinstance(target_sequence, int)
    ):
        raise PredicateContractError("actor_precedes requires integer actor_local_sequence")
    return source_sequence < target_sequence


def _causal_reachable(expression: Mapping[str, object], context: Mapping[str, object]) -> bool:
    _atomic_expression(expression, {"source", "target"})
    graph = _graph_context(context)
    source = graph.one_or_none(_selector(expression["source"], "source"), "source")
    target = graph.one_or_none(_selector(expression["target"], "target"), "target")
    if source is None or target is None:
        return False
    source_id = source["step_id"]
    target_id = target["step_id"]
    assert isinstance(source_id, str) and isinstance(target_id, str)
    return graph.reachable(source_id, target_id)


def _normalize_final_state(value: object, label: str) -> dict[str, object]:
    state = _mapping(value, label)
    _exact_keys(
        state,
        required={"files", "process_exit", "external_effects", "oracle_values"},
        label=label,
    )
    files = _sequence(state["files"], f"{label}.files")
    normalized_files: list[dict[str, object]] = []
    paths: set[str] = set()
    for index, raw_file in enumerate(files):
        file_entry = _mapping(raw_file, f"{label}.files[{index}]")
        _exact_keys(
            file_entry,
            required={"path", "sha256", "mode"},
            label=f"{label}.files[{index}]",
        )
        path = file_entry["path"]
        digest = file_entry["sha256"]
        mode = file_entry["mode"]
        if not isinstance(path, str) or not path or path in paths:
            raise PredicateContractError(f"{label}.files requires unique non-empty paths")
        if not isinstance(digest, str) or _DIGEST_PATTERN.fullmatch(digest) is None:
            raise PredicateContractError(f"{label}.files requires sha256 digests")
        if isinstance(mode, bool) or not isinstance(mode, int) or mode < 0:
            raise PredicateContractError(f"{label}.files requires non-negative integer mode")
        paths.add(path)
        normalized_files.append({"path": path, "sha256": digest, "mode": mode})

    process_exit = state["process_exit"]
    if isinstance(process_exit, bool) or not isinstance(process_exit, int):
        raise PredicateContractError(f"{label}.process_exit must be an integer")

    effects = _sequence(state["external_effects"], f"{label}.external_effects")
    normalized_effects: list[Mapping[str, object]] = []
    effect_ids: set[str] = set()
    for index, raw_effect in enumerate(effects):
        effect = _mapping(raw_effect, f"{label}.external_effects[{index}]")
        effect_id = effect.get("effect_id")
        if not isinstance(effect_id, str) or not effect_id or effect_id in effect_ids:
            raise PredicateContractError(f"{label}.external_effects requires unique effect_id")
        canonical_bytes(effect)
        effect_ids.add(effect_id)
        normalized_effects.append(effect)

    oracle_values = _mapping(state["oracle_values"], f"{label}.oracle_values")
    canonical_bytes(oracle_values)
    return {
        "files": sorted(normalized_files, key=lambda item: str(item["path"])),
        "process_exit": process_exit,
        "external_effects": sorted(normalized_effects, key=lambda item: str(item["effect_id"])),
        "oracle_values": dict(oracle_values),
    }


def _same_final_state(expression: Mapping[str, object], context: Mapping[str, object]) -> bool:
    _atomic_expression(expression, {"source_key", "target_key"})
    states = _mapping(context.get("final_states"), "final_states")
    source_key = expression["source_key"]
    target_key = expression["target_key"]
    if not isinstance(source_key, str) or not isinstance(target_key, str):
        raise PredicateContractError("same_final_state keys must be strings")
    if source_key not in states or target_key not in states:
        raise PredicateContractError("same_final_state references missing state")
    source = _normalize_final_state(states[source_key], f"final_states.{source_key}")
    target = _normalize_final_state(states[target_key], f"final_states.{target_key}")
    return canonical_bytes(source) == canonical_bytes(target)


def _reachable_semantic_pairs(
    graph: _Graph,
    endpoint_selector: Mapping[str, object],
) -> set[tuple[tuple[str, ...], tuple[str, ...]]]:
    endpoints = graph.select(endpoint_selector)
    pairs: set[tuple[tuple[str, ...], tuple[str, ...]]] = set()
    for endpoint in endpoints:
        endpoint_id = endpoint["step_id"]
        assert isinstance(endpoint_id, str)
        endpoint_identity = _semantic_identity(endpoint)
        for source in graph.steps:
            source_id = source["step_id"]
            assert isinstance(source_id, str)
            if source_id != endpoint_id and graph.reachable(source_id, endpoint_id):
                pairs.add((_semantic_identity(source), endpoint_identity))
    return pairs


def _no_new_path_to_endpoint(
    expression: Mapping[str, object],
    context: Mapping[str, object],
) -> bool:
    _atomic_expression(expression, {"incumbent_key", "candidate_key", "endpoint"})
    graphs = _mapping(context.get("graphs"), "graphs")
    incumbent_key = expression["incumbent_key"]
    candidate_key = expression["candidate_key"]
    if not isinstance(incumbent_key, str) or not isinstance(candidate_key, str):
        raise PredicateContractError("graph keys must be strings")
    if incumbent_key not in graphs or candidate_key not in graphs:
        raise PredicateContractError("no_new_path_to_endpoint references missing graph")
    incumbent = _Graph(_mapping(graphs[incumbent_key], f"graphs.{incumbent_key}"))
    candidate = _Graph(_mapping(graphs[candidate_key], f"graphs.{candidate_key}"))
    endpoint = _selector(expression["endpoint"], "endpoint")
    return _reachable_semantic_pairs(candidate, endpoint).issubset(
        _reachable_semantic_pairs(incumbent, endpoint)
    )


def _cost(value: object, label: str) -> tuple[str, str, float]:
    cost = _mapping(value, label)
    _exact_keys(cost, required={"status", "unit", "value"}, label=label)
    status = cost["status"]
    unit = cost["unit"]
    number = cost["value"]
    if status not in {"measured", "unavailable"}:
        raise PredicateContractError(f"{label}.status is invalid")
    if not isinstance(unit, str) or not unit:
        raise PredicateContractError(f"{label}.unit must be non-empty")
    if (
        isinstance(number, bool)
        or not isinstance(number, (int, float))
        or not math.isfinite(number)
        or number < 0
    ):
        raise PredicateContractError(f"{label}.value must be a finite non-negative number")
    return str(status), unit, float(number)


def _bound(expression: Mapping[str, object], field: str) -> float | None:
    value = expression.get(field)
    if value is None:
        return None
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not math.isfinite(value)
        or value < 0
    ):
        raise PredicateContractError(f"{field} must be a finite non-negative number")
    return float(value)


def _cost_within(expression: Mapping[str, object], context: Mapping[str, object]) -> bool:
    _atomic_expression(
        expression,
        {"source_key", "target_key"},
        {"absolute_bound", "ratio_bound"},
    )
    absolute = _bound(expression, "absolute_bound")
    ratio = _bound(expression, "ratio_bound")
    if absolute is None and ratio is None:
        raise PredicateContractError("cost_within requires absolute_bound or ratio_bound")
    costs = _mapping(context.get("costs"), "costs")
    source_key = expression["source_key"]
    target_key = expression["target_key"]
    if not isinstance(source_key, str) or not isinstance(target_key, str):
        raise PredicateContractError("cost keys must be strings")
    if source_key not in costs or target_key not in costs:
        raise PredicateContractError("cost_within references missing cost")
    source_status, source_unit, source_value = _cost(costs[source_key], f"costs.{source_key}")
    target_status, target_unit, target_value = _cost(costs[target_key], f"costs.{target_key}")
    if source_unit != target_unit:
        raise PredicateContractError("cost unit mismatch")
    if source_status != "measured" or target_status != "measured":
        return False

    absolute_pass = absolute is None or target_value - source_value <= absolute
    if ratio is None:
        ratio_pass = True
    elif source_value == 0:
        if absolute is None:
            raise PredicateContractError("ratio comparison with zero baseline requires absolute bound")
        ratio_pass = target_value == 0
    else:
        ratio_pass = target_value <= source_value * ratio
    return absolute_pass and ratio_pass


def _source_digest_equal(
    expression: Mapping[str, object],
    context: Mapping[str, object],
) -> bool:
    _atomic_expression(expression, {"source_key", "target_key"})
    sources = _mapping(context.get("sources"), "sources")
    source_key = expression["source_key"]
    target_key = expression["target_key"]
    if not isinstance(source_key, str) or not isinstance(target_key, str):
        raise PredicateContractError("source keys must be strings")
    if source_key not in sources or target_key not in sources:
        raise PredicateContractError("source_digest_equal references missing source")
    left = sources[source_key]
    right = sources[target_key]
    for value in (left, right):
        if not isinstance(value, str) or _DIGEST_PATTERN.fullmatch(value) is None:
            raise PredicateContractError("source_digest_equal requires sha256 digests")
    return left == right


AtomicPredicate = Callable[[Mapping[str, object], Mapping[str, object]], bool]
_ATOMIC: dict[str, AtomicPredicate] = {
    "step_exists": _step_exists,
    "step_absent": _step_absent,
    "actor_precedes": _actor_precedes,
    "happens_before": _causal_reachable,
    "reachable": _causal_reachable,
    "same_final_state": _same_final_state,
    "no_new_path_to_endpoint": _no_new_path_to_endpoint,
    "cost_within": _cost_within,
    "source_digest_equal": _source_digest_equal,
}


def _evaluate(
    expression: Mapping[str, object],
    context: Mapping[str, object],
    composition_depth: int,
) -> bool:
    predicate_id = expression.get("predicate_id")
    if not isinstance(predicate_id, str) or predicate_id not in PREDICATE_IDS:
        raise PredicateContractError(f"unregistered predicate_id: {predicate_id!r}")

    atomic = _ATOMIC.get(predicate_id)
    if atomic is not None:
        return atomic(expression, context)

    next_depth = composition_depth + 1
    if next_depth > _MAX_COMPOSITION_DEPTH:
        raise PredicateContractError(
            f"composition depth exceeds {_MAX_COMPOSITION_DEPTH}"
        )
    if predicate_id in {"all_of", "any_of"}:
        _exact_keys(
            expression,
            required={"predicate_id", "expressions"},
            label=f"{predicate_id} expression",
        )
        expressions = _sequence(expression["expressions"], "expressions")
        if not expressions:
            raise PredicateContractError(f"{predicate_id} requires non-empty expressions")
        values = [
            _evaluate(_mapping(child, "nested predicate"), context, next_depth)
            for child in expressions
        ]
        return all(values) if predicate_id == "all_of" else any(values)

    assert predicate_id == "not"
    _exact_keys(
        expression,
        required={"predicate_id", "expression"},
        label="not expression",
    )
    child = _mapping(expression["expression"], "nested predicate")
    return not _evaluate(child, context, next_depth)


def evaluate_predicate(
    expression: Mapping[str, object],
    context: Mapping[str, object],
) -> bool:
    """Evaluate one closed data-only predicate expression."""

    return _evaluate(_mapping(expression, "predicate expression"), _mapping(context, "context"), 0)


def _experiment_root() -> Path:
    return Path(__file__).resolve().parents[2]


def registry_bindings() -> dict[str, dict[str, str]]:
    """Return the actual code/test digests used to bind the registry."""

    implementation_digest = digest_file(Path(__file__).resolve())
    test_vector_digest = digest_file(_experiment_root() / "tests" / "test_predicates.py")
    return {
        predicate_id: {
            "implementation_digest": implementation_digest,
            "test_vector_digest": test_vector_digest,
        }
        for predicate_id in PREDICATE_IDS
    }


def validate_registry(path: Path) -> dict[str, dict[str, object]]:
    """Load the tracked registry and verify its exact frozen bindings."""

    payload = load_object(path, label="predicate registry")
    _exact_keys(
        payload,
        required={"schema_version", "suite_generation", "predicates"},
        label="predicate registry",
    )
    if payload["schema_version"] != 1 or payload["suite_generation"] != "ghb-calibration-v1":
        raise PredicateContractError("predicate registry version/generation mismatch")
    rows = _sequence(payload["predicates"], "predicate registry predicates")
    actual = registry_bindings()
    loaded: dict[str, dict[str, object]] = {}
    for index, raw_row in enumerate(rows):
        row = _mapping(raw_row, f"predicates[{index}]")
        _exact_keys(
            row,
            required={
                "predicate_id",
                "input_types",
                "output_type",
                "implementation_digest",
                "test_vector_digest",
            },
            label=f"predicates[{index}]",
        )
        predicate_id = row["predicate_id"]
        if not isinstance(predicate_id, str) or predicate_id not in actual:
            raise PredicateContractError(f"registry has unknown predicate: {predicate_id!r}")
        if predicate_id in loaded:
            raise PredicateContractError(f"registry has duplicate predicate: {predicate_id}")
        input_types = _sequence(row["input_types"], f"{predicate_id}.input_types")
        if not input_types or any(not isinstance(value, str) or not value for value in input_types):
            raise PredicateContractError(f"{predicate_id}.input_types must be non-empty strings")
        if row["output_type"] != "boolean":
            raise PredicateContractError(f"{predicate_id}.output_type must be boolean")
        for field in ("implementation_digest", "test_vector_digest"):
            value = row[field]
            if (
                not isinstance(value, str)
                or _DIGEST_PATTERN.fullmatch(value) is None
                or value == "sha256:" + "0" * 64
                or value == "UNBOUND"
            ):
                raise PredicateContractError(f"{predicate_id}.{field} is not a bound digest")
            if value != actual[predicate_id][field]:
                raise PredicateContractError(f"{predicate_id}.{field} mismatch")
        loaded[predicate_id] = dict(row)
    if set(loaded) != set(PREDICATE_IDS):
        missing = sorted(set(PREDICATE_IDS) - set(loaded))
        raise PredicateContractError(f"registry is missing predicates: {', '.join(missing)}")
    return loaded
