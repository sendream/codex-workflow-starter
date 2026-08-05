"""Small external completion-authority service and append-only ledger.

The live process talks to this component over a Unix socket.  The service is
intended to run under a distinct OS principal and owns the ledger directory;
the client never treats a JSON marker written by the candidate process as an
authority proof.  The implementation deliberately uses only the standard
library so the protocol can be exercised in a clean checkout.
"""

from __future__ import annotations

import base64
import argparse
import hashlib
import hmac
import json
import os
import re
import secrets
import socket
import stat
import threading
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Mapping


class AuthorityProtocolError(ValueError):
    """A request or append-only ledger transition is invalid."""


def _digest(value: bytes) -> str:
    return "sha256:" + hashlib.sha256(value).hexdigest()


def _canonical(value: Mapping[str, object]) -> bytes:
    return json.dumps(
        dict(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


_ATTESTATION_RECORD_TYPE = "stage-d-authority-attestation-v1"
_ATTESTATION_DOMAIN = b"ghb-stage-d-attestation-v1\0"
_ATTESTATION_BODY_FIELDS = frozenset(
    {
        "record_type", "schema_version", "authority_id", "algorithm", "key_id",
        "contract_digest", "evidence_body_digest", "source_digest", "runtime_commit",
    }
)
_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_ATTESTATION_TTL = timedelta(minutes=10)


def _utc_timestamp(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(microsecond=0).strftime("%Y-%m-%dT%H:%M:%SZ")


def _attestation_body(payload: bytes, *, key_id: str, authority_id: str, algorithm: str) -> dict[str, object]:
    if not isinstance(payload, bytes) or not payload or len(payload) > 64 * 1024:
        raise AuthorityProtocolError("attestation payload is invalid")
    try:
        value = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise AuthorityProtocolError("attestation payload is not canonical JSON") from error
    if not isinstance(value, Mapping) or set(value) != _ATTESTATION_BODY_FIELDS:
        raise AuthorityProtocolError("attestation payload fields are not closed")
    body = dict(value)
    if body["record_type"] != _ATTESTATION_RECORD_TYPE or body["schema_version"] != 1:
        raise AuthorityProtocolError("attestation payload identity is invalid")
    if body["authority_id"] != authority_id or body["algorithm"] != algorithm:
        raise AuthorityProtocolError("attestation payload authority identity drifted")
    if body["key_id"] != key_id:
        raise AuthorityProtocolError("attestation payload key identity drifted")
    for field in ("contract_digest", "evidence_body_digest", "source_digest"):
        if not isinstance(body[field], str) or _DIGEST.fullmatch(body[field]) is None:
            raise AuthorityProtocolError(f"attestation payload {field} is invalid")
    if not isinstance(body["runtime_commit"], str) or not re.fullmatch(r"[0-9a-f]{40}", body["runtime_commit"]):
        raise AuthorityProtocolError("attestation payload runtime commit is invalid")
    return body


class CompletionAuthorityLedger:
    """Crash-recoverable append-only reservation/commit ledger."""

    authority_id = "ghb-completion-authority-v1"
    algorithm = "external-hmac-sha256-v1"
    append_only = True

    def __init__(self, path: Path, *, secret: bytes) -> None:
        path = Path(path)
        if not path.is_absolute() or path.is_symlink():
            raise AuthorityProtocolError("ledger path must be an absolute non-symlink path")
        if not isinstance(secret, bytes) or len(secret) < 16:
            raise AuthorityProtocolError("authority secret is too short")
        self.path = path
        self._secret = secret
        self._lock = threading.RLock()
        self._last_digest: str | None = None
        self._reservations: dict[str, dict[str, object]] = {}
        self._attestation_challenges: dict[str, dict[str, str]] = {}
        self._ensure_parent()
        self._load()

    @property
    def key_id(self) -> str:
        return _digest(self._secret)

    @property
    def head_digest(self) -> str:
        """Return the current append-only ledger head (or a stable empty head)."""

        return self._last_digest or _digest(b"ghb-authority-ledger-empty-v1")

    def _ensure_parent(self) -> None:
        parent = self.path.parent
        parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        if parent.is_symlink() or not parent.is_dir():
            raise AuthorityProtocolError("ledger parent is unsafe")
        parent.chmod(0o700)
        info = parent.stat()
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise AuthorityProtocolError("ledger parent must be private and service-owned")

    def _load(self) -> None:
        if not self.path.exists():
            return
        if self.path.is_symlink() or not self.path.is_file():
            raise AuthorityProtocolError("ledger file is unsafe")
        previous: str | None = None
        with self.path.open("rb") as stream:
            for raw in stream:
                try:
                    event = json.loads(raw.decode("utf-8"))
                except (UnicodeDecodeError, json.JSONDecodeError) as error:
                    raise AuthorityProtocolError("ledger contains invalid JSON") from error
                if not isinstance(event, Mapping):
                    raise AuthorityProtocolError("ledger event is not an object")
                supplied = event.get("record_digest")
                body = dict(event)
                body.pop("record_digest", None)
                if supplied != _digest(_canonical(body)):
                    raise AuthorityProtocolError("ledger event digest is invalid")
                if event.get("previous_digest") != previous:
                    raise AuthorityProtocolError("ledger chain is broken")
                self._apply_event(event)
                previous = str(supplied)
        self._last_digest = previous

    def _apply_event(self, event: Mapping[str, object]) -> None:
        token_digest = event.get("reservation_token_digest")
        if not isinstance(token_digest, str):
            raise AuthorityProtocolError("ledger reservation token digest is invalid")
        state = self._reservations.setdefault(
            token_digest,
            {
                "binding_digest": event.get("binding_digest"),
                "state": "prepared",
                "payload_digest": None,
                "signature": None,
            },
        )
        if event.get("binding_digest") != state["binding_digest"]:
            raise AuthorityProtocolError("ledger binding drifted")
        event_type = event.get("event")
        if event_type == "prepare":
            if state["state"] != "prepared":
                raise AuthorityProtocolError("duplicate prepare after terminal transition")
        elif event_type == "commit":
            payload_digest = event.get("payload_digest")
            signature = event.get("signature")
            if not isinstance(payload_digest, str) or not isinstance(signature, str):
                raise AuthorityProtocolError("ledger commit is incomplete")
            if state["state"] == "committed":
                if state["payload_digest"] != payload_digest or state["signature"] != signature:
                    raise AuthorityProtocolError("ledger commit replay drifted")
            elif state["state"] == "prepared":
                state["state"] = "committed"
                state["payload_digest"] = payload_digest
                state["signature"] = signature
            else:
                raise AuthorityProtocolError("ledger commit follows abort")
        elif event_type == "abort":
            if state["state"] == "aborted":
                return
            if state["state"] != "prepared":
                raise AuthorityProtocolError("ledger abort follows commit")
            state["state"] = "aborted"
        else:
            raise AuthorityProtocolError("ledger event type is invalid")

    def _append(self, body: Mapping[str, object]) -> None:
        event = dict(body)
        event["previous_digest"] = self._last_digest
        event["record_digest"] = _digest(_canonical(event))
        payload = _canonical(event) + b"\n"
        flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND | os.O_CLOEXEC
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        fd = os.open(self.path, flags, 0o600)
        try:
            os.write(fd, payload)
            os.fsync(fd)
        finally:
            os.close(fd)
        self._last_digest = str(event["record_digest"])

    def _token(self, binding: bytes) -> str:
        return hmac.new(self._secret, b"reservation\0" + binding, hashlib.sha256).hexdigest()

    def prepare(self, binding: bytes) -> str:
        if not isinstance(binding, bytes) or not binding or len(binding) > 64 * 1024:
            raise AuthorityProtocolError("reservation binding is invalid")
        binding_digest = _digest(binding)
        token = self._token(binding)
        token_digest = _digest(token.encode("ascii"))
        with self._lock:
            state = self._reservations.get(token_digest)
            if state is not None:
                if state["binding_digest"] != binding_digest or state["state"] == "aborted":
                    raise AuthorityProtocolError("reservation binding is not reusable")
                return token
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "prepare",
                    "reservation_token_digest": token_digest,
                    "binding_digest": binding_digest,
                }
            )
            self._reservations[token_digest] = {
                "binding_digest": binding_digest,
                "state": "prepared",
                "payload_digest": None,
                "signature": None,
            }
            return token

    def commit(self, token: str, payload: bytes) -> str:
        if not isinstance(token, str) or not token or not isinstance(payload, bytes) or not payload:
            raise AuthorityProtocolError("commit input is invalid")
        token_digest = _digest(token.encode("ascii"))
        payload_digest = _digest(payload)
        with self._lock:
            state = self._reservations.get(token_digest)
            if state is None:
                raise AuthorityProtocolError("reservation is unknown")
            if state["state"] == "committed":
                if state["payload_digest"] != payload_digest:
                    raise AuthorityProtocolError("commit payload drifted")
                return str(state["signature"])
            if state["state"] != "prepared":
                raise AuthorityProtocolError("reservation is not committable")
            signature = hmac.new(self._secret, payload, hashlib.sha256).hexdigest()
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "commit",
                    "reservation_token_digest": token_digest,
                    "binding_digest": state["binding_digest"],
                    "payload_digest": payload_digest,
                    "signature": signature,
                }
            )
            state.update(state="committed", payload_digest=payload_digest, signature=signature)
            return signature

    def abort(self, token: str, reason: bytes) -> None:
        if not isinstance(token, str) or not token or not isinstance(reason, bytes) or not reason:
            raise AuthorityProtocolError("abort input is invalid")
        token_digest = _digest(token.encode("ascii"))
        with self._lock:
            state = self._reservations.get(token_digest)
            if state is None:
                raise AuthorityProtocolError("reservation is unknown")
            if state["state"] == "aborted":
                return
            if state["state"] != "prepared":
                raise AuthorityProtocolError("committed reservation cannot abort")
            self._append(
                {
                    "record_type": "ghb-authority-ledger-event-v1",
                    "event": "abort",
                    "reservation_token_digest": token_digest,
                    "binding_digest": state["binding_digest"],
                    "reason_digest": _digest(reason),
                }
            )
            state["state"] = "aborted"

    def sign(self, payload: bytes) -> str:
        if not isinstance(payload, bytes) or not payload:
            raise AuthorityProtocolError("sign input is invalid")
        return hmac.new(self._secret, payload, hashlib.sha256).hexdigest()

    def _attestation_key(self) -> bytes:
        return hmac.new(
            self._secret, b"ghb-stage-d-attestation-key-v1\0", hashlib.sha256
        ).digest()

    def _attestation_message(
        self,
        body: Mapping[str, object],
        *,
        challenge: str,
        issued_at_utc: str,
        expires_at_utc: str,
        ledger_head: str,
    ) -> bytes:
        return _ATTESTATION_DOMAIN + _canonical(
            {
                "body": dict(body),
                "challenge": challenge,
                "issued_at_utc": issued_at_utc,
                "expires_at_utc": expires_at_utc,
                "ledger_head": ledger_head,
            }
        )

    def issue_attestation_challenge(self) -> Mapping[str, str]:
        now = datetime.now(timezone.utc).replace(microsecond=0)
        challenge = secrets.token_hex(32)
        issued_at = _utc_timestamp(now)
        expires_at = _utc_timestamp(now + _ATTESTATION_TTL)
        with self._lock:
            self._attestation_challenges = {
                key: value
                for key, value in self._attestation_challenges.items()
                if datetime.strptime(value["expires_at_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) > now
            }
            if len(self._attestation_challenges) >= 64:
                oldest = next(iter(self._attestation_challenges))
                self._attestation_challenges.pop(oldest, None)
            ledger_head = self.head_digest
            self._attestation_challenges[challenge] = {
                "issued_at_utc": issued_at,
                "expires_at_utc": expires_at,
                "ledger_head": ledger_head,
            }
        return {
            "challenge": challenge,
            "issued_at_utc": issued_at,
            "expires_at_utc": expires_at,
            "ledger_head": ledger_head,
        }

    def attest(self, payload: bytes, *, challenge: str) -> Mapping[str, str]:
        if not isinstance(challenge, str) or not re.fullmatch(r"[0-9a-f]{64}", challenge):
            raise AuthorityProtocolError("attestation challenge is invalid")
        with self._lock:
            record = self._attestation_challenges.pop(challenge, None)
            if record is None:
                raise AuthorityProtocolError("attestation challenge is unknown or already used")
            now = datetime.now(timezone.utc)
            expires = datetime.strptime(record["expires_at_utc"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if now >= expires:
                raise AuthorityProtocolError("attestation challenge has expired")
            if record["ledger_head"] != self.head_digest:
                raise AuthorityProtocolError("attestation ledger advanced after challenge")
            body = _attestation_body(
                payload,
                key_id=self.key_id,
                authority_id=self.authority_id,
                algorithm=self.algorithm,
            )
            signature = hmac.new(
                self._attestation_key(),
                self._attestation_message(
                    body,
                    challenge=challenge,
                    issued_at_utc=record["issued_at_utc"],
                    expires_at_utc=record["expires_at_utc"],
                    ledger_head=record["ledger_head"],
                ),
                hashlib.sha256,
            ).hexdigest()
            return {
                "challenge": challenge,
                "issued_at_utc": record["issued_at_utc"],
                "expires_at_utc": record["expires_at_utc"],
                "ledger_head": record["ledger_head"],
                "signature": signature,
                "key_id": self.key_id,
            }

    def verify_attestation(
        self,
        payload: bytes,
        *,
        challenge: str,
        issued_at_utc: str,
        expires_at_utc: str,
        ledger_head: str,
        signature: str,
    ) -> None:
        if not isinstance(challenge, str) or not re.fullmatch(r"[0-9a-f]{64}", challenge):
            raise AuthorityProtocolError("attestation challenge is invalid")
        if not isinstance(issued_at_utc, str) or not isinstance(expires_at_utc, str):
            raise AuthorityProtocolError("attestation timestamps are invalid")
        if not isinstance(ledger_head, str) or _DIGEST.fullmatch(ledger_head) is None:
            raise AuthorityProtocolError("attestation ledger head is invalid")
        with self._lock:
            if ledger_head != self.head_digest:
                raise AuthorityProtocolError("attestation ledger head is stale")
        if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{64}", signature):
            raise AuthorityProtocolError("attestation signature is invalid")
        body = _attestation_body(
            payload,
            key_id=self.key_id,
            authority_id=self.authority_id,
            algorithm=self.algorithm,
        )
        expected = hmac.new(
            self._attestation_key(),
            self._attestation_message(
                body,
                challenge=challenge,
                issued_at_utc=issued_at_utc,
                expires_at_utc=expires_at_utc,
                ledger_head=ledger_head,
            ),
            hashlib.sha256,
        ).hexdigest()
        if not hmac.compare_digest(expected, signature):
            raise AuthorityProtocolError("attestation signature is invalid")

    def verify(self, payload: bytes, signature: str) -> None:
        expected = self.sign(payload)
        if not isinstance(signature, str) or not hmac.compare_digest(expected, signature):
            raise AuthorityProtocolError("signature is invalid")

    def probe(self) -> Mapping[str, object]:
        return {
            "ready": True,
            "append_only": True,
            "authority_id": self.authority_id,
            "algorithm": self.algorithm,
            "key_id": self.key_id,
            "ledger_head": self.head_digest,
        }


class CompletionAuthorityServer:
    """Newline-delimited JSON server for a service-owned ledger."""

    def __init__(
        self,
        socket_path: Path,
        ledger: CompletionAuthorityLedger,
        *,
        client_uid: int | None = None,
        client_gid: int | None = None,
    ) -> None:
        self.socket_path = Path(socket_path)
        self.ledger = ledger
        if not isinstance(client_uid, int) or client_uid < 0:
            raise AuthorityProtocolError("completion authority client UID pin is required")
        if not isinstance(client_gid, int) or client_gid < 0:
            raise AuthorityProtocolError("completion authority client GID pin is required")
        if client_uid == os.getuid():
            raise AuthorityProtocolError("completion authority client must be a different UID")
        self.client_uid = client_uid
        self.client_gid = client_gid
        self._server: socket.socket | None = None
        self._stop = threading.Event()

    def _validate_peer(self, connection: socket.socket) -> None:
        if not hasattr(socket, "SO_PEERCRED"):
            raise AuthorityProtocolError("peer credentials are unavailable")
        try:
            raw = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        except OSError as error:
            raise AuthorityProtocolError("peer credentials could not be read") from error
        if len(raw) < 12:
            raise AuthorityProtocolError("peer credentials are invalid")
        uid = int.from_bytes(raw[4:8], "little")
        gid = int.from_bytes(raw[8:12], "little")
        if uid != self.client_uid or gid != self.client_gid:
            raise AuthorityProtocolError("peer is not the pinned completion authority client")
        if uid == os.getuid():
            raise AuthorityProtocolError("same-uid completion authority client is not allowed")

    def _response(self, **body: object) -> bytes:
        value = {
            "status": "ok",
            "authority_id": self.ledger.authority_id,
            "algorithm": self.ledger.algorithm,
            "key_id": self.ledger.key_id,
            "ledger_head": self.ledger.head_digest,
            **body,
        }
        return _canonical(value) + b"\n"

    def _handle(self, connection: socket.socket) -> None:
        self._validate_peer(connection)
        data = b""
        while len(data) <= 64 * 1024:
            chunk = connection.recv(4096)
            if not chunk:
                break
            data += chunk
            if b"\n" in data:
                break
        request = json.loads(data.splitlines()[0].decode("utf-8"))
        if not isinstance(request, Mapping) or request.get("protocol") != "ghb-completion-authority-v1":
            raise AuthorityProtocolError("request protocol is invalid")
        operation = request.get("operation")
        if operation == "probe":
            result = self.ledger.probe()
        elif operation == "attestation_challenge":
            result = self.ledger.issue_attestation_challenge()
        elif operation == "prepare":
            result = {"reservation_token": self.ledger.prepare(base64.b64decode(request["binding"]))}
        elif operation == "commit":
            result = {"signature": self.ledger.commit(request["reservation_token"], base64.b64decode(request["payload"]))}
        elif operation == "abort":
            self.ledger.abort(request["reservation_token"], base64.b64decode(request["reason"]))
            result = {}
        elif operation == "verify":
            self.ledger.verify(base64.b64decode(request["payload"]), request["signature"])
            result = {}
        elif operation == "attest":
            payload = base64.b64decode(request["payload"])
            result = dict(
                self.ledger.attest(payload, challenge=request["challenge"])
            )
        elif operation == "verify_attestation":
            self.ledger.verify_attestation(
                base64.b64decode(request["payload"]),
                challenge=request["challenge"],
                issued_at_utc=request["issued_at_utc"],
                expires_at_utc=request["expires_at_utc"],
                ledger_head=request["attestation_ledger_head"],
                signature=request["signature"],
            )
            result = {"attestation_ledger_head": request["attestation_ledger_head"]}
        else:
            raise AuthorityProtocolError("authority operation is invalid")
        connection.sendall(self._response(**dict(result)))

    def serve_forever(self) -> None:
        parent = self.socket_path.parent
        parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        if parent.is_symlink() or not parent.is_dir():
            raise AuthorityProtocolError("completion authority socket parent is unsafe")
        parent_info = parent.stat()
        if parent_info.st_uid != os.getuid() or stat.S_IMODE(parent_info.st_mode) & 0o022:
            raise AuthorityProtocolError("completion authority socket parent is not service-owned")
        if parent_info.st_gid != self.client_gid:
            try:
                os.chown(parent, -1, self.client_gid)
            except OSError as error:
                raise AuthorityProtocolError("completion authority socket parent group is not pinned") from error
        os.chmod(parent, 0o750)
        if self.socket_path.exists():
            self.socket_path.unlink()
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(self.socket_path))
        try:
            os.chown(self.socket_path, -1, self.client_gid)
        except OSError as error:
            server.close()
            try:
                self.socket_path.unlink()
            except FileNotFoundError:
                pass
            raise AuthorityProtocolError("completion authority socket group is not pinned") from error
        os.chmod(self.socket_path, 0o660)
        server.listen(16)
        server.settimeout(0.2)
        self._server = server
        try:
            while not self._stop.is_set():
                try:
                    connection, _ = server.accept()
                except socket.timeout:
                    continue
                except OSError:
                    if self._stop.is_set():
                        break
                    raise
                with connection:
                    try:
                        self._handle(connection)
                    except Exception as error:
                        connection.sendall(_canonical({"status": "error", "error": type(error).__name__}) + b"\n")
        finally:
            server.close()
            try:
                self.socket_path.unlink()
            except FileNotFoundError:
                pass

    def shutdown(self) -> None:
        self._stop.set()
        if self._server is not None:
            self._server.close()


__all__ = ["AuthorityProtocolError", "CompletionAuthorityLedger", "CompletionAuthorityServer"]


def _service_main() -> int:
    parser = argparse.ArgumentParser(description="Run the external GHB completion authority")
    parser.add_argument("--socket", required=True, type=Path)
    parser.add_argument("--ledger", required=True, type=Path)
    parser.add_argument("--secret-file", required=True, type=Path)
    parser.add_argument("--client-uid", required=True, type=int)
    parser.add_argument("--client-gid", required=True, type=int)
    args = parser.parse_args()
    secret_path = args.secret_file
    if secret_path.is_symlink() or not secret_path.is_file():
        raise SystemExit("secret file is missing or unsafe")
    info = secret_path.stat()
    if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
        raise SystemExit("secret file must be service-owned and private")
    secret = secret_path.read_bytes()
    server = CompletionAuthorityServer(
        args.socket,
        CompletionAuthorityLedger(args.ledger, secret=secret),
        client_uid=args.client_uid,
        client_gid=args.client_gid,
    )
    server.serve_forever()
    return 0


if __name__ == "__main__":  # pragma: no cover - deployment entry point
    raise SystemExit(_service_main())
