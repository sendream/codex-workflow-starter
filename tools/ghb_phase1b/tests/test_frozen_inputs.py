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


def _hash_raw_tree(root: Path, payload: bytes) -> str:
    completed = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "hash-object",
            "--literally",
            "-w",
            "-t",
            "tree",
            "--stdin",
        ],
        input=payload,
        check=True,
        capture_output=True,
    )
    return completed.stdout.decode("ascii").strip()


def _replace_raw_tree_entry_oid(
    payload: bytes, name: str, before_oid: str, after_oid: str
) -> bytes:
    before = name.encode("utf-8") + b"\0" + bytes.fromhex(before_oid)
    after = name.encode("utf-8") + b"\0" + bytes.fromhex(after_oid)
    if payload.count(before) != 1:
        raise AssertionError(f"raw tree fixture entry is not unique: {name}")
    return payload.replace(before, after, 1)


def _tree_with_raw_owner_mode(
    root: Path, tree_oid: str, relative: str, raw_mode: str
) -> str:
    parent, name = relative.rsplit("/", 1)
    leaf_tree_oid = _git(root, "rev-parse", f"{tree_oid}:{parent}").stdout.strip()
    blob_oid = _git(root, "rev-parse", f"{tree_oid}:{relative}").stdout.strip()
    leaf_payload = _git(
        root, "cat-file", "tree", leaf_tree_oid, text=False
    ).stdout
    canonical = b"100644 " + name.encode("utf-8") + b"\0" + bytes.fromhex(blob_oid)
    malformed = raw_mode.encode("ascii") + b" " + name.encode("utf-8") + b"\0" + bytes.fromhex(blob_oid)
    if leaf_payload.count(canonical) != 1:
        raise AssertionError("canonical owner tree entry is not unique")
    new_leaf_oid = _hash_raw_tree(root, leaf_payload.replace(canonical, malformed, 1))

    tools_tree_oid = _git(root, "rev-parse", f"{tree_oid}:tools").stdout.strip()
    tools_payload = _git(
        root, "cat-file", "tree", tools_tree_oid, text=False
    ).stdout
    new_tools_oid = _hash_raw_tree(
        root,
        _replace_raw_tree_entry_oid(
            tools_payload, "ghb_phase1b", leaf_tree_oid, new_leaf_oid
        ),
    )
    root_payload = _git(root, "cat-file", "tree", tree_oid, text=False).stdout
    return _hash_raw_tree(
        root,
        _replace_raw_tree_entry_oid(root_payload, "tools", tools_tree_oid, new_tools_oid),
    )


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
    def test_git_replace_refs_cannot_change_or_promote_selected_objects(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        with tempfile.TemporaryDirectory() as raw:
            for replacement_kind in ("commit", "tree", "blob"):
                with self.subTest(replacement_kind=replacement_kind):
                    root = Path(raw) / replacement_kind
                    commit, tree_oid = _protocol_repository(root)
                    baseline = record_at_tree(root, commit)
                    owner = _PROTOCOL_OWNER_PATHS[0]
                    (root / owner).write_bytes(b"replacement-object\n")
                    _git(root, "add", owner)
                    _git(root, "commit", "-qm", "replacement")
                    replacement_commit = _git(root, "rev-parse", "HEAD").stdout.strip()
                    replacement_tree = _git(
                        root, "rev-parse", "HEAD^{tree}"
                    ).stdout.strip()
                    if replacement_kind == "commit":
                        selected, replacement = commit, replacement_commit
                    elif replacement_kind == "tree":
                        selected, replacement = tree_oid, replacement_tree
                    else:
                        selected = _git(
                            root, "rev-parse", f"{tree_oid}:{owner}"
                        ).stdout.strip()
                        replacement = _git(
                            root, "rev-parse", f"{replacement_tree}:{owner}"
                        ).stdout.strip()
                    _git(root, "replace", selected, replacement)
                    self.assertEqual(record_at_tree(root, commit), baseline)

            tag_root = Path(raw) / "tag"
            commit, _ = _protocol_repository(tag_root)
            _git(tag_root, "tag", "-am", "tag", "protocol-tag", commit)
            tag_oid = _git(
                tag_root, "rev-parse", "protocol-tag^{tag}"
            ).stdout.strip()
            _git(tag_root, "update-ref", f"refs/replace/{tag_oid}", commit)
            with self.assertRaises(FrozenInputError):
                record_at_tree(tag_root, tag_oid)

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

    def test_digest_rejects_callback_keys_and_values_without_invoking_them(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        selector_record = _protocol_api("stage_d_protocol_selector_change_record")
        record_digest = _protocol_api("stage_d_protocol_closure_digest")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            commit, tree_oid = _protocol_repository(root)
            closure = record_at_tree(root, tree_oid)
            selector = selector_record(root, commit, tree_oid)

        calls: list[str] = []
        cross_item = closure["files"][0]

        class CallbackString(str):
            def _called(self, name: str) -> None:
                calls.append(name)
                cross_item["size"] = 999999

            def __hash__(self) -> int:
                self._called("hash")
                return super().__hash__()

            def __eq__(self, other: object) -> bool:
                self._called("eq")
                return super().__eq__(other)

            def __ne__(self, other: object) -> bool:
                self._called("ne")
                return super().__ne__(other)

            def __str__(self) -> str:
                self._called("str")
                return super().__str__()

        cases: list[tuple[str, object]] = []
        top_key = copy.deepcopy(closure)
        top_value = top_key.pop("record_type")
        top_key[CallbackString("record_type")] = top_value
        cases.append(("top-level key subtype", top_key))
        file_key = copy.deepcopy(closure)
        file_value = file_key["files"][0].pop("path")
        file_key["files"][0][CallbackString("path")] = file_value
        cases.append(("file key subtype", file_key))
        selector_key = copy.deepcopy(selector)
        selector_value = selector_key[0].pop("path")
        selector_key[0][CallbackString("path")] = selector_value
        cases.append(("selector key subtype", selector_key))
        record_type_value = copy.deepcopy(closure)
        record_type_value["record_type"] = CallbackString(
            "stage_d_authority_protocol_commit_tree_closure_v1"
        )
        cases.append(("record type value subtype", record_type_value))

        calls.clear()
        original_size = cross_item["size"]
        for name, value in cases:
            with self.subTest(name=name), self.assertRaises(FrozenInputError):
                record_digest(value)
            self.assertEqual(calls, [])
            self.assertEqual(cross_item["size"], original_size)

    def test_digest_uses_fresh_snapshot_if_source_mutates_at_serialization(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        selector_record = _protocol_api("stage_d_protocol_selector_change_record")
        record_digest = _protocol_api("stage_d_protocol_closure_digest")
        real_json_dumps = json.dumps
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            commit, tree_oid = _protocol_repository(root)
            records = (
                record_at_tree(root, tree_oid),
                selector_record(root, commit, tree_oid),
            )

        for index, record in enumerate(records):
            with self.subTest(index=index):
                pristine = copy.deepcopy(record)
                canonical = real_json_dumps(
                    pristine,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                    allow_nan=False,
                ).encode("utf-8")
                expected = "sha256:" + hashlib.sha256(canonical).hexdigest()

                def mutate_source_then_dump(value: object, **kwargs: object) -> str:
                    if type(record) is dict:
                        record["files"][0]["size"] += 1
                    else:
                        record[0]["before_size"] += 1
                    return real_json_dumps(value, **kwargs)

                with mock.patch.object(
                    frozen_inputs.json, "dumps", side_effect=mutate_source_then_dump
                ):
                    self.assertEqual(record_digest(record), expected)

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

    def test_tree_reader_rejects_noncanonical_raw_regular_file_modes(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            _, tree_oid = _protocol_repository(root)
            for raw_mode in ("100664", "100640", "100600"):
                with self.subTest(raw_mode=raw_mode):
                    malformed_tree = _tree_with_raw_owner_mode(
                        root, tree_oid, _PROTOCOL_OWNER_PATHS[0], raw_mode
                    )
                    with self.assertRaises(FrozenInputError):
                        record_at_tree(root, malformed_tree)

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

    def test_missing_promisor_blob_never_starts_transport_or_changes_object_db(self) -> None:
        record_at_tree = _protocol_api("stage_d_protocol_closure_record_at_tree")
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw) / "repository"
            transport_marker = Path(raw) / "transport-started"
            transport_helper = Path(raw) / "transport-helper"
            _, tree_oid = _protocol_repository(root)
            owner = _PROTOCOL_OWNER_PATHS[0]
            blob_oid = _git(
                root, "rev-parse", f"{tree_oid}:{owner}"
            ).stdout.strip()
            transport_helper.write_text(
                "#!/bin/sh\n"
                "touch \"$1\"\n"
                "exit 1\n",
                encoding="utf-8",
            )
            transport_helper.chmod(0o755)
            for key, value in (
                ("extensions.partialClone", "origin"),
                ("remote.origin.promisor", "true"),
                ("remote.origin.partialclonefilter", "blob:none"),
                ("protocol.ext.allow", "always"),
                (
                    "remote.origin.url",
                    f"ext::{transport_helper} {transport_marker}",
                ),
            ):
                _git(root, "config", key, value)
            object_path = root / ".git" / "objects" / blob_oid[:2] / blob_oid[2:]
            object_path.unlink()

            def object_db_snapshot() -> dict[str, tuple[int, str]]:
                object_root = root / ".git" / "objects"
                return {
                    path.relative_to(object_root).as_posix(): (
                        path.stat().st_size,
                        hashlib.sha256(path.read_bytes()).hexdigest(),
                    )
                    for path in sorted(object_root.rglob("*"))
                    if path.is_file()
                }

            before = object_db_snapshot()
            with self.assertRaises(FrozenInputError):
                record_at_tree(root, tree_oid)
            self.assertFalse(transport_marker.exists())
            self.assertEqual(object_db_snapshot(), before)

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
