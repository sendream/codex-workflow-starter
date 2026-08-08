from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.auth_metadata import (
    AUTH_CONTRACT_ID,
    AUTH_METADATA_RECORD_TYPE,
    AuthMetadataError,
    auth_metadata_digest,
    read_auth_metadata,
)


_BOUND_HOME_DIGEST = "sha256:" + "1" * 64
_ERROR_MESSAGE = "Codex auth metadata is invalid"


def _valid_auth() -> dict[str, object]:
    return {
        "OPENAI_API_KEY": None,
        "auth_mode": "chatgpt",
        "last_refresh": "2026-08-07T00:00:00Z",
        "tokens": {
            "access_token": "super-secret-access-token",
            "account_id": "secret-account-id",
            "id_token": "secret-id-token",
            "refresh_token": "refresh-secret-value",
        },
    }


class AuthMetadataTests(unittest.TestCase):
    def _read(self, home: Path, **overrides: str) -> dict[str, object]:
        arguments = {
            "provider_home_digest": _BOUND_HOME_DIGEST,
            "codex_home_digest": _BOUND_HOME_DIGEST,
        }
        arguments.update(overrides)
        return read_auth_metadata(home, **arguments)

    def _write_json(self, home: Path, value: object) -> None:
        (home / "auth.json").write_text(
            json.dumps(value, separators=(",", ":")), encoding="utf-8"
        )

    def _assert_invalid(self, home: Path, **overrides: str) -> None:
        with self.assertRaises(AuthMetadataError) as caught:
            self._read(home, **overrides)
        self.assertEqual(str(caught.exception), _ERROR_MESSAGE)

    def test_valid_chatgpt_auth_returns_only_secret_safe_projection(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            self._write_json(home, _valid_auth())

            result = self._read(home)

        self.assertEqual(
            result,
            {
                "record_type": "stage_d_codex_auth_metadata_v1",
                "auth_contract_id": "codex-cli-0.146.0-chatgpt",
                "auth_mode": "chatgpt",
                "auth_metadata_digest": (
                    "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87"
                ),
            },
        )
        serialized = json.dumps(result, sort_keys=True)
        for secret in (
            "super-secret-access-token",
            "refresh-secret-value",
            "secret-account-id",
            "secret-id-token",
            _BOUND_HOME_DIGEST,
        ):
            self.assertNotIn(secret, serialized)

    def test_public_constants_and_digest_match_the_frozen_contract(self) -> None:
        self.assertEqual(AUTH_METADATA_RECORD_TYPE, "stage_d_codex_auth_metadata_v1")
        self.assertEqual(AUTH_CONTRACT_ID, "codex-cli-0.146.0-chatgpt")
        self.assertEqual(
            auth_metadata_digest(
                {
                    "record_type": "stage_d_codex_auth_metadata_v1",
                    "auth_contract_id": "codex-cli-0.146.0-chatgpt",
                    "auth_mode": "chatgpt",
                }
            ),
            "sha256:244227d53636d5c64fd93a2799fa47c6e333b9fb08e43de61418fa7cb9277d87",
        )

    def test_duplicate_top_level_key_is_rejected_without_secret_disclosure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            (home / "auth.json").write_text(
                '{"OPENAI_API_KEY":null,"auth_mode":"chatgpt",'
                '"last_refresh":"one","last_refresh":"super-secret-access-token",'
                '"tokens":{"access_token":"a","account_id":"b",'
                '"id_token":"c","refresh_token":"d"}}',
                encoding="utf-8",
            )
            self._assert_invalid(home)

    def test_duplicate_token_key_is_rejected_without_secret_disclosure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            (home / "auth.json").write_text(
                '{"OPENAI_API_KEY":null,"auth_mode":"chatgpt","last_refresh":"now",'
                '"tokens":{"access_token":"a",'
                '"access_token":"super-secret-access-token","account_id":"b",'
                '"id_token":"c","refresh_token":"d"}}',
                encoding="utf-8",
            )
            self._assert_invalid(home)

    def test_json_numeric_limit_failure_uses_the_fixed_error(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            (home / "auth.json").write_text(
                '{"OPENAI_API_KEY":null,"auth_mode":"chatgpt","last_refresh":'
                + "9" * 5000
                + ',"tokens":{"access_token":"a","account_id":"b",'
                '"id_token":"c","refresh_token":"d"}}',
                encoding="utf-8",
            )
            self._assert_invalid(home)

    def test_auth_json_symlink_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            home = root / "home"
            home.mkdir()
            target = root / "secret-auth.json"
            target.write_text(json.dumps(_valid_auth()), encoding="utf-8")
            (home / "auth.json").symlink_to(target)
            self._assert_invalid(home)

    def test_non_regular_auth_json_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            (home / "auth.json").mkdir()
            self._assert_invalid(home)

    def test_auth_json_larger_than_one_mib_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            with (home / "auth.json").open("wb") as stream:
                stream.truncate(1_048_577)
            self._assert_invalid(home)

    def test_short_os_reads_still_consume_the_complete_auth_file(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            self._write_json(home, _valid_auth())
            real_read = os.read

            def short_read(fd: int, count: int) -> bytes:
                return real_read(fd, min(count, 7))

            with mock.patch("tools.ghb_phase1b.auth_metadata.os.read", side_effect=short_read):
                result = self._read(home)

        self.assertEqual(result["auth_mode"], "chatgpt")

    def test_premature_eof_cannot_hide_unread_trailing_bytes(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            valid_prefix = json.dumps(
                _valid_auth(), separators=(",", ":")
            ).encode("utf-8")
            (home / "auth.json").write_bytes(valid_prefix + b"trailing-data")
            real_read = os.read
            reads = 0

            def premature_eof(fd: int, count: int) -> bytes:
                nonlocal reads
                reads += 1
                if reads == 1:
                    return real_read(fd, min(count, len(valid_prefix)))
                return b""

            with mock.patch(
                "tools.ghb_phase1b.auth_metadata.os.read", side_effect=premature_eof
            ):
                self._assert_invalid(home)

    def test_missing_auth_json_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            self._assert_invalid(Path(raw))

    def test_missing_top_level_key_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            value = _valid_auth()
            del value["last_refresh"]
            self._write_json(home, value)
            self._assert_invalid(home)

    def test_unknown_top_level_key_is_rejected_without_secret_disclosure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            value = _valid_auth()
            value["super-secret-access-token"] = "present"
            self._write_json(home, value)
            self._assert_invalid(home)

    def test_missing_or_unknown_token_key_is_rejected(self) -> None:
        for mutation in ("missing", "unknown"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as raw:
                home = Path(raw)
                value = _valid_auth()
                tokens = value["tokens"]
                self.assertIsInstance(tokens, dict)
                if mutation == "missing":
                    del tokens["account_id"]
                else:
                    tokens["email"] = "secret@example.invalid"
                self._write_json(home, value)
                self._assert_invalid(home)

    def test_api_key_auth_mode_is_rejected_without_secret_disclosure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            value = _valid_auth()
            value["auth_mode"] = "api_key"
            value["OPENAI_API_KEY"] = "super-secret-access-token"
            self._write_json(home, value)
            self._assert_invalid(home)

    def test_unavailable_auth_mode_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            value = _valid_auth()
            value["auth_mode"] = "unavailable"
            self._write_json(home, value)
            self._assert_invalid(home)

    def test_mixed_api_key_and_tokens_are_rejected_without_secret_disclosure(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            value = _valid_auth()
            value["OPENAI_API_KEY"] = "super-secret-access-token"
            self._write_json(home, value)
            self._assert_invalid(home)

    def test_non_string_token_or_last_refresh_is_rejected(self) -> None:
        for field in ("access_token", "account_id", "id_token", "refresh_token"):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as raw:
                home = Path(raw)
                value = _valid_auth()
                tokens = value["tokens"]
                self.assertIsInstance(tokens, dict)
                tokens[field] = None
                self._write_json(home, value)
                self._assert_invalid(home)
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            value = _valid_auth()
            value["last_refresh"] = None
            self._write_json(home, value)
            self._assert_invalid(home)

    def test_home_digest_mismatch_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            self._write_json(home, _valid_auth())
            self._assert_invalid(home, codex_home_digest="sha256:" + "2" * 64)

    @unittest.skipUnless(hasattr(os, "link"), "hard links are unavailable")
    def test_multi_link_auth_json_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            home = Path(raw)
            self._write_json(home, _valid_auth())
            os.link(home / "auth.json", home / "auth-copy.json")
            self._assert_invalid(home)


if __name__ == "__main__":
    unittest.main()
