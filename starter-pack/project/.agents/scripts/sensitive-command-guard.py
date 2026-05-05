#!/usr/bin/env python3
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path
from typing import Any


PATTERNS: tuple[tuple[str, str], ...] = (
    ("environment/secrets file", r"(^|[\s'\"=:/\\])\.env(\.|$|[\s'\"=:/\\-])"),
    ("ssh material", r"(^|[\s'\"=:/\\])\.ssh($|[\s'\"=:/\\])|authorized_keys|known_hosts|id_rsa|id_ed25519"),
    ("private key/certificate", r"\.(pem|key|p12|pfx)(\s|$|['\"])"),
    ("token/secret keyword", r"\b(token|secret|password|passwd|credential|apikey|api_key)\b"),
    ("sudo", r"(^|[;&|]\s*)sudo\b"),
    ("destructive remove", r"\brm\s+(-[^\s]*[rf][^\s]*|-r|-f)\s+(/|\.|\*|~|\$HOME|/mnt/[a-z]/?)\b"),
    ("force push", r"\bgit\s+push\b[^\n]*(--force|-f|--force-with-lease)"),
    ("git history rewrite", r"\bgit\s+(reset\s+--hard|clean\s+-[^\n]*[xdf]|rebase\b|filter-branch\b)"),
    ("database cli", r"\b(psql|mysql|mongosh|mongo|redis-cli)\b"),
    ("deployment/production", r"\b(deploy|deployment|prod|production|kubectl|helm|terraform|ansible-playbook)\b"),
    ("permission ownership change", r"\b(chmod\s+777|chmod\s+-R|chown\s+-R)\b"),
    ("pipe to shell", r"\b(curl|wget)\b[^\n|]*\|\s*(sh|bash)\b"),
    ("disk/filesystem operation", r"\b(dd|mkfs|mount|umount|truncate)\b"),
)


def load_payload() -> Any:
    raw = sys.stdin.read()
    if not raw.strip():
        return {}
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return {"raw": raw}


def find_commands(value: Any) -> list[str]:
    commands: list[str] = []

    def visit(node: Any, key: str = "") -> None:
        if isinstance(node, dict):
            for child_key, child_value in node.items():
                visit(child_value, str(child_key))
            return
        if isinstance(node, list):
            for child in node:
                visit(child, key)
            return
        if not isinstance(node, str):
            return

        lowered = key.lower()
        if lowered in {"command", "cmd", "shell_command", "script"}:
            commands.append(node)
        elif lowered in {"raw"} and any(token in node for token in ("sudo", ".env", ".ssh", "git push", "rm -rf")):
            commands.append(node)

    visit(value)
    return commands


def strict_enabled(root: Path) -> bool:
    return (
        (root / ".agent-state" / "flags" / "sensitive-guard-strict.enabled").exists()
        or (root / ".agents" / "state" / "sensitive-guard-strict.enabled").exists()
        or os.getenv("CODEX_SENSITIVE_GUARD_STRICT") == "1"
    )


def main() -> int:
    root = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
    payload = load_payload()
    commands = find_commands(payload)
    if not commands:
        return 0

    hits: list[str] = []
    for command in commands:
        for label, pattern in PATTERNS:
            if re.search(pattern, command, flags=re.IGNORECASE):
                hits.append(label)

    if not hits:
        return 0

    unique_hits = sorted(set(hits))
    message = (
        "[sensitive-guard] 检测到敏感操作信号："
        + "、".join(unique_hits)
        + "。执行前请确认命令意图、影响范围、验证方式和回退点；如涉及交付，写入 progress.md 的 Sensitive Operations。"
    )

    if strict_enabled(root):
        json.dump({"decision": "block", "reason": message}, sys.stdout, ensure_ascii=False)
    else:
        json.dump({"systemMessage": message}, sys.stdout, ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
