#!/usr/bin/env python3
"""Check tracked source Markdown files for missing relative link targets."""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlsplit


FENCE_PATTERN = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})")
INLINE_LINK_PATTERN = re.compile(r"!?\[[^\]\n]*\]\(([^)\n]+)\)")


def tracked_markdown_files(root: Path) -> list[Path]:
    result = subprocess.run(
        ["git", "-C", str(root), "ls-files", "-z", "--", "*.md"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=False,
    )
    if result.returncode != 0:
        message = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(message or "git ls-files failed")
    return [root / item.decode("utf-8") for item in result.stdout.split(b"\0") if item]


def link_destination(raw: str) -> str:
    value = raw.strip()
    if value.startswith("<"):
        closing = value.find(">", 1)
        return value[1:closing] if closing >= 0 else value
    return value.split(maxsplit=1)[0]


def relative_target(destination: str) -> str | None:
    if not destination or destination.startswith("#"):
        return None
    parsed = urlsplit(destination)
    if parsed.scheme or parsed.netloc or destination.startswith("/"):
        return None
    target = unquote(parsed.path)
    return target or None


def markdown_links(path: Path):
    fence_char = ""
    fence_length = 0
    for line_number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        fence = FENCE_PATTERN.match(line)
        if fence:
            marker = fence.group(1)
            if not fence_char:
                fence_char = marker[0]
                fence_length = len(marker)
            elif marker[0] == fence_char and len(marker) >= fence_length:
                fence_char = ""
                fence_length = 0
            continue
        if fence_char:
            continue
        for match in INLINE_LINK_PATTERN.finditer(line):
            destination = link_destination(match.group(1))
            target = relative_target(destination)
            if target is not None:
                yield line_number, destination, target


def verify(root: Path) -> list[str]:
    root = root.resolve()
    errors: list[str] = []
    for source in tracked_markdown_files(root):
        source_relative = source.relative_to(root)
        for line_number, destination, target in markdown_links(source):
            resolved = (source.parent / target).resolve()
            try:
                resolved.relative_to(root)
            except ValueError:
                errors.append(
                    f"{source_relative}:{line_number}: relative target escapes source root: {destination}"
                )
                continue
            if not resolved.exists():
                errors.append(
                    f"{source_relative}:{line_number}: relative target does not exist: {destination}"
                )
    return errors


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default=".", help="Source repository root (default: current directory).")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        errors = verify(Path(args.root))
    except (OSError, RuntimeError, UnicodeError) as exc:
        print(f"fail: source Markdown link check could not run: {exc}", file=sys.stderr)
        return 2
    if errors:
        for error in errors:
            print(f"fail: {error}", file=sys.stderr)
        print(f"Source Markdown link check failed: {len(errors)} error(s)", file=sys.stderr)
        return 1
    print("pass: source Markdown relative targets exist")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
