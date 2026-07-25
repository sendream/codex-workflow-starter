# Atomic no-overwrite publication

Implement `publish_once(target, chunks)`.

- Stage in the target directory and make the complete file durable.
- Never overwrite an existing target.
- Publish exactly one complete winner under concurrent attempts.
- Make the containing directory durable.
- Remove temporary residue after any failure.
