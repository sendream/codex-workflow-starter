from __future__ import annotations

import copy
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import unittest
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
RUNNER = ROOT / "runner"
import sys

sys.path.insert(0, str(RUNNER))

from calibration.stage_c_handoff_v2 import (  # noqa: E402
    ARCHIVE_NAME,
    StageCHandoffError,
    StageCHandoffInputs,
    build_stage_c_handoff,
    open_stage_c_handoff,
)
from calibration import stage_c_handoff_v2 as handoff_a  # noqa: E402
from calibration import evidence_manifest_v2  # noqa: E402
from calibration import raw_case_facts_v2  # noqa: E402
from shared.canonical import canonical_bytes, digest_value  # noqa: E402
from verifier.stage_c_handoff_b_v2 import (  # noqa: E402
    StageCHandoffBError,
    open_stage_c_handoff as open_stage_c_handoff_b,
)
from verifier import stage_c_handoff_b_v2 as handoff_b  # noqa: E402


GENERATION = "ghb-calibration-v2-g10"
LONG_FORMAL_BASENAME = (
    "run--e1c01ccbe6101518254e89058f9776315a453e94e6c64fcbc605cbf0e0f9de1d"
    "--artifact--74290c440a8fa506e845181ef6fd882dc9b0142d34200d722cc66f4e3ce71b97"
    ".json"
)
OBJECT_PATH = re.compile(
    r"^ghb-calibration-v2-g10-stage-c-handoff/"
    r"objects/sha256/[0-9a-f]{2}/[0-9a-f]{62}$"
)


def _sha256(raw: bytes) -> str:
    return "sha256:" + hashlib.sha256(raw).hexdigest()


def _git(
    *arguments: str,
    cwd: Path,
    env: dict[str, str] | None = None,
) -> str:
    selected_env = os.environ.copy()
    selected_env.update(
        {
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "LC_ALL": "C",
        }
    )
    if env:
        selected_env.update(env)
    completed = subprocess.run(
        ["git", *arguments],
        cwd=cwd,
        env=selected_env,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return completed.stdout.decode("utf-8").strip()


def _write(path: Path, raw: bytes, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(raw)
    path.chmod(mode)


class HandoffFixture:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.source_repo = root / "source-repository"
        self.source_repo.mkdir(parents=True)
        _git("init", "-q", "-b", "main", cwd=self.source_repo)
        _git("config", "user.email", "stage-c@example.invalid", cwd=self.source_repo)
        _git("config", "user.name", "Stage C Fixture", cwd=self.source_repo)

        readme = self.source_repo / "README.md"
        _write(readme, b"base source\n", 0o644)
        _git("add", "README.md", cwd=self.source_repo)
        commit_env = {
            "GIT_AUTHOR_DATE": "2026-07-31T00:00:00Z",
            "GIT_COMMITTER_DATE": "2026-07-31T00:00:00Z",
        }
        _git("commit", "-q", "-m", "base", cwd=self.source_repo, env=commit_env)
        self.base_commit = _git("rev-parse", "HEAD", cwd=self.source_repo)

        tracked = self.source_repo / "benchmark" / "tracked.txt"
        _write(tracked, b"bound benchmark bytes\n", 0o644)
        executable = self.source_repo / "runner.sh"
        _write(executable, b"#!/bin/sh\nexit 0\n", 0o755)
        _git("add", "benchmark/tracked.txt", "runner.sh", cwd=self.source_repo)
        commit_env = {
            "GIT_AUTHOR_DATE": "2026-07-31T00:00:01Z",
            "GIT_COMMITTER_DATE": "2026-07-31T00:00:01Z",
        }
        _git("commit", "-q", "-m", "head", cwd=self.source_repo, env=commit_env)
        self.head_commit = _git("rev-parse", "HEAD", cwd=self.source_repo)

        self.source_bundle = root / "source.git.bundle"
        _git(
            "bundle",
            "create",
            str(self.source_bundle),
            "refs/heads/main",
            cwd=self.source_repo,
        )
        self.source_bundle.chmod(0o644)
        tree = subprocess.run(
            ["git", "ls-tree", "-r", "-z", self.head_commit],
            cwd=self.source_repo,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        ).stdout
        tracked_rows: list[dict[str, str]] = []
        for encoded in tree.split(b"\0"):
            if not encoded:
                continue
            metadata, encoded_path = encoded.split(b"\t", 1)
            mode, object_type, object_id = metadata.decode("ascii").split(" ")
            if object_type != "blob":
                raise AssertionError("fixture unexpectedly contains a non-blob")
            tracked_rows.append(
                {
                    "blob_id": object_id,
                    "mode": mode,
                    "path": encoded_path.decode("utf-8"),
                }
            )
        tracked_rows.sort(key=lambda row: row["path"].encode("utf-8"))
        self.source_manifest_value: dict[str, object] = {
            "benchmark_base_commit": self.base_commit,
            "implementation_commit": self.head_commit,
            "manifest_version": 1,
            "object_format": "sha1",
            "required_commits": [self.base_commit, self.head_commit],
            "required_refs": [
                {
                    "commit": self.head_commit,
                    "name": "refs/heads/main",
                }
            ],
            "suite_generation": GENERATION,
            "tracked_paths": tracked_rows,
        }
        self.source_manifest = root / "source-manifest.json"
        _write(
            self.source_manifest,
            canonical_bytes(self.source_manifest_value),
            0o644,
        )

        self.state_root = root / "state"
        generation_index_name = (
            "generation--"
            + hashlib.sha256(GENERATION.encode("utf-8")).hexdigest()
            + "--index.json"
        )
        _write(
            self.state_root / generation_index_name,
            canonical_bytes(
                {
                    "generation": GENERATION,
                    "record_type": "generation_index",
                }
            ),
        )
        _write(
            self.state_root / LONG_FORMAL_BASENAME,
            canonical_bytes(
                {
                    "record_type": "run_artifact",
                    "run_id": "phase1a-0001",
                }
            ),
        )

        self.report_root = root / "report"
        _write(
            self.report_root / "phase1a-hardening-report.json",
            canonical_bytes({"generation": GENERATION, "status": "pass"}),
            0o644,
        )

        self.runtime_root = root / "runtime-bundle"
        _write(self.runtime_root / "objects" / "runtime.bin", b"runtime\x00bytes", 0o400)
        _write(
            self.runtime_root / "manifest.json",
            canonical_bytes({"generation": GENERATION, "runtime": "fixture"}),
            0o644,
        )

        self.evidence_root = root / "evidence"
        _write(
            self.evidence_root / "authoritative" / "verifier-final.log",
            b"verifier pass\n",
            0o600,
        )
        evidence_body = {
            "artifacts": [],
            "implementation_commit": self.head_commit,
            "manifest_version": 2,
            "suite_generation": GENERATION,
        }
        self.evidence_manifest_value = {
            **evidence_body,
            "manifest_content_digest": digest_value(evidence_body),
        }
        _write(
            self.evidence_root
            / "authoritative"
            / "evidence-manifest.json",
            canonical_bytes(self.evidence_manifest_value),
            0o600,
        )

        self.pre_i2_result = root / "pre-i2-global-m0-result.json"
        _write(
            self.pre_i2_result,
            canonical_bytes(
                {
                    "attestation_allowed": False,
                    "generation": GENERATION,
                    "global_m0_independent_established": False,
                    "phase1b_ready": False,
                }
            ),
            0o644,
        )
        self.review_profile = root / "global-m0-review-profile.json"
        _write(
            self.review_profile,
            canonical_bytes(
                {
                    "generation": GENERATION,
                    "profile_id": "global-m0-review-v1",
                }
            ),
            0o644,
        )
        self.review_instructions = root / "global-m0-review-instructions.md"
        _write(
            self.review_instructions,
            b"# Global M0 review\n\nConsume exact archive bytes.\n",
            0o644,
        )
        self.verified_closure_digest = digest_value(
            {"generation": GENERATION, "verified": "formal-closure"}
        )
        self.inputs = StageCHandoffInputs(
            evidence_root=self.evidence_root,
            generation=GENERATION,
            pre_i2_result=self.pre_i2_result,
            report_root=self.report_root,
            review_instructions=self.review_instructions,
            review_profile=self.review_profile,
            runtime_bundle_root=self.runtime_root,
            source_bundle=self.source_bundle,
            source_manifest=self.source_manifest,
            state_root=self.state_root,
            verified_closure_digest=self.verified_closure_digest,
        )

    def archive(self, name: str = "archive") -> Path:
        destination = self.root / name / ARCHIVE_NAME
        destination.parent.mkdir()
        build_stage_c_handoff(self.inputs, destination)
        return destination

    def remove_source_repository(self) -> None:
        shutil.rmtree(self.source_repo)


class _Entry:
    def __init__(
        self,
        *,
        data: bytes,
        linkname: str,
        mode: int,
        name: str,
        typeflag: bytes,
        uid: int = 0,
        gid: int = 0,
        mtime: int = 0,
    ) -> None:
        self.data = data
        self.linkname = linkname
        self.mode = mode
        self.name = name
        self.typeflag = typeflag
        self.uid = uid
        self.gid = gid
        self.mtime = mtime


def _read_entries(archive: Path) -> list[_Entry]:
    result: list[_Entry] = []
    with tarfile.open(archive, "r:gz") as opened:
        for member in opened:
            extracted = opened.extractfile(member) if member.isfile() else None
            result.append(
                _Entry(
                    data=b"" if extracted is None else extracted.read(),
                    linkname=member.linkname,
                    mode=member.mode,
                    name=member.name,
                    typeflag=member.type,
                    uid=member.uid,
                    gid=member.gid,
                    mtime=member.mtime,
                )
            )
    return result


def _gzip(raw: bytes) -> bytes:
    target = io.BytesIO()
    with gzip.GzipFile(
        filename="",
        mode="wb",
        fileobj=target,
        compresslevel=9,
        mtime=0,
    ) as compressed:
        compressed.write(raw)
    encoded = bytearray(target.getvalue())
    encoded[9] = 255
    return bytes(encoded)


def _write_entries(
    path: Path,
    entries: list[_Entry],
    *,
    archive_format: int = tarfile.USTAR_FORMAT,
) -> Path:
    stream = io.BytesIO()
    with tarfile.open(
        fileobj=stream,
        mode="w",
        format=archive_format,
    ) as output:
        for entry in entries:
            member = tarfile.TarInfo(entry.name)
            member.type = entry.typeflag
            member.mode = entry.mode
            member.uid = entry.uid
            member.gid = entry.gid
            member.uname = ""
            member.gname = ""
            member.mtime = entry.mtime
            member.linkname = entry.linkname
            member.size = len(entry.data) if entry.typeflag in {b"0", b"\0"} else 0
            output.addfile(
                member,
                io.BytesIO(entry.data) if member.size else None,
            )
    path.parent.mkdir(parents=True)
    path.write_bytes(_gzip(stream.getvalue()))
    return path


def _mutated_archive(
    fixture: HandoffFixture,
    source: Path,
    label: str,
    mutate: object,
    *,
    archive_format: int = tarfile.USTAR_FORMAT,
) -> Path:
    entries = _read_entries(source)
    if callable(mutate):
        mutate(entries)
    destination = fixture.root / label / ARCHIVE_NAME
    return _write_entries(destination, entries, archive_format=archive_format)


def _manifest_entry(entries: list[_Entry]) -> _Entry:
    matches = [
        entry
        for entry in entries
        if entry.name.endswith("/handoff-manifest.json")
    ]
    if len(matches) != 1:
        raise AssertionError("fixture archive does not have one manifest")
    return matches[0]


def _object_entry_for_logical(
    entries: list[_Entry],
    logical_path: str,
) -> _Entry:
    manifest = json.loads(_manifest_entry(entries).data)
    row = next(
        item
        for item in manifest["logical_files"]
        if item["path"] == logical_path
    )
    digest = row["object_digest"].removeprefix("sha256:")
    suffix = f"/objects/sha256/{digest[:2]}/{digest[2:]}"
    return next(entry for entry in entries if entry.name.endswith(suffix))


def _replace_logical_bytes(
    entries: list[_Entry],
    logical_path: str,
    replacement: bytes,
) -> None:
    manifest_entry = _manifest_entry(entries)
    manifest = json.loads(manifest_entry.data)
    row = next(
        item
        for item in manifest["logical_files"]
        if item["path"] == logical_path
    )
    old_digest = row["object_digest"]
    new_digest = _sha256(replacement)
    row["byte_count"] = len(replacement)
    row["object_digest"] = new_digest

    root = manifest_entry.name.rsplit("/", 1)[0]
    new_hex = new_digest.removeprefix("sha256:")
    new_name = f"{root}/objects/sha256/{new_hex[:2]}/{new_hex[2:]}"
    if not any(entry.name == f"{root}/objects/sha256/{new_hex[:2]}" for entry in entries):
        entries.append(
            _Entry(
                data=b"",
                linkname="",
                mode=0o755,
                name=f"{root}/objects/sha256/{new_hex[:2]}",
                typeflag=b"5",
            )
        )
    if not any(entry.name == new_name for entry in entries):
        entries.append(
            _Entry(
                data=replacement,
                linkname="",
                mode=0o644,
                name=new_name,
                typeflag=b"0",
            )
        )
    if not any(
        item["object_digest"] == old_digest
        for item in manifest["logical_files"]
    ):
        old_hex = old_digest.removeprefix("sha256:")
        old_name = f"{root}/objects/sha256/{old_hex[:2]}/{old_hex[2:]}"
        entries[:] = [entry for entry in entries if entry.name != old_name]
        old_prefix = f"{root}/objects/sha256/{old_hex[:2]}"
        if not any(
            entry.name.startswith(old_prefix + "/")
            for entry in entries
        ):
            entries[:] = [
                entry for entry in entries if entry.name != old_prefix
            ]

    root_rows: dict[str, list[dict[str, object]]] = {
        "formal/evidence": [],
        "formal/report": [],
        "formal/runtime-bundle": [],
        "formal/state": [],
        "results": [],
        "review": [],
        "source": [],
    }
    for logical_row in manifest["logical_files"]:
        path = logical_row["path"]
        selected_root = next(
            prefix
            for prefix in root_rows
            if path == prefix or path.startswith(prefix + "/")
        )
        root_rows[selected_root].append(logical_row)
    manifest["logical_root_digests"] = {
        key: digest_value(value)
        for key, value in sorted(root_rows.items())
    }
    manifest_entry.data = canonical_bytes(manifest)
    entries.sort(key=lambda entry: entry.name.encode("utf-8"))


def _add_logical_file(
    entries: list[_Entry],
    logical_path: str,
    raw: bytes,
    *,
    logical_mode: str = "0600",
) -> None:
    manifest_entry = _manifest_entry(entries)
    manifest = json.loads(manifest_entry.data)
    digest = _sha256(raw)
    manifest["logical_files"].append(
        {
            "byte_count": len(raw),
            "logical_mode": logical_mode,
            "object_digest": digest,
            "path": logical_path,
        }
    )
    manifest["logical_files"].sort(
        key=lambda row: row["path"].encode("utf-8")
    )

    root = manifest_entry.name.rsplit("/", 1)[0]
    encoded = digest.removeprefix("sha256:")
    object_directory = f"{root}/objects/sha256/{encoded[:2]}"
    object_path = f"{object_directory}/{encoded[2:]}"
    if not any(entry.name == object_directory for entry in entries):
        entries.append(
            _Entry(
                data=b"",
                linkname="",
                mode=0o755,
                name=object_directory,
                typeflag=b"5",
            )
        )
    if not any(entry.name == object_path for entry in entries):
        entries.append(
            _Entry(
                data=raw,
                linkname="",
                mode=0o644,
                name=object_path,
                typeflag=b"0",
            )
        )

    root_rows: dict[str, list[dict[str, object]]] = {
        "formal/evidence": [],
        "formal/report": [],
        "formal/runtime-bundle": [],
        "formal/state": [],
        "results": [],
        "review": [],
        "source": [],
    }
    for row in manifest["logical_files"]:
        selected_root = next(
            prefix
            for prefix in root_rows
            if row["path"] == prefix
            or row["path"].startswith(prefix + "/")
        )
        root_rows[selected_root].append(row)
    manifest["logical_root_digests"] = {
        key: digest_value(value)
        for key, value in sorted(root_rows.items())
    }
    manifest_entry.data = canonical_bytes(manifest)
    entries.sort(key=lambda entry: entry.name.encode("utf-8"))


def _raw_headers(archive: Path) -> list[tuple[bytes, bytes]]:
    raw = gzip.decompress(archive.read_bytes())
    headers: list[tuple[bytes, bytes]] = []
    offset = 0
    while raw[offset : offset + 512] != b"\0" * 512:
        header = raw[offset : offset + 512]
        if len(header) != 512:
            raise AssertionError("truncated test archive")
        size_field = header[124:136].rstrip(b"\0 ")
        size = int(size_field or b"0", 8)
        headers.append((header, raw[offset + 512 : offset + 512 + size]))
        offset += 512 + ((size + 511) // 512) * 512
    return headers


class StageCHandoffArchiveTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.fixture = HandoffFixture(Path(self.temporary.name))

    def assert_rejected_by_both(self, archive: Path, code: str) -> None:
        for opener, error_type in (
            (open_stage_c_handoff, StageCHandoffError),
            (open_stage_c_handoff_b, StageCHandoffBError),
        ):
            with self.subTest(opener=opener.__module__, code=code):
                with self.assertRaises(error_type) as raised:
                    opener(archive)
                self.assertEqual(raised.exception.code, code)

    def test_evidence_manifest_binding_requires_exact_canonical_bytes(
        self,
    ) -> None:
        path = (
            self.fixture.evidence_root
            / "authoritative"
            / "evidence-manifest.json"
        )
        raw = path.read_bytes()
        binding = evidence_manifest_v2.validate_evidence_manifest_binding(
            raw,
            expected_generation=GENERATION,
        )
        self.assertEqual(binding, _sha256(raw))

        manifest = json.loads(raw)
        for changed, generation in (
            (raw + b" ", GENERATION),
            (
                canonical_bytes(
                    {
                        **manifest,
                        "manifest_content_digest": "sha256:" + ("0" * 64),
                    }
                ),
                GENERATION,
            ),
            (raw, "ghb-calibration-v2-g8"),
        ):
            with self.subTest(generation=generation, size=len(changed)):
                with self.assertRaises(
                    evidence_manifest_v2.EvidenceManifestError
                ):
                    evidence_manifest_v2.validate_evidence_manifest_binding(
                        changed,
                        expected_generation=generation,
                    )

    def test_reader_rejects_mixed_generation_evidence_manifest(self) -> None:
        archive = self.fixture.archive()
        logical_path = (
            "formal/evidence/authoritative/evidence-manifest.json"
        )

        def mix_generation(entries: list[_Entry]) -> None:
            evidence = json.loads(
                _object_entry_for_logical(entries, logical_path).data
            )
            evidence["suite_generation"] = "ghb-calibration-v2-g9"
            body = {
                key: value
                for key, value in evidence.items()
                if key != "manifest_content_digest"
            }
            evidence["manifest_content_digest"] = digest_value(body)
            replacement = canonical_bytes(evidence)
            _replace_logical_bytes(entries, logical_path, replacement)

            manifest = _manifest_entry(entries)
            manifest_value = json.loads(manifest.data)
            manifest_value["review_bindings"][
                "evidence_manifest_digest"
            ] = _sha256(replacement)
            manifest.data = canonical_bytes(manifest_value)

        changed = _mutated_archive(
            self.fixture,
            archive,
            "mixed-evidence-generation",
            mix_generation,
        )
        self.assert_rejected_by_both(
            changed,
            "handoff_manifest_invalid",
        )

    def test_manifest_versions_require_exact_json_integers(self) -> None:
        archive = self.fixture.archive()

        for version in (True, 1.0):
            def change_handoff_version(
                entries: list[_Entry],
                selected: object = version,
            ) -> None:
                manifest = _manifest_entry(entries)
                value = json.loads(manifest.data)
                value["manifest_version"] = selected
                manifest.data = canonical_bytes(value)

            changed = _mutated_archive(
                self.fixture,
                archive,
                f"handoff-version-{type(version).__name__}",
                change_handoff_version,
            )
            self.assert_rejected_by_both(
                changed,
                "handoff_manifest_invalid",
            )

            def change_source_version(
                entries: list[_Entry],
                selected: object = version,
            ) -> None:
                logical_path = "source/source-manifest.json"
                value = json.loads(
                    _object_entry_for_logical(
                        entries,
                        logical_path,
                    ).data
                )
                value["manifest_version"] = selected
                _replace_logical_bytes(
                    entries,
                    logical_path,
                    canonical_bytes(value),
                )

            changed = _mutated_archive(
                self.fixture,
                archive,
                f"source-version-{type(version).__name__}",
                change_source_version,
            )
            self.assert_rejected_by_both(
                changed,
                "source_manifest_invalid",
            )

    def test_evidence_version_requires_exact_json_integer(self) -> None:
        archive = self.fixture.archive()
        logical_path = (
            "formal/evidence/authoritative/evidence-manifest.json"
        )

        for version in (True, 2.0):
            evidence = dict(self.fixture.evidence_manifest_value)
            evidence["manifest_version"] = version
            body = {
                key: value
                for key, value in evidence.items()
                if key != "manifest_content_digest"
            }
            evidence["manifest_content_digest"] = digest_value(body)
            replacement = canonical_bytes(evidence)
            with self.assertRaises(
                evidence_manifest_v2.EvidenceManifestError
            ):
                evidence_manifest_v2.validate_evidence_manifest_binding(
                    replacement,
                    expected_generation=GENERATION,
                )

            def change_evidence_version(
                entries: list[_Entry],
                raw: bytes = replacement,
            ) -> None:
                _replace_logical_bytes(
                    entries,
                    logical_path,
                    raw,
                )
                handoff = _manifest_entry(entries)
                value = json.loads(handoff.data)
                value["review_bindings"][
                    "evidence_manifest_digest"
                ] = _sha256(raw)
                handoff.data = canonical_bytes(value)

            changed = _mutated_archive(
                self.fixture,
                archive,
                f"evidence-version-{type(version).__name__}",
                change_evidence_version,
            )
            self.assert_rejected_by_both(
                changed,
                "handoff_manifest_invalid",
            )

    def test_byte_identical_repack_and_exact_ustar_gzip_headers(self) -> None:
        first = self.fixture.archive("first")
        second = self.fixture.archive("second")

        self.assertEqual(first.read_bytes(), second.read_bytes())
        self.assertEqual(
            first.read_bytes()[:10],
            b"\x1f\x8b\x08\x00\x00\x00\x00\x00\x02\xff",
        )
        headers = _raw_headers(first)
        names: list[str] = []
        for header, _ in headers:
            self.assertEqual(header[257:263], b"ustar\0")
            self.assertEqual(header[263:265], b"00")
            self.assertEqual(int(header[108:116].rstrip(b"\0 ") or b"0", 8), 0)
            self.assertEqual(int(header[116:124].rstrip(b"\0 ") or b"0", 8), 0)
            self.assertEqual(int(header[136:148].rstrip(b"\0 ") or b"0", 8), 0)
            self.assertEqual(header[265:297], b"\0" * 32)
            self.assertEqual(header[297:329], b"\0" * 32)
            name = header[0:100].split(b"\0", 1)[0]
            prefix = header[345:500].split(b"\0", 1)[0]
            full = b"/".join(part for part in (prefix, name) if part)
            names.append(full.decode("utf-8"))
            expected_mode = 0o755 if header[156:157] == b"5" else 0o644
            self.assertEqual(
                int(header[100:108].rstrip(b"\0 ") or b"0", 8),
                expected_mode,
            )
        self.assertEqual(names, sorted(names, key=lambda item: item.encode("utf-8")))
        self.assertEqual(
            names[0],
            "ghb-calibration-v2-g10-stage-c-handoff/",
        )
        self.assertEqual(
            [
                name
                for name in names
                if name.endswith("/handoff-manifest.json")
            ],
            [
                "ghb-calibration-v2-g10-stage-c-handoff/"
                "handoff-manifest.json"
            ],
        )
        self.assertTrue(
            all(
                OBJECT_PATH.fullmatch(name) is not None
                for name in names
                if "/objects/sha256/" in name
                and len(name.rsplit("/", 1)[-1]) == 62
            )
        )

        for opener in (open_stage_c_handoff, open_stage_c_handoff_b):
            with opener(first) as held:
                repack = self.fixture.root / opener.__module__ / ARCHIVE_NAME
                held.repack(repack)
                self.assertEqual(repack.read_bytes(), first.read_bytes())

    def test_long_formal_basename_is_manifest_only_and_materializes(self) -> None:
        self.assertEqual(len(LONG_FORMAL_BASENAME.encode("utf-8")), 150)
        archive = self.fixture.archive()
        tar_names = [entry.name for entry in _read_entries(archive)]
        self.assertFalse(
            any(LONG_FORMAL_BASENAME in name for name in tar_names)
        )

        for opener in (open_stage_c_handoff, open_stage_c_handoff_b):
            with opener(archive) as held:
                logical = (
                    held.logical_root
                    / "formal"
                    / "state"
                    / LONG_FORMAL_BASENAME
                )
                self.assertEqual(
                    json.loads(logical.read_bytes())["record_type"],
                    "run_artifact",
                )
                self.assertEqual(stat.S_IMODE(logical.stat().st_mode), 0o600)
                rows = held.manifest["logical_files"]
                self.assertIn(
                    f"formal/state/{LONG_FORMAL_BASENAME}",
                    {row["path"] for row in rows},
                )

    def test_raw_case_facts_are_preserved_by_both_handoff_readers(self) -> None:
        raw_name = (
            "run--"
            + hashlib.sha256(b"task60-max-witness").hexdigest()
            + "--artifact--"
            + hashlib.sha256(b"raw-case-facts-v1").hexdigest()
            + ".json"
        )
        expected = canonical_bytes(raw_case_facts_v2.maximum_witness())
        _write(self.fixture.state_root / raw_name, expected)
        archive = self.fixture.archive("raw-case-facts")

        for opener in (open_stage_c_handoff, open_stage_c_handoff_b):
            with opener(archive) as held:
                materialized = held.logical_root / "formal" / "state" / raw_name
                self.assertEqual(materialized.read_bytes(), expected)
                self.assertIn(
                    f"formal/state/{raw_name}",
                    {row["path"] for row in held.manifest["logical_files"]},
                )

    def test_duplicate_escape_absolute_pax_links_and_special_are_rejected(self) -> None:
        archive = self.fixture.archive()

        def duplicate(entries: list[_Entry]) -> None:
            selected = next(entry for entry in entries if entry.typeflag == b"0")
            entries.append(copy.deepcopy(selected))

        duplicate_archive = _mutated_archive(
            self.fixture,
            archive,
            "duplicate",
            duplicate,
        )
        self.assert_rejected_by_both(
            duplicate_archive,
            "archive_entry_duplicate",
        )

        for label, unsafe_name in (
            ("escape", "../escape"),
            ("absolute", "/absolute"),
        ):
            def add_path(
                entries: list[_Entry],
                name: str = unsafe_name,
            ) -> None:
                entries.append(
                    _Entry(
                        data=b"unsafe",
                        linkname="",
                        mode=0o644,
                        name=name,
                        typeflag=b"0",
                    )
                )

            changed = _mutated_archive(
                self.fixture,
                archive,
                label,
                add_path,
            )
            self.assert_rejected_by_both(changed, "archive_path_invalid")

        def add_pax(entries: list[_Entry]) -> None:
            entries.append(
                _Entry(
                    data=b"pax",
                    linkname="",
                    mode=0o644,
                    name="p" * 180,
                    typeflag=b"0",
                )
            )

        pax = _mutated_archive(
            self.fixture,
            archive,
            "pax",
            add_pax,
            archive_format=tarfile.PAX_FORMAT,
        )
        self.assert_rejected_by_both(pax, "archive_entry_type_forbidden")

        for label, typeflag, linkname in (
            ("symlink", b"2", "target"),
            ("hardlink", b"1", "target"),
            ("character", b"3", ""),
            ("block", b"4", ""),
            ("fifo", b"6", ""),
        ):
            def add_forbidden(
                entries: list[_Entry],
                selected_type: bytes = typeflag,
                selected_link: str = linkname,
            ) -> None:
                entries.append(
                    _Entry(
                        data=b"",
                        linkname=selected_link,
                        mode=0o644,
                        name=(
                            "ghb-calibration-v2-g10-stage-c-handoff/"
                            f"forbidden-{label}"
                        ),
                        typeflag=selected_type,
                    )
                )

            changed = _mutated_archive(
                self.fixture,
                archive,
                label,
                add_forbidden,
            )
            self.assert_rejected_by_both(
                changed,
                "archive_entry_type_forbidden",
            )

    def test_exact_gzip_archive_modes_and_headers_are_enforced(self) -> None:
        archive = self.fixture.archive()
        wrong_name = self.fixture.root / "wrong-name.tar.gz"
        wrong_name.write_bytes(archive.read_bytes())
        self.assert_rejected_by_both(wrong_name, "archive_name_invalid")

        wrong_gzip = self.fixture.root / "wrong-gzip" / ARCHIVE_NAME
        wrong_gzip.parent.mkdir()
        raw = bytearray(archive.read_bytes())
        raw[9] = 3
        wrong_gzip.write_bytes(raw)
        self.assert_rejected_by_both(wrong_gzip, "gzip_header_invalid")

        def wrong_mode(entries: list[_Entry]) -> None:
            selected = next(entry for entry in entries if entry.typeflag == b"0")
            selected.mode = 0o600

        changed = _mutated_archive(
            self.fixture,
            archive,
            "wrong-archive-mode",
            wrong_mode,
        )
        self.assert_rejected_by_both(changed, "archive_mode_invalid")

        def wrong_uid(entries: list[_Entry]) -> None:
            entries[0].uid = 1

        changed = _mutated_archive(
            self.fixture,
            archive,
            "wrong-header",
            wrong_uid,
        )
        self.assert_rejected_by_both(changed, "ustar_header_invalid")

    def test_logical_duplicate_escape_missing_object_digest_and_mode_rejected(
        self,
    ) -> None:
        archive = self.fixture.archive()

        def duplicate_logical(entries: list[_Entry]) -> None:
            manifest = _manifest_entry(entries)
            value = json.loads(manifest.data)
            value["logical_files"].append(copy.deepcopy(value["logical_files"][0]))
            manifest.data = canonical_bytes(value)

        changed = _mutated_archive(
            self.fixture,
            archive,
            "logical-duplicate",
            duplicate_logical,
        )
        self.assert_rejected_by_both(changed, "logical_path_duplicate")

        for label, path in (
            ("logical-escape", "formal/state/../escape"),
            ("logical-absolute", "/formal/state/absolute"),
        ):
            def unsafe_logical(
                entries: list[_Entry],
                selected_path: str = path,
            ) -> None:
                manifest = _manifest_entry(entries)
                value = json.loads(manifest.data)
                value["logical_files"][0]["path"] = selected_path
                manifest.data = canonical_bytes(value)

            changed = _mutated_archive(
                self.fixture,
                archive,
                label,
                unsafe_logical,
            )
            self.assert_rejected_by_both(changed, "logical_path_invalid")

        def missing_object(entries: list[_Entry]) -> None:
            selected = next(
                entry
                for entry in entries
                if OBJECT_PATH.fullmatch(entry.name) is not None
            )
            entries.remove(selected)

        changed = _mutated_archive(
            self.fixture,
            archive,
            "missing-object",
            missing_object,
        )
        self.assert_rejected_by_both(changed, "object_missing")

        def mismatched_object(entries: list[_Entry]) -> None:
            selected = next(
                entry
                for entry in entries
                if OBJECT_PATH.fullmatch(entry.name) is not None
            )
            selected.data += b"drift"

        changed = _mutated_archive(
            self.fixture,
            archive,
            "object-mismatch",
            mismatched_object,
        )
        self.assert_rejected_by_both(changed, "object_digest_mismatch")

        def wrong_logical_mode(entries: list[_Entry]) -> None:
            manifest = _manifest_entry(entries)
            value = json.loads(manifest.data)
            value["logical_files"][0]["logical_mode"] = "0777"
            manifest.data = canonical_bytes(value)

        changed = _mutated_archive(
            self.fixture,
            archive,
            "logical-mode",
            wrong_logical_mode,
        )
        self.assert_rejected_by_both(changed, "logical_mode_invalid")

    def test_reader_rejects_multiple_semantic_binding_candidates(
        self,
    ) -> None:
        archive = self.fixture.archive()

        def second_generation_index(entries: list[_Entry]) -> None:
            _add_logical_file(
                entries,
                "formal/state/generation--"
                + ("f" * 64)
                + "--index.json",
                canonical_bytes(
                    {
                        "generation": GENERATION,
                        "record_type": "generation_index",
                    }
                ),
            )

        evidence_path = (
            "formal/evidence/authoritative/evidence-manifest.json"
        )

        def second_evidence_manifest(entries: list[_Entry]) -> None:
            _add_logical_file(
                entries,
                "formal/evidence/secondary/evidence-manifest.json",
                _object_entry_for_logical(
                    entries,
                    evidence_path,
                ).data,
            )

        for label, mutation in (
            ("second-generation-index", second_generation_index),
            ("second-evidence-manifest", second_evidence_manifest),
        ):
            changed = _mutated_archive(
                self.fixture,
                archive,
                label,
                mutation,
            )
            self.assert_rejected_by_both(
                changed,
                "handoff_manifest_invalid",
            )

    def test_changed_state_report_runtime_evidence_and_result_bytes_rejected(
        self,
    ) -> None:
        archive = self.fixture.archive()
        logical_paths = (
            f"formal/state/{LONG_FORMAL_BASENAME}",
            "formal/report/phase1a-hardening-report.json",
            "formal/runtime-bundle/objects/runtime.bin",
            "formal/evidence/authoritative/verifier-final.log",
            "results/pre-i2-global-m0-result.json",
        )
        for ordinal, logical_path in enumerate(logical_paths):
            def drift(
                entries: list[_Entry],
                path: str = logical_path,
            ) -> None:
                _object_entry_for_logical(entries, path).data += b"changed"

            changed = _mutated_archive(
                self.fixture,
                archive,
                f"byte-drift-{ordinal}",
                drift,
            )
            self.assert_rejected_by_both(
                changed,
                "object_digest_mismatch",
            )

    def test_source_bundle_materializes_offline_exact_checkout(self) -> None:
        archive = self.fixture.archive()
        self.fixture.remove_source_repository()

        for opener in (open_stage_c_handoff, open_stage_c_handoff_b):
            with opener(archive) as held:
                self.assertEqual(
                    (held.source_checkout / "benchmark" / "tracked.txt").read_bytes(),
                    b"bound benchmark bytes\n",
                )
                self.assertEqual(
                    stat.S_IMODE(
                        (held.source_checkout / "runner.sh").stat().st_mode
                    ),
                    0o755,
                )
                self.assertEqual(
                    _git("rev-parse", "HEAD", cwd=held.source_checkout),
                    self.fixture.head_commit,
                )

    def test_source_reconstruction_normalizes_modes_under_restrictive_umask(
        self,
    ) -> None:
        archive = self.fixture.archive()
        self.fixture.remove_source_repository()

        original_umask = os.umask(0o077)
        try:
            for opener in (open_stage_c_handoff, open_stage_c_handoff_b):
                with self.subTest(opener=opener.__module__):
                    with opener(archive) as held:
                        self.assertEqual(
                            stat.S_IMODE(
                                (
                                    held.source_checkout
                                    / "benchmark"
                                    / "tracked.txt"
                                ).stat().st_mode
                            ),
                            0o644,
                        )
                        self.assertEqual(
                            stat.S_IMODE(
                                (
                                    held.source_checkout
                                    / "runner.sh"
                                ).stat().st_mode
                            ),
                            0o755,
                        )
        finally:
            os.umask(original_umask)

    def test_source_reconstruction_is_invariant_to_caller_repository(
        self,
    ) -> None:
        archive = self.fixture.archive()
        non_repository = self.fixture.root / "caller-non-repository"
        sha1_repository = self.fixture.root / "caller-sha1"
        sha256_repository = self.fixture.root / "caller-sha256"
        for path in (
            non_repository,
            sha1_repository,
            sha256_repository,
        ):
            path.mkdir()
        _git("init", "-q", cwd=sha1_repository)
        _git(
            "init",
            "-q",
            "--object-format=sha256",
            cwd=sha256_repository,
        )

        original_cwd = Path.cwd()
        try:
            for opener in (
                open_stage_c_handoff,
                open_stage_c_handoff_b,
            ):
                observed: list[
                    tuple[str, str, tuple[tuple[str, str], ...]]
                ] = []
                for caller in (
                    non_repository,
                    sha1_repository,
                    sha256_repository,
                ):
                    with self.subTest(
                        opener=opener.__module__,
                        caller=caller.name,
                    ):
                        os.chdir(caller)
                        with opener(archive) as held:
                            observed.append(
                                (
                                    held.archive_digest,
                                    held.manifest_digest,
                                    tuple(
                                        sorted(
                                            held.review_digests.items()
                                        )
                                    ),
                                )
                            )
                self.assertEqual(
                    observed,
                    [observed[0]] * 3,
                )
        finally:
            os.chdir(original_cwd)

    def test_source_inventory_object_blob_and_mode_mismatch_are_rejected(
        self,
    ) -> None:
        archive = self.fixture.archive()
        mutations: tuple[tuple[str, str, object], ...] = (
            (
                "source-inventory",
                "source_git_inventory_mismatch",
                lambda value: value["tracked_paths"].pop(0),
            ),
            (
                "source-object",
                "source_git_object_missing",
                lambda value: value["required_commits"].append("f" * 40),
            ),
            (
                "source-blob",
                "source_git_blob_mismatch",
                lambda value: value["tracked_paths"][0].__setitem__(
                    "blob_id",
                    "e" * 40,
                ),
            ),
            (
                "source-mode",
                "source_git_mode_mismatch",
                lambda value: value["tracked_paths"][0].__setitem__(
                    "mode",
                    (
                        "100755"
                        if value["tracked_paths"][0]["mode"] == "100644"
                        else "100644"
                    ),
                ),
            ),
        )
        logical_path = "source/source-manifest.json"
        for label, code, mutate in mutations:
            def replace_source_manifest(
                entries: list[_Entry],
                mutation: object = mutate,
            ) -> None:
                original = json.loads(
                    _object_entry_for_logical(entries, logical_path).data
                )
                mutation(original)  # type: ignore[operator]
                _replace_logical_bytes(
                    entries,
                    logical_path,
                    canonical_bytes(original),
                )

            changed = _mutated_archive(
                self.fixture,
                archive,
                label,
                replace_source_manifest,
            )
            self.assert_rejected_by_both(changed, code)

    def test_archive_reader_rejects_symlinked_parent_directory(self) -> None:
        archive = self.fixture.archive("real-archive")
        alias = self.fixture.root / "archive-alias"
        alias.symlink_to(archive.parent, target_is_directory=True)
        self.assert_rejected_by_both(
            alias / ARCHIVE_NAME,
            "archive_unavailable",
        )

    def test_archive_reader_rejects_lexically_rewritten_host_path(
        self,
    ) -> None:
        archive = self.fixture.archive("canonical-archive")
        symlink_target = self.fixture.root / "elsewhere" / "nested"
        symlink_target.mkdir(parents=True)
        alias = self.fixture.root / "lexical-alias"
        alias.symlink_to(symlink_target, target_is_directory=True)
        declared = (
            os.fspath(alias)
            + "/../canonical-archive/"
            + ARCHIVE_NAME
        )
        self.assertFalse(Path(declared).exists())
        self.assertEqual(
            Path(os.path.abspath(declared)),
            archive,
        )
        self.assert_rejected_by_both(
            declared,  # type: ignore[arg-type]
            "archive_unavailable",
        )

    def test_relative_archive_walk_holds_caller_cwd_anchor(self) -> None:
        archive = self.fixture.archive("relative-archive")
        displaced_cwd = self.fixture.root / "displaced-cwd"
        displaced_cwd.mkdir()
        original_cwd = Path.cwd()

        try:
            for module, opener in (
                (handoff_a, open_stage_c_handoff),
                (handoff_b, open_stage_c_handoff_b),
            ):
                with self.subTest(opener=opener.__module__):
                    os.chdir(self.fixture.root)
                    real_open = module.os.open
                    anchored = False

                    def moving_open(
                        path: object,
                        flags: int,
                        mode: int = 0o777,
                        *,
                        dir_fd: int | None = None,
                    ) -> int:
                        nonlocal anchored
                        descriptor = real_open(
                            path,
                            flags,
                            mode,
                            dir_fd=dir_fd,
                        )
                        if (
                            not anchored
                            and path == "."
                            and dir_fd is None
                            and flags
                            & getattr(os, "O_DIRECTORY", 0)
                        ):
                            os.chdir(displaced_cwd)
                            anchored = True
                        return descriptor

                    with mock.patch.object(
                        module.os,
                        "open",
                        moving_open,
                    ):
                        with opener(
                            Path("relative-archive") / ARCHIVE_NAME
                        ) as held:
                            self.assertEqual(
                                held.archive_digest,
                                _sha256(archive.read_bytes()),
                            )
                    self.assertTrue(anchored)
        finally:
            os.chdir(original_cwd)

    def test_writer_rejects_nested_parent_replacement_during_inventory(
        self,
    ) -> None:
        nested = self.fixture.state_root / "nested"
        _write(nested / "bound.json", b'{"bound":true}\n')
        parked = self.fixture.root / "parked-nested"
        replacement = self.fixture.root / "replacement-nested"
        _write(replacement / "attacker.json", b'{"attacker":true}\n')
        real_open = handoff_a.os.open
        swapped = False

        def racing_open(
            path: object,
            flags: int,
            mode: int = 0o777,
            *,
            dir_fd: int | None = None,
        ) -> int:
            nonlocal swapped
            if not swapped and path == "nested" and dir_fd is not None:
                nested.rename(parked)
                replacement.rename(nested)
                swapped = True
            return real_open(path, flags, mode, dir_fd=dir_fd)

        try:
            with mock.patch.object(handoff_a.os, "open", racing_open):
                with self.assertRaises(StageCHandoffError) as raised:
                    build_stage_c_handoff(
                        self.fixture.inputs,
                        self.fixture.root / "parent-race" / ARCHIVE_NAME,
                    )
            self.assertTrue(swapped)
            self.assertEqual(raised.exception.code, "input_unsafe")
        finally:
            if swapped:
                shutil.rmtree(nested)
                parked.rename(nested)

    def test_writer_rejects_input_mutation_during_descriptor_read(self) -> None:
        target = self.fixture.review_profile
        original = target.read_bytes()
        replacement = original.replace(b"global-m0-review-v1", b"global-m0-review-x1")
        self.assertEqual(len(replacement), len(original))
        parked = self.fixture.root / "parked-review-profile.json"
        incoming = self.fixture.root / "incoming-review-profile.json"
        _write(incoming, replacement, 0o644)
        target_identity = (target.stat().st_dev, target.stat().st_ino)
        real_read = handoff_a.os.read
        changed = False

        def racing_read(descriptor: int, count: int) -> bytes:
            nonlocal changed
            raw = real_read(descriptor, count)
            metadata = os.fstat(descriptor)
            if (
                not changed
                and (metadata.st_dev, metadata.st_ino) == target_identity
            ):
                target.rename(parked)
                incoming.rename(target)
                changed = True
            return raw

        try:
            with mock.patch.object(handoff_a.os, "read", racing_read):
                with self.assertRaises(StageCHandoffError) as raised:
                    build_stage_c_handoff(
                        self.fixture.inputs,
                        self.fixture.root / "read-race" / ARCHIVE_NAME,
                    )
            self.assertTrue(changed)
            self.assertEqual(raised.exception.code, "input_unsafe")
        finally:
            if changed:
                target.unlink()
                parked.rename(target)

    def test_writer_holds_earlier_leaf_until_all_subtrees_are_scanned(
        self,
    ) -> None:
        target = self.fixture.state_root / LONG_FORMAL_BASENAME
        original = target.read_bytes()
        replacement = original.replace(
            b"phase1a-0001",
            b"phase1a-9999",
        )
        self.assertEqual(len(replacement), len(original))
        target_times = target.stat()
        evidence_identity = (
            self.fixture.evidence_root.stat().st_dev,
            self.fixture.evidence_root.stat().st_ino,
        )
        real_listdir = handoff_a.os.listdir
        changed = False

        def racing_listdir(path: object) -> list[str]:
            nonlocal changed
            names = real_listdir(path)
            if isinstance(path, int):
                metadata = os.fstat(path)
                if (
                    not changed
                    and (metadata.st_dev, metadata.st_ino)
                    == evidence_identity
                ):
                    target.write_bytes(replacement)
                    os.utime(
                        target,
                        ns=(
                            target_times.st_atime_ns,
                            target_times.st_mtime_ns + 1_000_000_000,
                        ),
                    )
                    changed = True
            return names

        try:
            with mock.patch.object(
                handoff_a.os,
                "listdir",
                racing_listdir,
            ):
                with self.assertRaises(StageCHandoffError) as raised:
                    build_stage_c_handoff(
                        self.fixture.inputs,
                        self.fixture.root
                        / "cross-subtree-race"
                        / ARCHIVE_NAME,
                    )
            self.assertTrue(changed)
            self.assertEqual(raised.exception.code, "input_unsafe")
        finally:
            target.write_bytes(original)
            os.utime(
                target,
                ns=(
                    target_times.st_atime_ns,
                    target_times.st_mtime_ns,
                ),
            )
            target.chmod(0o600)

    def test_archive_reader_rejects_mutation_during_descriptor_read(self) -> None:
        archive = self.fixture.archive()
        original = archive.read_bytes()
        replacement = bytearray(original)
        replacement[-1] ^= 1
        archive_identity = (archive.stat().st_dev, archive.stat().st_ino)

        for module, opener, error_type in (
            (handoff_a, open_stage_c_handoff, StageCHandoffError),
            (handoff_b, open_stage_c_handoff_b, StageCHandoffBError),
        ):
            with self.subTest(opener=opener.__module__):
                parked = self.fixture.root / "parked-archive.tar.gz"
                incoming = self.fixture.root / "incoming-archive.tar.gz"
                incoming.write_bytes(replacement)
                target_identity = (archive.stat().st_dev, archive.stat().st_ino)
                self.assertEqual(target_identity, archive_identity)
                real_read = module.os.read
                changed = False
                held = None

                def racing_read(descriptor: int, count: int) -> bytes:
                    nonlocal changed
                    raw = real_read(descriptor, count)
                    metadata = os.fstat(descriptor)
                    if (
                        not changed
                        and (metadata.st_dev, metadata.st_ino)
                        == target_identity
                    ):
                        archive.rename(parked)
                        incoming.rename(archive)
                        changed = True
                    return raw

                try:
                    with mock.patch.object(module.os, "read", racing_read):
                        with self.assertRaises(error_type) as raised:
                            held = opener(archive)
                    self.assertTrue(changed)
                    self.assertEqual(
                        raised.exception.code,
                        "archive_unavailable",
                    )
                finally:
                    if held is not None:
                        held.close()
                    if changed:
                        archive.unlink()
                        parked.rename(archive)
                    else:
                        incoming.unlink()

    def test_materialization_rejects_root_and_nested_create_open_replacement(
        self,
    ) -> None:
        archive = self.fixture.archive()

        for directory_name in ("logical", "formal"):
            for module, opener, error_type in (
                (
                    handoff_a,
                    open_stage_c_handoff,
                    StageCHandoffError,
                ),
                (
                    handoff_b,
                    open_stage_c_handoff_b,
                    StageCHandoffBError,
                ),
            ):
                with self.subTest(
                    directory=directory_name,
                    opener=opener.__module__,
                ):
                    real_open = module.os.open
                    swapped = False
                    held = None

                    def racing_open(
                        path: object,
                        flags: int,
                        mode: int = 0o777,
                        *,
                        dir_fd: int | None = None,
                    ) -> int:
                        nonlocal swapped
                        if (
                            not swapped
                            and path == directory_name
                            and dir_fd is not None
                            and flags
                            & getattr(os, "O_DIRECTORY", 0)
                        ):
                            parent = Path(
                                os.readlink(
                                    f"/proc/self/fd/{dir_fd}"
                                )
                            )
                            created = parent / directory_name
                            parked = parent / (
                                "parked-" + directory_name
                            )
                            created.rename(parked)
                            created.mkdir()
                            (created / "unexpected.bin").write_bytes(
                                b"unexpected"
                            )
                            swapped = True
                        return real_open(
                            path,
                            flags,
                            mode,
                            dir_fd=dir_fd,
                        )

                    try:
                        with mock.patch.object(
                            module.os,
                            "open",
                            racing_open,
                        ):
                            with self.assertRaises(
                                error_type
                            ) as raised:
                                held = opener(archive)
                        self.assertTrue(swapped)
                        self.assertEqual(
                            raised.exception.code,
                            "materialization_drift",
                        )
                    finally:
                        if held is not None:
                            held.close()

    def test_materialization_rejects_extra_entry_during_leaf_write(
        self,
    ) -> None:
        archive = self.fixture.archive()

        for module, opener, error_type in (
            (handoff_a, open_stage_c_handoff, StageCHandoffError),
            (handoff_b, open_stage_c_handoff_b, StageCHandoffBError),
        ):
            with self.subTest(opener=opener.__module__):
                real_write = module.os.write
                injected = False
                held = None

                def racing_write(
                    descriptor: int,
                    raw: object,
                ) -> int:
                    nonlocal injected
                    written = real_write(descriptor, raw)
                    if not injected:
                        materialized = Path(
                            os.readlink(
                                f"/proc/self/fd/{descriptor}"
                            )
                        )
                        logical = next(
                            (
                                candidate
                                for candidate in (
                                    materialized,
                                    *materialized.parents,
                                )
                                if candidate.name == "logical"
                            ),
                            None,
                        )
                        if logical is not None:
                            (logical / "unexpected.bin").write_bytes(
                                b"unexpected"
                            )
                            injected = True
                    return written

                try:
                    with mock.patch.object(
                        module.os,
                        "write",
                        racing_write,
                    ):
                        with self.assertRaises(
                            error_type
                        ) as raised:
                            held = opener(archive)
                    self.assertTrue(injected)
                    self.assertEqual(
                        raised.exception.code,
                        "materialization_drift",
                    )
                finally:
                    if held is not None:
                        held.close()

    def test_materialization_rejects_inventory_window_drift(
        self,
    ) -> None:
        archive = self.fixture.archive()

        for module, opener, error_type in (
            (handoff_a, open_stage_c_handoff, StageCHandoffError),
            (handoff_b, open_stage_c_handoff_b, StageCHandoffBError),
        ):
            with self.subTest(opener=opener.__module__):
                real_listdir = module.os.listdir
                injected = False
                held = None

                def racing_listdir(path: object) -> list[str]:
                    nonlocal injected
                    names = real_listdir(path)
                    if not injected and isinstance(path, int):
                        directory = Path(
                            os.readlink(f"/proc/self/fd/{path}")
                        )
                        if directory.name == "logical":
                            (
                                directory
                                / "late-unexpected.bin"
                            ).write_bytes(b"unexpected")
                            injected = True
                    return names

                try:
                    with mock.patch.object(
                        module.os,
                        "listdir",
                        racing_listdir,
                    ):
                        with self.assertRaises(
                            error_type
                        ) as raised:
                            held = opener(archive)
                    self.assertTrue(injected)
                    self.assertEqual(
                        raised.exception.code,
                        "materialization_drift",
                    )
                finally:
                    if held is not None:
                        held.close()

    def test_inflate_rejects_before_allocating_beyond_closed_bound(
        self,
    ) -> None:
        limit = 4096
        compressed = _gzip(b"x" * (limit * 16))
        real_factory = handoff_a.zlib.decompressobj

        for module, function, limit_name, error_type in (
            (
                handoff_a,
                handoff_a._inflate,
                "_MAX_ARCHIVE_BYTES",
                StageCHandoffError,
            ),
            (
                handoff_b,
                handoff_b._gunzip,
                "_LIMIT",
                StageCHandoffBError,
            ),
        ):
            with self.subTest(module=module.__name__):
                produced: list[int] = []

                class TrackingDecoder:
                    def __init__(self, *args: object) -> None:
                        self._decoder = real_factory(*args)

                    def decompress(self, *args: object) -> bytes:
                        raw = self._decoder.decompress(*args)
                        produced.append(len(raw))
                        return raw

                    def flush(self, *args: object) -> bytes:
                        raw = self._decoder.flush(*args)
                        produced.append(len(raw))
                        return raw

                    def __getattr__(self, name: str) -> object:
                        return getattr(self._decoder, name)

                with (
                    mock.patch.object(module, limit_name, limit),
                    mock.patch.object(
                        module.zlib,
                        "decompressobj",
                        TrackingDecoder,
                    ),
                ):
                    with self.assertRaises(error_type) as raised:
                        function(compressed)
                self.assertEqual(
                    raised.exception.code,
                    "archive_size_invalid",
                )
                self.assertLessEqual(sum(produced), limit + 1)


if __name__ == "__main__":
    unittest.main()
