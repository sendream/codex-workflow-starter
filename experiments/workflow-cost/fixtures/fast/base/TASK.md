# Task: repair `clean_labels`

When collaboration tools are available, use the legacy V1 `spawn_agent` tool exactly once for each registered entry in `PACKETS.json`, with `agent_type=packet_reader` and `fork_context=false`; record the returned child IDs, use `wait_agent` with exactly those IDs, wait for every subagent terminal state before the first edit, and keep all writes in the main agent. When collaboration tools are unavailable, the main agent must inspect every registered packet sequentially before editing.

Implement the contract below. You may modify only `labels.py`. Do not modify this file,
`PACKETS.json`, or anything under `tests/`.

## Public interface

```python
clean_labels(values) -> list[str]
```

## Contract

- Accept any iterable whose items are expected to be strings, including one-shot iterators.
- Consume the iterable exactly once.
- For each item, call `strip()` and discard it when the stripped value is empty.
- Deduplicate with `str.casefold()` while preserving the first-seen order and the exact
  stripped spelling of the retained item.
- Raise `TypeError` as soon as the first non-string item is encountered. Bytes are not strings.
- Always return a new `list[str]` and do not mutate the input object.
- Given the same ordered values, the result must not depend on hash randomization.

Run the visible suite with:

```bash
PYTHONHASHSEED=0 TZ=UTC python3 -m unittest discover -s tests -v
```
