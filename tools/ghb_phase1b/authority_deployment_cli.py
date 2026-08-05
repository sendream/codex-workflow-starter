"""CLI for the non-authorizing external Completion Authority probe."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Mapping

from .authority_deployment import (
    AuthorityDeploymentContract,
    AuthorityDeploymentError,
    merge_operator_observation,
    run_authority_deployment_probe,
)


def _load(path: Path) -> Mapping[str, object]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise AuthorityDeploymentError("authority deployment JSON cannot be read") from error
    if not isinstance(value, Mapping):
        raise AuthorityDeploymentError("authority deployment JSON must be an object")
    return value


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--contract", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument(
        "--operator-observation",
        type=Path,
        help="non-secret restart/rejection observation collected outside this process",
    )
    parser.add_argument(
        "--raw-fact-root",
        type=Path,
        help="operator-owned directory for raw non-secret probe facts",
    )
    parser.add_argument("--provider", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.provider:
        parser.error("Provider execution is forbidden")
    try:
        contract = AuthorityDeploymentContract.from_mapping(_load(args.contract))
        result = run_authority_deployment_probe(contract, raw_fact_root=args.raw_fact_root)
        if args.operator_observation is not None:
            result = merge_operator_observation(
                result, _load(args.operator_observation), contract=contract
            )
        args.output.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(result, sort_keys=True, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
    except (AuthorityDeploymentError, OSError) as error:
        parser.error(str(error))
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
