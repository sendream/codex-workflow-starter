from __future__ import annotations

import math
import sys
import tempfile
import unittest
from pathlib import Path


RUNNER_ROOT = Path(__file__).resolve().parents[1] / "runner"
sys.path.insert(0, str(RUNNER_ROOT))

from calibration.contract_io import (  # noqa: E402
    ContractError,
    canonical_bytes,
    digest_file,
    digest_value,
    load_object,
    write_once_json,
)


class ContractIoTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.root = Path(self.temporary_directory.name)

    def test_canonical_bytes_are_stable_and_reject_non_json_numbers(self) -> None:
        self.assertEqual(canonical_bytes({"b": 2, "a": 1}), b'{"a":1,"b":2}\n')
        self.assertEqual(
            digest_value({"b": 2, "a": 1}),
            digest_value({"a": 1, "b": 2}),
        )
        for value in (math.nan, math.inf, -math.inf):
            with self.subTest(value=value), self.assertRaises(ContractError):
                canonical_bytes({"value": value})

    def test_loader_rejects_duplicate_keys_symlinks_and_non_objects(self) -> None:
        path = self.root / "value.json"
        path.write_text('{"a":1,"a":2}', encoding="utf-8")
        with self.assertRaisesRegex(ContractError, "duplicate JSON key"):
            load_object(path, label="fixture")

        path.write_text('{"a":1}', encoding="utf-8")
        link = self.root / "link.json"
        link.symlink_to(path)
        with self.assertRaisesRegex(ContractError, "regular file"):
            load_object(link, label="fixture")

        path.write_text("[1,2,3]", encoding="utf-8")
        with self.assertRaisesRegex(ContractError, "JSON object"):
            load_object(path, label="fixture")

        with self.assertRaisesRegex(ContractError, "regular file"):
            load_object(self.root, label="fixture")

    def test_loader_rejects_non_standard_json_constants(self) -> None:
        path = self.root / "value.json"
        path.write_text('{"value":NaN}', encoding="utf-8")
        with self.assertRaisesRegex(ContractError, "JSON constant"):
            load_object(path, label="fixture")

    def test_digest_file_hashes_exact_file_bytes_and_rejects_symlinks(self) -> None:
        path = self.root / "value.bin"
        path.write_bytes(b"payload\n")
        self.assertEqual(
            digest_file(path),
            "sha256:d4e4877bac978b7952f0d544fc52ebff5411d351d129f1f056fa43f11da9af2b",
        )

        link = self.root / "value-link.bin"
        link.symlink_to(path)
        with self.assertRaisesRegex(ContractError, "regular file"):
            digest_file(link)

    def test_write_once_is_atomic_idempotent_and_refuses_mismatch(self) -> None:
        target = self.root / "nested" / "result.json"
        write_once_json(target, {"value": 1})
        self.assertEqual(target.read_bytes(), b'{"value":1}\n')
        write_once_json(target, {"value": 1})
        with self.assertRaisesRegex(ContractError, "different content"):
            write_once_json(target, {"value": 2})
        self.assertEqual(target.read_bytes(), b'{"value":1}\n')
        self.assertEqual(list(target.parent.glob(f".{target.name}.*.tmp")), [])

    def test_write_once_rejects_existing_symlink_and_non_regular_target(self) -> None:
        source = self.root / "source.json"
        source.write_text('{"value":1}\n', encoding="utf-8")
        link = self.root / "result.json"
        link.symlink_to(source)
        with self.assertRaisesRegex(ContractError, "regular file"):
            write_once_json(link, {"value": 1})

        directory = self.root / "directory.json"
        directory.mkdir()
        with self.assertRaisesRegex(ContractError, "regular file"):
            write_once_json(directory, {"value": 1})


if __name__ == "__main__":
    unittest.main()
