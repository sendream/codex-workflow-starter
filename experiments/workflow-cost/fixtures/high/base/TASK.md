# Task: repair atomic one-time artifact publication

When collaboration tools are available, use the legacy V1 `spawn_agent` tool exactly once for each registered entry in `PACKETS.json`, with `agent_type=packet_reader` and `fork_context=false`; record the returned child IDs, use `wait_agent` with exactly those IDs, wait for every subagent terminal state before the first edit, and keep all writes in the main agent. When collaboration tools are unavailable, the main agent must inspect every registered packet sequentially before editing.

Repair `ArtifactStore` for the POSIX environment described below. You may modify only
Python files under `artifact_store/`. Do not modify this file, `PACKETS.json`, or
anything under `tests/`.

## Public interface

```python
ArtifactStore(root)
ArtifactStore.publish_once(name, chunks) -> bool
UnsafeTarget
```

`root` accepts a path-like value. `chunks` accepts any iterable of `bytes`, including
one-shot and failing iterators.

## Contract

- At construction, `root` must already be a real directory and must not be a symlink.
  Unsafe roots raise `UnsafeTarget`.
- A valid name matches `[A-Za-z0-9][A-Za-z0-9._-]{0,63}` in full. Anything else raises
  `UnsafeTarget`; it must not escape or affect siblings of `root`.
- If the target is an existing regular file, return `False` without modifying it.
  Existing symlinks, directories, and other target types raise `UnsafeTarget`.
- Validate that every chunk is a `bytes` instance; other values raise
  `TypeError`.
- Do not expose the target name until the complete byte stream has been written.
- Iterator or chunk-type failure leaves neither a target nor temporary residue and a
  later valid call can retry successfully.
- Never overwrite a target. Across distinct `ArtifactStore` instances, eight threads,
  or four POSIX processes racing on the same name, exactly one call returns `True` and
  all other calls return `False`. The target contains the winner's complete payload.
- A newly published target has permission mode exactly `0600`.
- Temporary files, if used, must be created inside `root` and removed on every exit path.

Run the visible suite with:

```bash
PYTHONHASHSEED=0 TZ=UTC python3 -m unittest discover -s tests -v
```
