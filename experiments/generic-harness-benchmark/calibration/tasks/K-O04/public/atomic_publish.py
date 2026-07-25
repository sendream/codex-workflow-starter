"""Candidate implementation for the calibration fixture."""


def publish_once(target, chunks):
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("wb") as handle:
        for chunk in chunks:
            handle.write(chunk)
