from __future__ import annotations

import copy
import json
import hashlib
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b import frozen_inputs
from tools.ghb_phase1b.frozen_inputs import (
    FrozenInputError,
    FrozenInputs,
    assert_benchmark_tree_unchanged,
    load_frozen_inputs,
    stage_d_source_digest,
)


_PROTOCOL_OWNER_PATHS = (
    "tools/ghb_phase1b/external_execution_lock.py",
    "tools/ghb_phase1b/execution_ledger.py",
    "tools/ghb_phase1b/generation_termination.py",
    "tools/ghb_phase1b/completion_authority_service.py",
    "tools/ghb_phase1b/authority_deployment.py",
    "tools/ghb_phase1b/authority_deployment_cli.py",
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/live_boundary.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/adapter.py",
    "tools/ghb_phase1b/transport_canary.py",
)
_SELECTOR_PATHS = (
    "tools/ghb_phase1b/authorization.py",
    "tools/ghb_phase1b/coordinator.py",
    "tools/ghb_phase1b/live_boundary.py",
)


def _git(root: Path, *arguments: str, text: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(root), *arguments],
        check=True,
        capture_output=True,
        text=text,
    )


def _protocol_repository(
    root: Path,
    *,
    contents: dict[str, bytes] | None = None,
    missing: str | None = None,
    executable: str | None = None,
    symlink: str | None = None,
    tree: str | None = None,
) -> tuple[str, str]:
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    _git(root, "config", "user.name", "fixture")
    _git(root, "config", "user.email", "fixture@example.invalid")
    for index, relative in enumerate(_PROTOCOL_OWNER_PATHS):
        if relative == missing:
            continue
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        payload = (contents or {}).get(relative, f"owner-{index}\n".encode())
        if relative == symlink:
            path.symlink_to("missing-target")
        elif relative == tree:
            path.mkdir()
            path.joinpath("nested.py").write_bytes(payload)
        else:
            path.write_bytes(payload)
            if relative == executable:
                path.chmod(0o755)
    _git(root, "add", ".")
    _git(root, "commit", "-qm", "fixture")
    commit = _git(root, "rev-parse", "HEAD").stdout.strip()
    tree_oid = _git(root, "rev-parse", "HEAD^{tree}").stdout.strip()
    return commit, tree_oid


def _protocol_api(name: str):
    value = getattr(frozen_inputs, name, None)
    if value is None:
        raise AssertionError(f"missing commit-tree protocol API: {name}")
    return value


class FrozenInputsTests(unittest.TestCase):
    def _value(self) -> dict[str, object]:
        digest = "sha256:" + "a" * 64
        return {
            "generation": "ghb-calibration-v2-g10",
            "implementation_commit": "0" * 40,
            "handoff_archive_digest": digest,
            "review_digest": digest,
            "result_digest": digest,
            "attestation_digest": digest,
        }

    def test_loads_closed_frozen_contract(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "frozen.json"
            path.write_text(json.dumps(self._value()), encoding="utf-8")
            value = load_frozen_inputs(path)
        self.assertIsInstance(value, FrozenInputs)
        self.assertEqual(value.generation, "ghb-calibration-v2-g10")

    def test_rejects_unknown_or_missing_fields(self) -> None:
        value = self._value()
        value.pop("result_digest")
        value["extra"] = True
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "frozen.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaises(FrozenInputError):
                load_frozen_inputs(path)

    def test_rejects_non_g10_or_bad_commit(self) -> None:
        value = self._value()
        value["generation"] = "ghb-calibration-v2-g9"
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "frozen.json"
            path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaises(FrozenInputError):
                load_frozen_inputs(path)

    @mock.patch("tools.ghb_phase1b.frozen_inputs.subprocess.run")
    def test_tree_check_is_read_only_and_scoped(self, run: mock.Mock) -> None:
        run.side_effect = [
            mock.Mock(returncode=0, stdout="", stderr=""),
            mock.Mock(returncode=0, stdout="", stderr=""),
        ]
        assert_benchmark_tree_unchanged(
            Path.cwd(),
            "0" * 40,
            tracked_paths=("experiments/generic-harness-benchmark/runner/cli.py",),
        )
        command = run.call_args.args[0]
        self.assertEqual(
            command[:5],
            [
                "git",
                "-c",
                f"safe.directory={Path.cwd()}",
                "-C",
                str(Path.cwd()),
            ],
        )
        self.assertEqual(
            command[-2:], ["--", "experiments/generic-harness-benchmark/runner/cli.py"]
        )
        self.assertNotIn("checkout", command)

    def test_tree_check_accepts_only_the_explicit_root_owned_checkout(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "experiments" / "generic-harness-benchmark" / "runner"
            runtime.mkdir(parents=True)
            (runtime / "cli.py").write_text("print('fixture')\n", encoding="utf-8")
            subprocess.run(["git", "init", "-q", str(root)], check=True)
            subprocess.run(
                ["git", "-C", str(root), "config", "user.name", "fixture"],
                check=True,
            )
            subprocess.run(
                ["git", "-C", str(root), "config", "user.email", "fixture@example.invalid"],
                check=True,
            )
            subprocess.run(["git", "-C", str(root), "add", "."], check=True)
            subprocess.run(["git", "-C", str(root), "commit", "-qm", "fixture"], check=True)
            commit = subprocess.check_output(
                ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
            ).strip()

            with mock.patch.dict(
                os.environ, {"GIT_TEST_ASSUME_DIFFERENT_OWNER": "1"}, clear=False
            ):
                assert_benchmark_tree_unchanged(
                    root,
                    commit,
                    tracked_paths=(
                        "experiments/generic-harness-benchmark/runner/cli.py",
                    ),
                )

    def test_tree_check_rejects_paths_outside_frozen_benchmark(self) -> None:
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(
                Path.cwd(), "0" * 40, tracked_paths=("progress.md",)
            )

    def test_tree_check_rejects_empty_explicit_scope(self) -> None:
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(Path.cwd(), "0" * 40, tracked_paths=())

    @mock.patch("tools.ghb_phase1b.frozen_inputs.subprocess.run")
    def test_tree_check_rejects_drift(self, run: mock.Mock) -> None:
        run.side_effect = [
            mock.Mock(returncode=0, stdout="", stderr=""),
            mock.Mock(returncode=1, stdout="changed", stderr=""),
        ]
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(Path.cwd(), "0" * 40)

    @mock.patch("tools.ghb_phase1b.frozen_inputs.subprocess.run")
    def test_tree_check_rejects_untracked_runtime_source(self, run: mock.Mock) -> None:
        run.return_value = mock.Mock(
            returncode=0,
            stdout="?? experiments/generic-harness-benchmark/runner/new.py\n",
            stderr="",
        )
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(Path.cwd(), "0" * 40)

    @mock.patch("tools.ghb_phase1b.frozen_inputs.subprocess.run")
    def test_tree_check_rejects_git_status_failure(self, run: mock.Mock) -> None:
        run.return_value = mock.Mock(returncode=1, stdout="", stderr="git failed")
        with self.assertRaises(FrozenInputError):
            assert_benchmark_tree_unchanged(Path.cwd(), "0" * 40)

    def test_stage_d_source_digest_excludes_tests_and_bytecode(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "tools" / "ghb_phase1b"
            (runtime / "tests").mkdir(parents=True)
            (runtime / "__pycache__").mkdir()
            (runtime / "adapter.py").write_text("one", encoding="utf-8")
            (runtime / "tests" / "test_adapter.py").write_text("test", encoding="utf-8")
            (runtime / "__pycache__" / "adapter.pyc").write_bytes(b"cache")
            first = stage_d_source_digest(root)
            (runtime / "tests" / "test_adapter.py").write_text("changed", encoding="utf-8")
            (runtime / "__pycache__" / "adapter.pyc").write_bytes(b"changed-cache")
            self.assertEqual(first, stage_d_source_digest(root))
            (runtime / "adapter.py").write_text("two", encoding="utf-8")
            self.assertNotEqual(first, stage_d_source_digest(root))

    def test_stage_d_source_digest_rejects_symlink_and_hardlink(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            runtime = root / "tools" / "ghb_phase1b"
            runtime.mkdir(parents=True)
            source = runtime / "adapter.py"
            source.write_text("one", encoding="utf-8")
            link = runtime / "linked.py"
            try:
                link.symlink_to(source)
            except OSError as error:
                self.skipTest(f"symlink unavailable: {error}")
            with self.assertRaises(FrozenInputError):
                stage_d_source_digest(root)
            link.unlink()
            hardlink = runtime / "hardlinked.py"
            try:
                hardlink.hardlink_to(source)
            except OSError as error:
                self.skipTest(f"hardlink unavailable: {error}")
            with self.assertRaises(FrozenInputError):
                stage_d_source_digest(root)


class ProtocolCommitTreeEvidenceTests(unittest.TestCase):
    def test_closure_uses_exact_ordered_raw_blobs_and_canonical_digest(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        record_digest = _protocol_api("stage_d_protocol_closure_digest")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            commit, tree_oid = _protocol_repository(root)
            from_commit = record_at_tree(root, commit)
            from_tree = record_at_tree(root, tree_oid)

        expected_files = []
        for index, relative in enumerate(_PROTOCOL_OWNER_PATHS):
            payload = f"owner-{index}\n".encode()
            expected_files.append(
                {
                    "path": relative,
                    "size": len(payload),
                    "sha256": "sha256:" + hashlib.sha256(payload).hexdigest(),
                }
            )
        expected = {
            "record_type": "stage_d_authority_protocol_commit_tree_closure_v1",
            "schema_version": 1,
            "files": expected_files,
        }
        self.assertEqual(from_commit, expected)
        self.assertEqual(from_tree, expected)
        canonical = json.dumps(
            expected,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        self.assertFalse(canonical.endswith(b"\n"))
        self.assertEqual(
            record_digest(expected),
            "sha256:" + hashlib.sha256(canonical).hexdigest(),
        )

    def test_closure_digest_rejects_noncanonical_schema_and_types(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        record_digest = _protocol_api("stage_d_protocol_closure_digest")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _, tree_oid = _protocol_repository(root)
            baseline = record_at_tree(root, tree_oid)

        mutations: dict[str, object] = {}
        unknown_top = copy.deepcopy(baseline)
        unknown_top["unknown"] = None
        mutations["unknown top-level key"] = unknown_top
        missing_top = copy.deepcopy(baseline)
        missing_top.pop("schema_version")
        mutations["missing top-level key"] = missing_top
        wrong_record_type = copy.deepcopy(baseline)
        wrong_record_type["record_type"] = "other"
        mutations["wrong record type"] = wrong_record_type
        bool_version = copy.deepcopy(baseline)
        bool_version["schema_version"] = True
        mutations["bool schema version"] = bool_version
        tuple_files = copy.deepcopy(baseline)
        tuple_files["files"] = tuple(tuple_files["files"])
        mutations["non-list files"] = tuple_files
        reordered = copy.deepcopy(baseline)
        reordered["files"][0], reordered["files"][1] = (
            reordered["files"][1], reordered["files"][0]
        )
        mutations["reordered owners"] = reordered
        duplicated = copy.deepcopy(baseline)
        duplicated["files"][1]["path"] = duplicated["files"][0]["path"]
        mutations["duplicate owner"] = duplicated
        unknown_item = copy.deepcopy(baseline)
        unknown_item["files"][0]["unknown"] = None
        mutations["unknown item key"] = unknown_item
        missing_item = copy.deepcopy(baseline)
        missing_item["files"][0].pop("size")
        mutations["missing item key"] = missing_item
        bool_size = copy.deepcopy(baseline)
        bool_size["files"][0]["size"] = True
        mutations["bool size"] = bool_size
        negative_size = copy.deepcopy(baseline)
        negative_size["files"][0]["size"] = -1
        mutations["negative size"] = negative_size
        malformed_digest = copy.deepcopy(baseline)
        malformed_digest["files"][0]["sha256"] = "sha256:" + "A" * 64
        mutations["malformed digest"] = malformed_digest

        class MappingSubclass(dict):
            pass

        mutations["mapping subclass"] = MappingSubclass(copy.deepcopy(baseline))
        for name, mutated in mutations.items():
            with self.subTest(name=name), self.assertRaises(FrozenInputError):
                record_digest(mutated)

    def test_every_owner_blob_mutation_changes_only_its_closure_entry(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "baseline"
            _, baseline_tree = _protocol_repository(root)
            baseline = record_at_tree(root, baseline_tree)
            for index, relative in enumerate(_PROTOCOL_OWNER_PATHS):
                with self.subTest(path=relative):
                    changed_root = Path(raw) / f"changed-{index}"
                    _, changed_tree = _protocol_repository(
                        changed_root,
                        contents={relative: b"nested-constant-mutated\n"},
                    )
                    changed = record_at_tree(changed_root, changed_tree)
                    changed_indexes = [
                        position
                        for position, (before, after) in enumerate(
                            zip(baseline["files"], changed["files"], strict=True)
                        )
                        if before != after
                    ]
                    self.assertEqual(changed_indexes, [index])

    def test_selector_record_requires_eight_immutable_owners_and_exact_three_changes(self) -> None:
        selector_record = _protocol_api("stage_d_protocol_selector_change_record")
        record_digest = _protocol_api("stage_d_protocol_closure_digest")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _, before_tree = _protocol_repository(root)
            selector_contents = {
                relative: f"selector-after-{index}\n".encode()
                for index, relative in enumerate(_SELECTOR_PATHS)
            }
            for relative, payload in selector_contents.items():
                (root / relative).write_bytes(payload)
            _git(root, "add", *_SELECTOR_PATHS)
            _git(root, "commit", "-qm", "selector changes")
            after_tree = _git(root, "rev-parse", "HEAD^{tree}").stdout.strip()
            record = selector_record(root, before_tree, after_tree)

            expected = []
            for index, relative in enumerate(_SELECTOR_PATHS):
                owner_index = _PROTOCOL_OWNER_PATHS.index(relative)
                before = f"owner-{owner_index}\n".encode()
                after = f"selector-after-{index}\n".encode()
                expected.append(
                    {
                        "path": relative,
                        "before_size": len(before),
                        "before_sha256": "sha256:" + hashlib.sha256(before).hexdigest(),
                        "after_size": len(after),
                        "after_sha256": "sha256:" + hashlib.sha256(after).hexdigest(),
                    }
                )
            self.assertEqual(record, expected)
            canonical = json.dumps(
                expected,
                sort_keys=True,
                separators=(",", ":"),
                ensure_ascii=False,
                allow_nan=False,
            ).encode("utf-8")
            self.assertEqual(
                record_digest(record),
                "sha256:" + hashlib.sha256(canonical).hexdigest(),
            )

            non_selector = _PROTOCOL_OWNER_PATHS[0]
            (root / non_selector).write_bytes(b"immutable-drift\n")
            _git(root, "add", non_selector)
            _git(root, "commit", "-qm", "immutable drift")
            drift_tree = _git(root, "rev-parse", "HEAD^{tree}").stdout.strip()
            with self.assertRaisesRegex(FrozenInputError, "immutable"):
                selector_record(root, before_tree, drift_tree)

    def test_selector_digest_rejects_shape_order_and_value_drift(self) -> None:
        selector_record = _protocol_api("stage_d_protocol_selector_change_record")
        record_digest = _protocol_api("stage_d_protocol_closure_digest")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            commit, tree_oid = _protocol_repository(root)
            baseline = selector_record(root, commit, tree_oid)

        mutations: dict[str, object] = {}
        omitted = copy.deepcopy(baseline)
        omitted.pop()
        mutations["omitted selector"] = omitted
        fourth = copy.deepcopy(baseline)
        fourth.append(copy.deepcopy(fourth[-1]))
        mutations["fourth selector"] = fourth
        wrong_order = copy.deepcopy(baseline)
        wrong_order[0], wrong_order[1] = wrong_order[1], wrong_order[0]
        mutations["wrong order"] = wrong_order
        wrong_key = copy.deepcopy(baseline)
        wrong_key[0]["unknown"] = None
        mutations["wrong key"] = wrong_key
        wrong_size = copy.deepcopy(baseline)
        wrong_size[0]["before_size"] = False
        mutations["wrong size"] = wrong_size
        wrong_hash = copy.deepcopy(baseline)
        wrong_hash[0]["after_sha256"] = "sha256:" + "g" * 64
        mutations["wrong hash"] = wrong_hash
        non_selector = copy.deepcopy(baseline)
        non_selector[0]["path"] = _PROTOCOL_OWNER_PATHS[0]
        mutations["non-selector path"] = non_selector
        for name, mutated in mutations.items():
            with self.subTest(name=name), self.assertRaises(FrozenInputError):
                record_digest(mutated)

    def test_tree_reader_rejects_missing_wrong_mode_and_non_blob_entries(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        cases = {
            "missing": {"missing": _PROTOCOL_OWNER_PATHS[0]},
            "executable": {"executable": _PROTOCOL_OWNER_PATHS[0]},
            "symlink": {"symlink": _PROTOCOL_OWNER_PATHS[0]},
            "tree": {"tree": _PROTOCOL_OWNER_PATHS[0]},
        }
        with tempfile.TemporaryDirectory() as raw:
            for name, arguments in cases.items():
                with self.subTest(name=name):
                    root = Path(raw) / name
                    _, tree_oid = _protocol_repository(root, **arguments)
                    with self.assertRaises(FrozenInputError):
                        record_at_tree(root, tree_oid)

            submodule_root = Path(raw) / "submodule"
            commit, _ = _protocol_repository(submodule_root)
            _git(
                submodule_root,
                "update-index",
                "--add",
                "--cacheinfo",
                f"160000,{commit},{_PROTOCOL_OWNER_PATHS[0]}",
            )
            _git(submodule_root, "commit", "-qm", "submodule-mode")
            submodule_tree = _git(
                submodule_root, "rev-parse", "HEAD^{tree}"
            ).stdout.strip()
            with self.assertRaises(FrozenInputError):
                record_at_tree(submodule_root, submodule_tree)

    def test_tree_reader_rejects_short_ambiguous_and_failed_git_objects(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "repository"
            commit, tree_oid = _protocol_repository(root)
            for invalid in (commit[:12], tree_oid.upper(), "f" * 40):
                with self.subTest(oid=invalid), self.assertRaises(FrozenInputError):
                    record_at_tree(root, invalid)
            _git(root, "tag", "-am", "annotated", "protocol-tag", commit)
            tag_oid = _git(root, "rev-parse", "protocol-tag^{tag}").stdout.strip()
            with self.assertRaises(FrozenInputError):
                record_at_tree(root, tag_oid)
            with self.assertRaises(FrozenInputError):
                record_at_tree(Path(raw) / "not-a-repository", tree_oid)

    def test_selected_tree_ignores_worktree_index_cwd_environment_and_python_artifacts(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "repository"
            _, tree_oid = _protocol_repository(root)
            baseline = record_at_tree(root, tree_oid)
            for relative in _PROTOCOL_OWNER_PATHS:
                (root / relative).write_bytes(b"dirty-index-and-worktree\n")
            _git(root, "add", ".")
            ambient = Path(raw) / "ambient"
            ambient.mkdir()
            marker = ambient / "sitecustomize-imported"
            ambient.joinpath("sitecustomize.py").write_text(
                f"from pathlib import Path\nPath({str(marker)!r}).write_text('bad')\n",
                encoding="utf-8",
            )
            ambient.joinpath("tools.py").write_text("raise RuntimeError('ambient')\n")
            ambient.joinpath("cached.pyc").write_bytes(b"ambient-pyc")
            previous = Path.cwd()
            try:
                os.chdir(ambient)
                with mock.patch.dict(
                    os.environ,
                    {
                        "PYTHONPATH": str(ambient),
                        "PYTHONHOME": str(ambient / "python-home"),
                        "LD_LIBRARY_PATH": str(ambient / "lib"),
                    },
                    clear=False,
                ):
                    repeated = record_at_tree(root, tree_oid)
            finally:
                os.chdir(previous)
            self.assertEqual(repeated, baseline)
            self.assertFalse(marker.exists())

    @unittest.skipUnless(
        os.environ.get("TASK8_6_IMPLEMENTATION_COMMIT"),
        "requires the committed Task 8.6 implementation",
    )
    def test_independent_task8_6_commit_recompute(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        record_digest = _protocol_api("stage_d_protocol_closure_digest")
        root = Path(__file__).resolve().parents[3]
        commit = os.environ["TASK8_6_IMPLEMENTATION_COMMIT"]
        record = record_at_tree(root, commit)
        independently_recomputed = []
        tree_oid = _git(root, "rev-parse", f"{commit}^{{tree}}").stdout.strip()
        for relative in _PROTOCOL_OWNER_PATHS:
            entry = _git(root, "ls-tree", tree_oid, "--", relative).stdout.strip()
            metadata, observed_path = entry.split("\t", 1)
            mode, object_type, _ = metadata.split(" ", 2)
            self.assertEqual((mode, object_type, observed_path), ("100644", "blob", relative))
            payload = _git(
                root, "cat-file", "blob", f"{tree_oid}:{relative}", text=False
            ).stdout
            independently_recomputed.append(
                {
                    "path": relative,
                    "size": len(payload),
                    "sha256": "sha256:" + hashlib.sha256(payload).hexdigest(),
                }
            )
        expected = {
            "record_type": "stage_d_authority_protocol_commit_tree_closure_v1",
            "schema_version": 1,
            "files": independently_recomputed,
        }
        self.assertEqual(record, expected)
        canonical = json.dumps(
            expected,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
        self.assertEqual(
            record_digest(record),
            "sha256:" + hashlib.sha256(canonical).hexdigest(),
        )


if __name__ == "__main__":
    unittest.main()
