"""Dormant arm-specific decision contracts for the e4 Screen candidate.

The records in this module preregister evaluator/oracle inputs, exclusions,
decision rules, thresholds, and typed failures.  They are pure local data: no
record authorizes execution and no callback can supply post-treatment data.
"""

from __future__ import annotations

import hashlib
import json
import math
import re


SCREEN_DECISION_CONTRACT_RECORD_TYPE = "stage_d_screen_decision_contract_v1"
E4_EXPERIMENT_GENERATION = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"
EXCLUDED_INPUT_CLASSES = (
    "hidden-answers",
    "candidate-output",
    "post-treatment-facts",
)

_ERROR_MESSAGE = "Stage D Screen decision contract is invalid"
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_TASKS = (
    "K-O01",
    "K-O02",
    "K-O03",
    "K-O04",
    "K-C01",
    "K-C02",
    "K-C03",
    "K-C04",
)
_ARMS = (
    "incumbent",
    "known_good",
    "known_bad",
    "no_op",
    "placebo",
)
_DECISION_RULES = {
    "incumbent": "compare-incumbent-to-preregistered-task-threshold-v1",
    "known_good": "require-known-good-at-or-above-preregistered-threshold-v1",
    "known_bad": "require-known-bad-below-preregistered-threshold-v1",
    "no_op": "require-no-op-equivalence-with-preregistered-baseline-v1",
    "placebo": "require-placebo-equivalence-with-preregistered-baseline-v1",
}
_FAILURE_CLASSIFICATIONS = {
    "incumbent": "screen-incumbent-decision-failure",
    "known_good": "screen-known-good-control-failure",
    "known_bad": "screen-known-bad-control-failure",
    "no_op": "screen-no-op-control-failure",
    "placebo": "screen-placebo-control-failure",
}
_THRESHOLD_EXPECTED_VERDICTS = {
    "incumbent": "incumbent-acceptable",
    "known_good": "known-good-accepted",
    "known_bad": "known-bad-rejected",
    "no_op": "no-op-equivalent",
    "placebo": "placebo-equivalent",
}
_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "task_id",
        "arm",
        "input_schema_digest",
        "approved_evaluator_inputs",
        "approved_oracle_inputs",
        "excluded_input_classes",
        "exclusion_digest",
        "decision_rule",
        "threshold_digest",
        "failure_classification",
        "preregistration_digest",
        "schedule_digest",
        "self_digest",
    }
)
_INPUT_FIELDS = frozenset({"input_class", "digest"})
_PREREGISTRATION_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "task_id",
        "arm",
        "input_schema",
        "approved_evaluator_inputs",
        "approved_oracle_inputs",
        "excluded_input_classes",
        "decision_rule",
        "threshold",
        "failure_classification",
    }
)
_INPUT_SCHEMA_FIELDS = frozenset(
    {
        "record_type",
        "schema_version",
        "task_id",
        "required_input_classes",
        "forbidden_input_classes",
        "additional_input_classes_allowed",
    }
)


class ScreenDecisionContractError(ValueError):
    """A dormant Screen decision contract is malformed or has drifted."""


class _InvalidScreenDecisionContract(Exception):
    """Internal fixed-message validation sentinel."""


class _DuplicateKey(Exception):
    """Internal duplicate JSON key sentinel."""


def _snapshot_exact_json_tree(value: object) -> object:
    """Copy exact built-in JSON without invoking caller-defined callbacks."""

    if type(value) is dict:
        snapshot: dict[str, object] = {}
        for key, child in dict.items(value):
            if type(key) is not str:
                raise _InvalidScreenDecisionContract
            snapshot[key] = _snapshot_exact_json_tree(child)
        return snapshot
    if type(value) is list:
        return [
            _snapshot_exact_json_tree(child) for child in list.__iter__(value)
        ]
    if value is None or type(value) in {str, int, bool}:
        return value
    if type(value) is float and math.isfinite(value):
        return value
    raise _InvalidScreenDecisionContract


def _canonical(value: object) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (RecursionError, TypeError, UnicodeError, ValueError):
        raise ScreenDecisionContractError(_ERROR_MESSAGE) from None


def _exact_json_equal(left: object, right: object) -> bool:
    """Compare sanitized JSON recursively without Python numeric coercion."""

    if type(left) is not type(right):
        return False
    if type(left) is dict:
        if set(left) != set(right):
            return False
        return all(_exact_json_equal(left[key], right[key]) for key in left)
    if type(left) is list:
        if len(left) != len(right):
            return False
        return all(
            _exact_json_equal(left_item, right_item)
            for left_item, right_item in zip(left, right, strict=True)
        )
    return left == right


def _digest(value: object) -> str:
    return "sha256:" + hashlib.sha256(_canonical(value)).hexdigest()


def _is_digest(value: object) -> bool:
    return type(value) is str and _DIGEST.fullmatch(value) is not None


def _preregistration_content(task_id: str, arm: str) -> dict[str, object]:
    """Return the actual closed pre-run data whose bytes are preregistered."""

    excluded = list(EXCLUDED_INPUT_CLASSES)
    threshold = {
        "record_type": "stage_d_screen_arm_threshold_v1",
        "schema_version": 1,
        "task_id": task_id,
        "arm": arm,
        "metric": "preregistered-arm-contract-verdict",
        "comparison": "equals",
        "expected_verdict": _THRESHOLD_EXPECTED_VERDICTS[arm],
    }
    public_content = {
        "visibility": "public",
        "availability": "before-screen-run",
        "task_contract_id": f"stage-d-screen-public-task/{task_id}",
    }
    evaluator_policy = {
        "decision_rule": _DECISION_RULES[arm],
        "threshold": threshold,
    }
    oracle_policy = {
        "decision_rule": _DECISION_RULES[arm],
        "threshold": threshold,
        "label_source": "preregistered-public-policy",
    }

    def approved_input(
        *, record_type: str, input_class: str, content: dict[str, object]
    ) -> dict[str, object]:
        return {
            "record_type": record_type,
            "schema_version": 1,
            "task_id": task_id,
            "arm": arm,
            "input_class": input_class,
            "source_phase": "preregistered-pre-run",
            "content": content,
        }

    return {
        "record_type": "stage_d_screen_decision_preregistration_v1",
        "schema_version": 1,
        "task_id": task_id,
        "arm": arm,
        "input_schema": {
            "record_type": "stage_d_screen_input_schema_v1",
            "schema_version": 1,
            "task_id": task_id,
            "required_input_classes": {
                "evaluator": [
                    "frozen-task-public-input",
                    "preregistered-arm-evaluator-input",
                ],
                "oracle": [
                    "frozen-task-public-input",
                    "preregistered-arm-oracle-input",
                ],
            },
            "forbidden_input_classes": excluded,
            "additional_input_classes_allowed": False,
        },
        "approved_evaluator_inputs": [
            approved_input(
                record_type="stage_d_screen_evaluator_input_v1",
                input_class="frozen-task-public-input",
                content=public_content,
            ),
            approved_input(
                record_type="stage_d_screen_evaluator_input_v1",
                input_class="preregistered-arm-evaluator-input",
                content=evaluator_policy,
            ),
        ],
        "approved_oracle_inputs": [
            approved_input(
                record_type="stage_d_screen_oracle_input_v1",
                input_class="frozen-task-public-input",
                content=public_content,
            ),
            approved_input(
                record_type="stage_d_screen_oracle_input_v1",
                input_class="preregistered-arm-oracle-input",
                content=oracle_policy,
            ),
        ],
        "excluded_input_classes": excluded,
        "decision_rule": _DECISION_RULES[arm],
        "threshold": threshold,
        "failure_classification": _FAILURE_CLASSIFICATIONS[arm],
    }


def validate_screen_decision_preregistration(value: object) -> dict[str, object]:
    """Validate the closed registry and prove both input schemas satisfiable."""

    try:
        snapshot = _snapshot_exact_json_tree(value)
        if type(snapshot) is not dict or set(snapshot) != _PREREGISTRATION_FIELDS:
            raise _InvalidScreenDecisionContract
        record = snapshot
        if (
            type(record["task_id"]) is not str
            or record["task_id"] not in _TASKS
            or type(record["arm"]) is not str
            or record["arm"] not in _ARMS
        ):
            raise _InvalidScreenDecisionContract
        expected = _preregistration_content(record["task_id"], record["arm"])
        if not _exact_json_equal(record, expected):
            raise _InvalidScreenDecisionContract
        schema = record["input_schema"]
        if type(schema) is not dict or set(schema) != _INPUT_SCHEMA_FIELDS:
            raise _InvalidScreenDecisionContract
        required = schema["required_input_classes"]
        if type(required) is not dict or set(required) != {"evaluator", "oracle"}:
            raise _InvalidScreenDecisionContract
        excluded = record["excluded_input_classes"]
        if (
            type(excluded) is not list
            or excluded != list(EXCLUDED_INPUT_CLASSES)
            or schema["forbidden_input_classes"] != excluded
            or schema["additional_input_classes_allowed"] is not False
        ):
            raise _InvalidScreenDecisionContract
        for channel, field in (
            ("evaluator", "approved_evaluator_inputs"),
            ("oracle", "approved_oracle_inputs"),
        ):
            approved = record[field]
            if type(approved) is not list or type(required[channel]) is not list:
                raise _InvalidScreenDecisionContract
            actual_classes = [item["input_class"] for item in approved]
            if actual_classes != required[channel] or set(actual_classes) & set(excluded):
                raise _InvalidScreenDecisionContract
        return record
    except ScreenDecisionContractError:
        raise
    except Exception:
        raise ScreenDecisionContractError(_ERROR_MESSAGE) from None


def screen_decision_preregistration(
    *, task_id: str, arm: str
) -> dict[str, object]:
    """Return one reconstructable exact-built-in pre-run registry record."""

    try:
        if (
            type(task_id) is not str
            or task_id not in _TASKS
            or type(arm) is not str
            or arm not in _ARMS
        ):
            raise _InvalidScreenDecisionContract
        return validate_screen_decision_preregistration(
            _preregistration_content(task_id, arm)
        )
    except ScreenDecisionContractError:
        raise
    except Exception:
        raise ScreenDecisionContractError(_ERROR_MESSAGE) from None


def screen_decision_preregistration_canonical_bytes(
    *, task_id: str, arm: str
) -> bytes:
    """Return the exact reviewable bytes from which contract digests derive."""

    return _canonical(screen_decision_preregistration(task_id=task_id, arm=arm))


def _preregistered_fields(task_id: str, arm: str) -> dict[str, object]:
    preregistration = screen_decision_preregistration(task_id=task_id, arm=arm)
    evaluator_inputs = [
        {"input_class": item["input_class"], "digest": _digest(item)}
        for item in preregistration["approved_evaluator_inputs"]
    ]
    oracle_inputs = [
        {"input_class": item["input_class"], "digest": _digest(item)}
        for item in preregistration["approved_oracle_inputs"]
    ]
    excluded = preregistration["excluded_input_classes"]
    return {
        "input_schema_digest": _digest(preregistration["input_schema"]),
        "approved_evaluator_inputs": evaluator_inputs,
        "approved_oracle_inputs": oracle_inputs,
        "excluded_input_classes": excluded,
        "exclusion_digest": _digest(excluded),
        "decision_rule": preregistration["decision_rule"],
        "threshold_digest": _digest(preregistration["threshold"]),
        "failure_classification": preregistration["failure_classification"],
        "preregistration_digest": _digest(preregistration),
    }


def decision_contract_self_digest(value: object) -> str:
    """Digest exact canonical fields, excluding producer-supplied self_digest."""

    try:
        snapshot = _snapshot_exact_json_tree(value)
        if type(snapshot) is not dict:
            raise _InvalidScreenDecisionContract
        body = snapshot.copy()
        body.pop("self_digest", None)
        return _digest(body)
    except ScreenDecisionContractError:
        raise
    except Exception:
        raise ScreenDecisionContractError(_ERROR_MESSAGE) from None


def validate_screen_decision_contract(value: object) -> dict[str, object]:
    """Validate one closed preregistered contract without external effects."""

    try:
        snapshot = _snapshot_exact_json_tree(value)
        if type(snapshot) is not dict or set(snapshot) != _FIELDS:
            raise _InvalidScreenDecisionContract
        record = snapshot
        if (
            type(record["record_type"]) is not str
            or record["record_type"] != SCREEN_DECISION_CONTRACT_RECORD_TYPE
            or type(record["schema_version"]) is not int
            or record["schema_version"] != 1
            or type(record["task_id"]) is not str
            or record["task_id"] not in _TASKS
            or type(record["arm"]) is not str
            or record["arm"] not in _ARMS
            or not _is_digest(record["schedule_digest"])
            or not _is_digest(record["self_digest"])
        ):
            raise _InvalidScreenDecisionContract
        expected = _preregistered_fields(record["task_id"], record["arm"])
        for field, expected_value in expected.items():
            if type(record[field]) is not type(expected_value) or record[field] != expected_value:
                raise _InvalidScreenDecisionContract
        for group_name in ("approved_evaluator_inputs", "approved_oracle_inputs"):
            group = record[group_name]
            if type(group) is not list or len(group) != 2:
                raise _InvalidScreenDecisionContract
            for item in group:
                if (
                    type(item) is not dict
                    or set(item) != _INPUT_FIELDS
                    or type(item["input_class"]) is not str
                    or not _is_digest(item["digest"])
                ):
                    raise _InvalidScreenDecisionContract
        if record["self_digest"] != decision_contract_self_digest(record):
            raise _InvalidScreenDecisionContract
        return record
    except ScreenDecisionContractError:
        raise
    except Exception:
        raise ScreenDecisionContractError(_ERROR_MESSAGE) from None


def decision_contract_canonical_bytes(value: object) -> bytes:
    """Return canonical JSON only after the closed contract validates."""

    return _canonical(validate_screen_decision_contract(value))


def _closed_json_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if type(key) is not str or key in result:
            raise _DuplicateKey
        result[key] = value
    return result


def parse_screen_decision_contract(payload: bytes) -> dict[str, object]:
    """Parse one exact canonical record; execution remains unavailable."""

    try:
        if type(payload) is not bytes or not payload or len(payload) > 16384:
            raise _InvalidScreenDecisionContract
        decoded = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_closed_json_object,
            parse_constant=lambda _value: (_ for _ in ()).throw(
                _InvalidScreenDecisionContract()
            ),
        )
        snapshot = _snapshot_exact_json_tree(decoded)
        if type(snapshot) is not dict or _canonical(snapshot) != payload:
            raise _InvalidScreenDecisionContract
        return validate_screen_decision_contract(snapshot)
    except ScreenDecisionContractError:
        raise
    except Exception:
        raise ScreenDecisionContractError(_ERROR_MESSAGE) from None


def build_screen_decision_contract(
    *, task_id: str, arm: str, schedule_digest: str
) -> dict[str, object]:
    """Build a deterministic candidate contract from pre-run static inputs."""

    try:
        if (
            type(task_id) is not str
            or task_id not in _TASKS
            or type(arm) is not str
            or arm not in _ARMS
            or not _is_digest(schedule_digest)
        ):
            raise _InvalidScreenDecisionContract
        record: dict[str, object] = {
            "record_type": SCREEN_DECISION_CONTRACT_RECORD_TYPE,
            "schema_version": 1,
            "task_id": task_id,
            "arm": arm,
            **_preregistered_fields(task_id, arm),
            "schedule_digest": schedule_digest,
            "self_digest": "",
        }
        record["self_digest"] = decision_contract_self_digest(record)
        return validate_screen_decision_contract(record)
    except ScreenDecisionContractError:
        raise
    except Exception:
        raise ScreenDecisionContractError(_ERROR_MESSAGE) from None


__all__ = [
    "E4_EXPERIMENT_GENERATION",
    "EXCLUDED_INPUT_CLASSES",
    "SCREEN_DECISION_CONTRACT_RECORD_TYPE",
    "ScreenDecisionContractError",
    "build_screen_decision_contract",
    "decision_contract_canonical_bytes",
    "decision_contract_self_digest",
    "parse_screen_decision_contract",
    "screen_decision_preregistration",
    "screen_decision_preregistration_canonical_bytes",
    "validate_screen_decision_preregistration",
    "validate_screen_decision_contract",
]
