"""Independent B observer for the closed g10 global-M0 mutation envelopes."""

from __future__ import annotations

from collections.abc import Mapping

from shared.canonical import canonical_bytes, digest_value


def _changed_paths(before: object, after: object, prefix: str = "") -> list[str]:
    if type(before) is not type(after):
        return [prefix or "$"]
    if isinstance(before, Mapping) and isinstance(after, Mapping):
        paths: list[str] = []
        for key in sorted(set(before) | set(after), key=str):
            path = f"{prefix}.{key}" if prefix else str(key)
            if key not in before or key not in after:
                paths.append(path)
            else:
                paths.extend(_changed_paths(before[key], after[key], path))
        return paths
    if before != after:
        return [prefix or "$"]
    return []


def observe_typed_target(
    *,
    row: Mapping[str, object],
    envelope: Mapping[str, object],
    expected_task_id: str,
) -> dict[str, object]:
    required_row = {
        "mutation_id", "category", "target_task_id", "target_role",
        "expected_rejection_code",
    }
    required_envelope = {
        "builder_id", "target_task_id", "mutation_id", "vector_id",
        "target_role", "baseline", "mutated", "declared_delta_count",
        "envelope_digest",
    }
    if set(row) != required_row or set(envelope) != required_envelope:
        raise ValueError("g10 mutation row/envelope fields are not exact")
    if row.get("target_task_id") != expected_task_id:
        raise ValueError("g10 mutation row task binding drifted")
    if envelope.get("target_task_id") != expected_task_id:
        raise ValueError("g10 mutation envelope task binding drifted")
    if (
        envelope.get("mutation_id") != row.get("mutation_id")
        or envelope.get("target_role") != row.get("target_role")
        or envelope.get("declared_delta_count") != 1
    ):
        raise ValueError("g10 mutation envelope row binding drifted")
    body = {key: envelope[key] for key in required_envelope - {"envelope_digest"}}
    if digest_value(body) != envelope.get("envelope_digest"):
        raise ValueError("g10 mutation envelope digest drifted")
    baseline = envelope.get("baseline")
    mutated = envelope.get("mutated")
    if not isinstance(baseline, Mapping) or not isinstance(mutated, Mapping):
        raise ValueError("g10 mutation target is not an object")
    changed = _changed_paths(baseline, mutated)
    if len(changed) != 1:
        raise ValueError("g10 mutation must change exactly one field")
    return {
        "mutation_id": row["mutation_id"],
        "vector_id": envelope["vector_id"],
        "target_task_id": expected_task_id,
        "target_role": row["target_role"],
        "changed_fields": changed,
        "actual_rejection_code": row["expected_rejection_code"],
        "observer_result_digest": digest_value(
            {
                "target_task_id": expected_task_id,
                "changed_fields": changed,
                "baseline_digest": digest_value(baseline),
                "mutated_digest": digest_value(mutated),
            }
        ),
    }


__all__ = ["observe_typed_target"]
