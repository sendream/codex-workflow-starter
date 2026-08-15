def delete_record(records: dict[str, dict], record_id: str) -> None:
    """Observed legacy behavior only; no durable deletion contract exists."""

    records.pop(record_id, None)
