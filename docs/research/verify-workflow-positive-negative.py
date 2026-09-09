#!/usr/bin/env python3
"""Compare real installed-workflow positive/negative cases at two Git revisions."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time

REQUIRED = ".agents/scripts/context-select.py"
NORMAL_GATES = {"G00_REVIEW_AUTH", "G19_CODE_REVIEW"}
ROLE_GATE = "G16_ROLE_REVIEWER"
PROMPTS = {
    "ordinary": "审查一下这个 README，只输出问题，不修改文件。",
    "explicit": "请安排 role reviewer 对这份 README 做只读挑战，输出风险，不修改文件。",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def files(root: Path) -> dict[str, str]:
    return {p.relative_to(root).as_posix(): sha(p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file()}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, required=True)
    parser.add_argument("--before", default="070c71b98c01912b5dbfbf03d7f020ec1b010a06")
    parser.add_argument("--after", default="3d2b79dad53c41e5df7ae01c01ff93d5045e3f2c")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--logs", type=Path, required=True)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()
    if args.repeats < 1:
        parser.error("--repeats must be positive")
    repo = args.repo.resolve(strict=True)
    for directory in (args.out.parent, args.logs, args.scratch):
        directory.mkdir(parents=True, exist_ok=True)
    scratch = args.scratch.resolve(strict=True)
    git_path = shutil.which("git")
    if not git_path:
        parser.error("Git is required")
    bash = shutil.which("bash")
    if os.name == "nt":
        candidate = Path(git_path).parent.parent / "bin/bash.exe"
        if candidate.is_file():
            bash = str(candidate)
    if not bash:
        parser.error("Bash or Git Bash is required")
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1"}
    runs: dict[str, dict] = {}

    def command(name: str, argv: list[str]) -> tuple[int, str, float]:
        started = time.perf_counter()
        result = subprocess.run(argv, capture_output=True, env=env, timeout=300)
        elapsed = round((time.perf_counter() - started) * 1000, 3)
        record = {"argv": argv, "returncode": result.returncode, "elapsed_ms": elapsed,
                  "stdout": result.stdout.decode("utf-8", "replace"),
                  "stderr": result.stderr.decode("utf-8", "replace")}
        (args.logs / (name + ".json")).write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return result.returncode, record["stdout"], elapsed

    with tempfile.TemporaryDirectory(prefix="positive-negative-", dir=scratch) as temporary:
        temp = Path(temporary).resolve(strict=True)
        if temp.parent != scratch or temp.is_symlink():
            raise RuntimeError("Unexpected temporary workspace boundary")
        runtime = temp / "runtime-bin"
        runtime.mkdir()
        interpreter = Path(sys.executable).as_posix()
        if os.name == "nt":
            interpreter = "/" + interpreter[0].lower() + interpreter[2:]
        for name in ("python", "python3"):
            shim = runtime / name
            shim.write_text("#!/usr/bin/env bash\nexec '" + interpreter.replace("'", "'\"'\"'")
                            + "' \"$@\"\n", encoding="utf-8")
            shim.chmod(0o755)
        env["PATH"] = str(runtime) + os.pathsep + str(Path(bash).parent) + os.pathsep + env["PATH"]
        sources, targets = {}, {}
        for label, revision in (("before", args.before), ("after", args.after)):
            commit = subprocess.check_output(
                [git_path, "-C", str(repo), "rev-parse", "--verify", revision + "^{commit}"]).decode().strip()
            archive = subprocess.check_output([git_path, "-C", str(repo), "archive", commit, "starter-pack"])
            source = temp / (label + "-source")
            source.mkdir()
            with tarfile.open(fileobj=io.BytesIO(archive)) as bundle:
                bundle.extractall(source, filter="data")
            target = temp / (label + "-project")
            sources[label], targets[label] = source, target
            print(f"Installing {label} {commit[:8]} into a fresh fixture...", flush=True)
            rc, output, elapsed = command(label + "-install", [bash,
                str(source / "starter-pack/scripts/apply-starter-pack.sh"), "--project-dir", str(target)])
            if rc:
                raise RuntimeError(f"{label} install failed; see retained logs")
            (target / "README.md").write_text("# 日常工作流校验示例\n\n只用于临时 CLI 校验。\n", encoding="utf-8")
            runs[label] = {"commit": commit, "source_archive_sha256": sha(archive),
                           "install_returncode": rc, "install_single_ms": elapsed,
                           "healthy": [], "missing_required": [], "routing": {key: [] for key in PROMPTS}}
            print(f"Installed {label}; starting the paired checks.", flush=True)

        def audit(label: str, state: str, sample: int) -> dict:
            target = targets[label]
            before = files(target)
            rc, output, elapsed = command(f"{label}-{state}-{sample}", [sys.executable,
                str(sources[label] / "starter-pack/scripts/workflow-sync-audit.py"),
                "--project-dir", str(target), "--strict", "--format", "json"])
            report = json.loads(output)
            return {"returncode": rc, "status": report["status"], "elapsed_ms": elapsed,
                    "missing_expected_files": report["sync_drift"]["missing_expected_files"],
                    "errors": report["errors"], "warnings": report["warnings"],
                    "files_unchanged": before == files(target), "stdout_sha256": sha(output.encode("utf-8"))}

        for sample in range(args.repeats):
            for label in (("before", "after") if sample % 2 == 0 else ("after", "before")):
                runs[label]["healthy"].append(audit(label, "healthy", sample))
                for name, prompt in PROMPTS.items():
                    target = targets[label]
                    snapshot = files(target)
                    rc, output, elapsed = command(f"{label}-routing-{name}-{sample}", [sys.executable,
                        str(target / REQUIRED), "--root", str(target), "--task-class", "review",
                        "--risk-tier", "low", "--impact-scope", "visible", "--prompt", prompt])
                    report = json.loads(output)
                    runs[label]["routing"][name].append({"returncode": rc, "elapsed_ms": elapsed,
                        "gates": [item["id"] for item in report["selected_gate_cards"]],
                        "needs_confirmation": report["needs_confirmation"],
                        "token_estimate": report["budget"]["forecast_total_estimate"],
                        "files_unchanged": snapshot == files(target),
                        "stdout_sha256": sha(output.encode("utf-8"))})

        originals = {}
        for label, target in targets.items():
            missing = target / REQUIRED
            if target.resolve() not in missing.resolve().parents or missing.is_symlink():
                raise RuntimeError("Unexpected mutation path")
            originals[label] = (missing.read_bytes(), missing.stat().st_mode)
            missing.unlink()
        for sample in range(args.repeats):
            for label in (("before", "after") if sample % 2 == 0 else ("after", "before")):
                runs[label]["missing_required"].append(audit(label, "missing-required", sample))
        for label, target in targets.items():
            content, mode = originals[label]
            (target / REQUIRED).write_bytes(content)
            (target / REQUIRED).chmod(mode)
            runs[label]["restored"] = audit(label, "restored", 0)
        if temp.parent != scratch or temp.is_symlink():
            raise RuntimeError("Refusing cleanup outside the task scratch directory")

    def passed_checks(run: dict) -> dict[str, bool]:
        normal, explicit = run["routing"]["ordinary"], run["routing"]["explicit"]
        observations = run["healthy"] + run["missing_required"] + [run["restored"]] + normal + explicit
        return {
            "healthy_install_accepted": all(r["returncode"] == 0 and not r["missing_expected_files"] for r in run["healthy"]),
            "missing_required_rejected": all(r["returncode"] != 0 and REQUIRED in r["missing_expected_files"] for r in run["missing_required"]),
            "restored_install_accepted": run["restored"]["returncode"] == 0,
            "ordinary_review_proportionate": all(r["returncode"] == 0 and set(r["gates"]) == NORMAL_GATES
                                                  and not r["needs_confirmation"] for r in normal),
            "explicit_reviewer_retained": all(r["returncode"] == 0 and NORMAL_GATES | {ROLE_GATE} <= set(r["gates"]) for r in explicit),
            "all_observations_read_only": all(r["files_unchanged"] for r in observations),
        }

    checks = {label: passed_checks(run) for label, run in runs.items()}
    verdict = "improved_for_these_cases" if all(checks["after"].values()) and not all(checks["before"].values()) else "improvement_not_established"
    result = {"schema_version": 1, "environment": {"os": platform.system(), "python": platform.python_version()},
              "method": {"repetitions_per_condition": args.repeats, "fresh_installs_per_revision": 1,
                         "order": "alternating revision order within each state",
                         "required_file_mutation": REQUIRED, "prompts": PROMPTS,
                         "extra_model_benchmark_calls": 0,
                         "timing_scope": "CLI subprocess only; not a performance benchmark or model task latency"},
              "runner_sha256": sha(Path(__file__).read_bytes()), "runs": runs, "checks": checks,
              "verdict": verdict}
    args.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"checks": checks, "verdict": verdict, "out": str(args.out)}, ensure_ascii=False, indent=2))
    return 0 if all(checks["after"].values()) else 1


if __name__ == "__main__":
    raise SystemExit(main())
