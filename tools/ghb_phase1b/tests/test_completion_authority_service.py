from __future__ import annotations

import hashlib
import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from tools.ghb_phase1b.completion_authority_service import (
    AuthorityProtocolError,
    CompletionAuthorityLedger,
    CompletionAuthorityServer,
)
from tools.ghb_phase1b.generation_termination import ExternalCompletionAuthority
import tools.ghb_phase1b.generation_termination as generation_termination


class CompletionAuthorityLedgerTests(unittest.TestCase):
    def test_prepare_is_idempotent_but_binding_is_single_use(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            binding = b'{"generation":"g","nonce":"n"}'
            first = ledger.prepare(binding)
            self.assertEqual(first, ledger.prepare(binding))
            second = ledger.prepare(b'{"generation":"g","nonce":"other"}')
            self.assertNotEqual(first, second)

    def test_commit_is_idempotent_and_rejects_different_payload(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            token = ledger.prepare(b"binding")
            payload = b"completion"
            signature = ledger.commit(token, payload)
            self.assertEqual(signature, ledger.commit(token, payload))
            with self.assertRaises(AuthorityProtocolError):
                ledger.commit(token, b"different")
            ledger.verify(payload, signature)

    def test_abort_survives_reload_and_prevents_commit(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            token = ledger.prepare(b"binding")
            ledger.abort(token, b"runner failed")
            restarted = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            with self.assertRaises(AuthorityProtocolError):
                restarted.commit(token, b"completion")

    def test_ledger_is_append_only_jsonl_with_integrity_digest(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            ledger_path = Path(raw) / "ledger.jsonl"
            ledger = CompletionAuthorityLedger(ledger_path, secret=b"authority-test-secret")
            token = ledger.prepare(b"binding")
            ledger.commit(token, b"completion")
            lines = ledger_path.read_text(encoding="utf-8").splitlines()
            self.assertGreaterEqual(len(lines), 2)
            self.assertTrue(all('"record_digest"' in line for line in lines))
            self.assertEqual(ledger.authority_id, "ghb-completion-authority-v1")
            self.assertEqual(ledger.algorithm, "external-hmac-sha256-v1")

    def test_socket_server_exposes_prepare_commit_and_abort_protocol(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            socket_path = root / "authority.sock"
            ledger = CompletionAuthorityLedger(root / "ledger.jsonl", secret=b"authority-test-secret")
            server = CompletionAuthorityServer(socket_path, ledger)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                deadline = time.monotonic() + 1
                while not socket_path.exists() and time.monotonic() < deadline:
                    time.sleep(0.01)
                # The client-side production check is intentionally bypassed
                # only in this protocol unit test; peer-UID rejection is
                # covered separately by the server's boundary test.
                with mock.patch.object(server, "_validate_peer"), mock.patch.object(
                    generation_termination,
                    "_validate_external_authority_socket",
                    return_value=socket_path,
                ), mock.patch.object(
                    generation_termination,
                    "_validate_connected_peer",
                ):
                    client = ExternalCompletionAuthority(socket_path)
                    client._request("probe")
                    token = client.prepare(b"binding")
                    signature = client.commit(token, b"completion")
                    client.verify(b"completion", signature)
                    self.assertTrue(signature)
            finally:
                server.shutdown()
                thread.join(timeout=2)


if __name__ == "__main__":
    unittest.main()
