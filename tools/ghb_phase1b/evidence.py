"""Small canonical evidence writer for Stage D fake/live ledgers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import IO, Mapping


def append_record(stream: IO[str], record: Mapping[str, object]) -> None:
    stream.write(json.dumps(dict(record), sort_keys=True, separators=(",", ":")) + "\n")
    stream.flush()


def write_report(path: Path, report: Mapping[str, object]) -> None:
    if path.exists():
        raise FileExistsError(path)
    path.write_text(
        json.dumps(dict(report), sort_keys=True, separators=(",", ":")) + "\n",
        encoding="utf-8",
    )


__all__ = ["append_record", "write_report"]

