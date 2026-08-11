"""Persistent fail-closed termination state for a Stage-D generation."""

from __future__ import annotations

import hashlib
import base64
import json
import os
import re
import socket
import stat
import unicodedata
from datetime import datetime, timezone
from pathlib import Path
from typing import Mapping, Protocol

from .generation_contract import validate_generation_name


_DIGEST = re.compile(r"^sha256:[0-9a-f]{64}$")
_UTC_TIMESTAMP = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$")
# Live generation state must survive process restarts and /tmp cleanup.  The
# root is deliberately not packet- or environment-selected; tests inject an
# explicit root into the pure functions below instead of weakening live
# authority with an environment override.
_DEFAULT_ROOT_BASE = Path("/var/lib/ghb-stage-d/client-state")
# The endpoint belongs to the separately managed authority service.  It is
# intentionally outside the operator's writable home tree; a service install
# must create the parent directory with a distinct UID and non-replaceable
# permissions.
_DEFAULT_AUTHORITY_SOCKET = Path("/run/ghb-stage-d/completion-authority.sock")
_DEFAULT_AUTHORITY_KEY_ID = Path("/etc/ghb-stage-d/completion-authority.key-id")
_DEFAULT_AUTHORITY_TASK12_PACKET_DIGEST = Path(
    "/etc/ghb-stage-d/completion-authority.task12-packet-digest"
)
_DEFAULT_AUTHORITY_SERVICE_UID = Path("/etc/ghb-stage-d/completion-authority.service.uid")
_DEFAULT_AUTHORITY_SERVICE_GID = Path("/etc/ghb-stage-d/completion-authority.service.gid")
_DEFAULT_AUTHORITY_CLIENT_UID = Path("/etc/ghb-stage-d/completion-authority.client.uid")
_DEFAULT_AUTHORITY_CLIENT_GID = Path("/etc/ghb-stage-d/completion-authority.client.gid")
_DEFAULT_AUTHORITY_SOCKET_GID = Path("/etc/ghb-stage-d/completion-authority.socket-gid")
_E4_FIXED_ROOT_PIN = Path("/etc/ghb-stage-d/e4-fixed-root")
_E4_FIXED_ROOT_PIN_UID = 0
_E4_FIXED_ROOT_PIN_GID = 0
_RECEIPT_CONSUMPTION_DIR = "receipt-consumption"
_HISTORICAL_PROJECTION = "stage-d-transport-canary-historical-normalization-v1"


class GenerationTerminationError(ValueError):
    """A generation termination record is malformed or cannot be persisted."""


class GenerationTerminatedError(GenerationTerminationError):
    """The generation has already consumed its terminal failure budget."""


def _decode_configured_e4_fixed_root(payload: bytes) -> Path:
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError as error:
        raise GenerationTerminationError("configured e4 fixed root pin is not UTF-8") from error
    if (
        not text.endswith("\n")
        or text.count("\n") != 1
        or text[:-1] == ""
        or unicodedata.normalize("NFC", text[:-1]) != text[:-1]
    ):
        raise GenerationTerminationError("configured e4 fixed root pin bytes are invalid")
    raw = text[:-1]
    if (
        not raw.startswith("/")
        or "\x00" in raw
        or ".." in Path(raw).parts
        or os.path.normpath(raw) != raw
    ):
        raise GenerationTerminationError("configured e4 fixed root path is invalid")
    return Path(raw)


def configured_e4_fixed_root() -> Path:
    """Return the sole root selected by the root-owned fixed pin."""

    pin = _E4_FIXED_ROOT_PIN
    _validate_authority_pin_parent_chain(pin)
    try:
        named = os.lstat(pin)
    except OSError as error:
        raise GenerationTerminationError("configured e4 fixed root pin is unavailable") from error
    if (
        not stat.S_ISREG(named.st_mode)
        or named.st_uid != _E4_FIXED_ROOT_PIN_UID
        or named.st_gid != _E4_FIXED_ROOT_PIN_GID
        or stat.S_IMODE(named.st_mode) != 0o444
        or named.st_nlink != 1
    ):
        raise GenerationTerminationError("configured e4 fixed root pin is unsafe")
    flags = os.O_RDONLY | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(pin, flags)
    except OSError as error:
        raise GenerationTerminationError("configured e4 fixed root pin is unavailable") from error
    try:
        held = os.fstat(fd)
        if (held.st_dev, held.st_ino) != (named.st_dev, named.st_ino):
            raise GenerationTerminationError("configured e4 fixed root pin identity changed")
        payload = os.read(fd, 64 * 1024 + 1)
    finally:
        os.close(fd)
    if len(payload) > 64 * 1024:
        raise GenerationTerminationError("configured e4 fixed root pin is too large")
    return _decode_configured_e4_fixed_root(payload)


def _configured_e4_fixed_root_for_test(
    *, fixed_root: Path, allow_test_seam: object
) -> Path:
    if allow_test_seam is not True or not isinstance(fixed_root, Path):
        raise GenerationTerminationError("configured e4 fixed root test capability is invalid")
    root = Path(fixed_root)
    try:
        info = root.lstat()
    except OSError as error:
        raise GenerationTerminationError("configured e4 fixed root test directory is unavailable") from error
    if (
        not root.is_absolute()
        or root.is_symlink()
        or not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_gid != os.getgid()
        or stat.S_IMODE(info.st_mode) != 0o700
    ):
        raise GenerationTerminationError("configured e4 fixed root test directory is unsafe")
    return root


class CompletionAuthority(Protocol):
    """External authority used to sign and verify successful completion."""

    authority_id: str
    algorithm: str

    def sign(self, payload: bytes) -> str:
        """Return a detached signature for ``payload``."""

    def verify(self, payload: bytes, signature: str) -> None:
        """Raise when ``signature`` is not valid for ``payload``."""

    def attest(self, payload: bytes, *, challenge: str) -> Mapping[str, object]:
        """Ask the external authority to sign a challenge-bound attestation payload."""

    def verify_attestation(
        self,
        payload: bytes,
        signature: str,
        *,
        challenge: str,
        issued_at_utc: str,
        expires_at_utc: str,
        expected_ledger_head: str,
    ) -> Mapping[str, object]:
        """Verify an attestation and return the service's current ledger head."""

    def probe(self) -> None:
        """Verify the external authority is live and append-only."""

    def prepare(self, payload: bytes) -> str:
        """Reserve one generation-bound completion transaction."""

    def commit(self, reservation_token: str, payload: bytes) -> str:
        """Commit one prepared transaction and return its detached signature."""

    def abort(self, reservation_token: str, reason: bytes) -> None:
        """Abort a prepared transaction; repeated aborts are idempotent."""

    def execution_anchor_current(self) -> Mapping[str, object]:
        """Return the current committed external execution head."""

    def execution_anchor_prepare(
        self, expected_previous_head: str, proposed_after_core: Mapping[str, object]
    ) -> Mapping[str, object]:
        """Durably bind one previous-head/core tuple and reserve its next head."""

    def execution_anchor_commit(
        self, prepare_token: str, final_candidate: Mapping[str, object]
    ) -> Mapping[str, object]:
        """Commit the exact prepared candidate to its reserved head."""


class ExternalCompletionAuthority:
    """Client for the operator-owned, separate-process completion authority.

    The socket is deliberately fixed by the operator home and is never read
    from a permit, packet, or ordinary environment variable.  The server must
    be owned by a different UID and advertise an append-only ledger.  No live
    Canary can complete without that external service.
    """

    authority_id = "ghb-completion-authority-v1"
    algorithm = "external-hmac-sha256-v1"
    external_boundary = True

    def __init__(
        self,
        path: Path | None = None,
        *,
        timeout_seconds: float = 2.0,
        expected_key_id: str | None = None,
        expected_service_uid: int | None = None,
        expected_service_gid: int | None = None,
        expected_client_uid: int | None = None,
        expected_client_gid: int | None = None,
        expected_socket_gid: int | None = None,
        approved_task12_packet_digest: str | None = None,
    ) -> None:
        self.path = _validate_external_authority_socket(
            _DEFAULT_AUTHORITY_SOCKET if path is None else Path(path),
            expected_uid=expected_service_uid,
            expected_gid=expected_service_gid,
            expected_socket_gid=expected_socket_gid,
        )
        if timeout_seconds <= 0 or timeout_seconds > 10:
            raise GenerationTerminationError("completion authority timeout is invalid")
        self.timeout_seconds = float(timeout_seconds)
        self.expected_key_id = expected_key_id
        self.expected_service_uid = expected_service_uid
        self.expected_service_gid = expected_service_gid
        self.expected_client_uid = expected_client_uid
        self.expected_client_gid = expected_client_gid
        self.expected_socket_gid = expected_socket_gid
        if (
            type(approved_task12_packet_digest) is not str
            or _DIGEST.fullmatch(approved_task12_packet_digest) is None
        ):
            raise GenerationTerminationError(
                "completion authority requires an approved Task12 packet digest"
            )
        self.approved_task12_packet_digest = approved_task12_packet_digest
        if (
            expected_service_uid is None
            or expected_service_gid is None
            or expected_client_uid is None
            or expected_client_gid is None
            or expected_socket_gid is None
        ):
            raise GenerationTerminationError("completion authority requires pinned service and client identities")
        if os.getuid() != expected_client_uid or os.getgid() != expected_client_gid:
            raise GenerationTerminationError("completion authority client identity is not pinned")
        self._observed_key_id: str | None = None

    def _request(self, operation: str, **fields: object) -> Mapping[str, object]:
        body = {"protocol": "ghb-completion-authority-v1", "operation": operation, **fields}
        payload = (json.dumps(body, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        try:
            validated = _validate_external_authority_socket(
                self.path,
                expected_uid=self.expected_service_uid,
                expected_gid=self.expected_service_gid,
                expected_socket_gid=self.expected_socket_gid,
                return_snapshot=True,
            )
            if type(validated) is not tuple or len(validated) != 2:
                raise GenerationTerminationError(
                    "external completion authority snapshot is unavailable"
                )
            validated_path, before = validated
            immediately_before_connect = _external_authority_socket_identity(
                os.lstat(validated_path)
            )
            if immediately_before_connect != before:
                raise GenerationTerminationError(
                    "external completion authority endpoint changed"
                )
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as client:
                client.settimeout(self.timeout_seconds)
                client.connect(str(validated_path))
                after = _external_authority_socket_identity(
                    os.lstat(validated_path)
                )
                if before != after:
                    raise GenerationTerminationError("external completion authority endpoint changed")
                _validate_connected_peer(
                    client,
                    expected_uid=self.expected_service_uid,
                    expected_gid=self.expected_service_gid,
                )
                client.sendall(payload)
                chunks: list[bytes] = []
                while True:
                    chunk = client.recv(4096)
                    if not chunk:
                        break
                    chunks.append(chunk)
                    if b"\n" in chunk:
                        break
        except OSError as error:
            raise GenerationTerminationError("external completion authority is unavailable") from error
        try:
            value = json.loads(b"".join(chunks).splitlines()[0].decode("utf-8"))
        except (IndexError, UnicodeError, json.JSONDecodeError) as error:
            raise GenerationTerminationError("external completion authority response is invalid") from error
        if not isinstance(value, Mapping) or value.get("status") != "ok":
            raise GenerationTerminationError("external completion authority rejected the request")
        if value.get("authority_id") != self.authority_id or value.get("algorithm") != self.algorithm:
            raise GenerationTerminationError("external completion authority identity drifted")
        key_id = value.get("key_id")
        if not isinstance(key_id, str) or not _DIGEST.fullmatch(key_id):
            raise GenerationTerminationError("external completion authority key identity is invalid")
        if self.expected_key_id is not None and key_id != self.expected_key_id:
            raise GenerationTerminationError("external completion authority key identity drifted")
        if self._observed_key_id is None:
            self._observed_key_id = key_id
        elif self._observed_key_id != key_id:
            raise GenerationTerminationError("external completion authority key identity changed")
        return value

    def probe(self) -> None:
        self.probe_details()

    def probe_details(self) -> Mapping[str, object]:
        value = self._request("probe")
        if value.get("append_only") is not True or value.get("ready") is not True:
            raise GenerationTerminationError("external completion authority is not ready")
        ledger_head = value.get("ledger_head")
        if not isinstance(ledger_head, str) or _DIGEST.fullmatch(ledger_head) is None:
            raise GenerationTerminationError("external completion authority ledger head is invalid")
        return value

    def attestation_challenge(self) -> Mapping[str, object]:
        value = self._request("attestation_challenge")
        for field in ("challenge", "issued_at_utc", "expires_at_utc", "ledger_head"):
            if not isinstance(value.get(field), str) or not value[field]:
                raise GenerationTerminationError("external completion authority challenge is invalid")
        return value

    def prepare(self, payload: bytes) -> str:
        if not isinstance(payload, bytes) or not payload:
            raise GenerationTerminationError("completion authority reservation payload is invalid")
        value = self._request("prepare", binding=base64.b64encode(payload).decode("ascii"))
        token = value.get("reservation_token")
        if not isinstance(token, str) or not token:
            raise GenerationTerminationError("external completion authority reservation is invalid")
        return token

    def commit(self, reservation_token: str, payload: bytes) -> str:
        if not isinstance(reservation_token, str) or not reservation_token:
            raise GenerationTerminationError("completion authority reservation token is invalid")
        if not isinstance(payload, bytes) or not payload:
            raise GenerationTerminationError("completion authority commit payload is invalid")
        value = self._request(
            "commit",
            reservation_token=reservation_token,
            payload=base64.b64encode(payload).decode("ascii"),
        )
        signature = value.get("signature")
        if not isinstance(signature, str) or not signature:
            raise GenerationTerminationError("external completion authority commit signature is invalid")
        return signature

    def abort(self, reservation_token: str, reason: bytes) -> None:
        if not isinstance(reservation_token, str) or not reservation_token:
            raise GenerationTerminationError("completion authority reservation token is invalid")
        if not isinstance(reason, bytes) or not reason:
            raise GenerationTerminationError("completion authority abort reason is invalid")
        self._request(
            "abort",
            reservation_token=reservation_token,
            reason=base64.b64encode(reason).decode("ascii"),
        )

    def verify(self, payload: bytes, signature: str) -> None:
        if not isinstance(payload, bytes) or not isinstance(signature, str) or not signature:
            raise GenerationTerminationError("completion authority verification input is invalid")
        self._request(
            "verify",
            payload=base64.b64encode(payload).decode("ascii"),
            signature=signature,
        )

    def attest(self, payload: bytes, *, challenge: str) -> Mapping[str, object]:
        if not isinstance(payload, bytes) or not payload:
            raise GenerationTerminationError("completion authority attestation payload is invalid")
        if not isinstance(challenge, str) or not re.fullmatch(r"[0-9a-f]{64}", challenge):
            raise GenerationTerminationError("completion authority attestation challenge is invalid")
        value = self._request(
            "attest",
            payload=base64.b64encode(payload).decode("ascii"),
            challenge=challenge,
        )
        for field in ("challenge", "issued_at_utc", "expires_at_utc", "ledger_head", "signature"):
            if not isinstance(value.get(field), str) or not value[field]:
                raise GenerationTerminationError("completion authority attestation response is invalid")
        if value["challenge"] != challenge:
            raise GenerationTerminationError("completion authority attestation challenge drifted")
        signature = value.get("signature")
        if not isinstance(signature, str) or not re.fullmatch(r"[0-9a-f]{64}", signature):
            raise GenerationTerminationError("completion authority attestation signature is invalid")
        return value

    def verify_attestation(
        self,
        payload: bytes,
        signature: str,
        *,
        challenge: str,
        issued_at_utc: str,
        expires_at_utc: str,
        expected_ledger_head: str,
    ) -> Mapping[str, object]:
        if not isinstance(expected_ledger_head, str) or not _DIGEST.fullmatch(expected_ledger_head):
            raise GenerationTerminationError("completion authority ledger head is invalid")
        value = self._request(
            "verify_attestation",
            payload=base64.b64encode(payload).decode("ascii"),
            signature=signature,
            challenge=challenge,
            issued_at_utc=issued_at_utc,
            expires_at_utc=expires_at_utc,
            attestation_ledger_head=expected_ledger_head,
        )
        if value.get("attestation_ledger_head") != expected_ledger_head:
            raise GenerationTerminationError("completion authority attestation ledger head drifted")
        return value

    def execution_anchor_current(self) -> Mapping[str, object]:
        value = self._request("execution_anchor_current")
        head = value.get("current_external_monotonic_head")
        candidate_digest = value.get("candidate_digest")
        prepared_core_digest = value.get("prepared_core_digest")
        if (
            type(head) is not str
            or _DIGEST.fullmatch(head) is None
            or (candidate_digest is not None and (type(candidate_digest) is not str or _DIGEST.fullmatch(candidate_digest) is None))
            or (prepared_core_digest is not None and (type(prepared_core_digest) is not str or _DIGEST.fullmatch(prepared_core_digest) is None))
        ):
            raise GenerationTerminationError("external execution anchor response is invalid")
        return {
            "current_external_monotonic_head": head,
            "candidate_digest": candidate_digest,
            "prepared_core_digest": prepared_core_digest,
            "authority_uid": self.expected_service_uid,
        }

    def execution_anchor_prepare(
        self, expected_previous_head: str, proposed_after_core: Mapping[str, object]
    ) -> Mapping[str, object]:
        if type(proposed_after_core) is not dict:
            raise GenerationTerminationError("external execution anchor core is invalid")
        if (
            proposed_after_core.get("record_type")
            == "stage_d_e4_dual_ledger_transition_core_v1"
            and proposed_after_core.get("task12_packet_digest")
            != self.approved_task12_packet_digest
        ):
            raise GenerationTerminationError(
                "external execution anchor Task12 packet pin drifted"
            )
        value = self._request(
            "execution_anchor_prepare",
            expected_previous_head=expected_previous_head,
            proposed_after_core=proposed_after_core,
        )
        expected_fields = {
            "authority_prepare_record_digest", "core_digest", "prepare_token",
            "prepare_token_digest", "reserved_next_head",
        }
        envelope_fields = {
            "algorithm", "authority_id", "key_id", "ledger_head", "status",
        }
        if type(value) is not dict or frozenset(value) not in {
            frozenset(expected_fields), frozenset(expected_fields | envelope_fields)
        }:
            raise GenerationTerminationError("external execution anchor prepare response fields are not closed")
        for field in (
            "reserved_next_head", "core_digest", "authority_prepare_record_digest",
            "prepare_token_digest",
        ):
            if type(value.get(field)) is not str or _DIGEST.fullmatch(value[field]) is None:
                raise GenerationTerminationError("external execution anchor prepare response is invalid")
        token = value.get("prepare_token")
        if type(token) is not str or re.fullmatch(r"[0-9a-f]{64}", token) is None:
            raise GenerationTerminationError("external execution anchor prepare token is invalid")
        core_digest = "sha256:" + hashlib.sha256(
            json.dumps(
                proposed_after_core, sort_keys=True, separators=(",", ":"),
                ensure_ascii=False, allow_nan=False,
            ).encode("utf-8")
        ).hexdigest()
        if (
            value["core_digest"] != core_digest
            or value["prepare_token_digest"]
            != "sha256:" + hashlib.sha256(token.encode("ascii")).hexdigest()
            or value["reserved_next_head"] == expected_previous_head
        ):
            raise GenerationTerminationError("external execution anchor prepare response drifted")
        return {field: value[field] for field in (
            "authority_prepare_record_digest", "core_digest", "prepare_token",
            "prepare_token_digest", "reserved_next_head",
        )}

    def execution_anchor_commit(
        self, prepare_token: str, final_candidate: Mapping[str, object]
    ) -> Mapping[str, object]:
        if type(final_candidate) is not dict:
            raise GenerationTerminationError("external execution anchor candidate is invalid")
        if (
            final_candidate.get("record_type")
            == "stage_d_e4_dual_ledger_transition_candidate_v1"
            and final_candidate.get("task12_packet_digest")
            != self.approved_task12_packet_digest
        ):
            raise GenerationTerminationError(
                "external execution anchor Task12 packet pin drifted"
            )
        value = self._request(
            "execution_anchor_commit",
            prepare_token=prepare_token,
            final_candidate=final_candidate,
        )
        expected_fields = {
            "authority_uid", "candidate_digest", "current_external_monotonic_head",
            "previous_external_monotonic_head", "publication_status",
        }
        envelope_fields = {
            "algorithm", "authority_id", "key_id", "ledger_head", "status",
        }
        if type(value) is not dict or frozenset(value) not in {
            frozenset(expected_fields), frozenset(expected_fields | envelope_fields)
        }:
            raise GenerationTerminationError("external execution anchor commit response fields are not closed")
        head = value.get("current_external_monotonic_head")
        candidate_digest = value.get("candidate_digest")
        if (
            type(head) is not str
            or _DIGEST.fullmatch(head) is None
            or type(candidate_digest) is not str
            or _DIGEST.fullmatch(candidate_digest) is None
            or type(value.get("previous_external_monotonic_head")) is not str
            or _DIGEST.fullmatch(value["previous_external_monotonic_head"]) is None
            or type(value.get("authority_uid")) is not int
            or value["authority_uid"] < 0
            or value["authority_uid"] != self.expected_service_uid
            or value.get("publication_status") != "committed"
        ):
            raise GenerationTerminationError("external execution anchor commit response is invalid")
        if (
            candidate_digest != final_candidate.get("candidate_digest")
            or head != final_candidate.get("reserved_next_head")
            or value["previous_external_monotonic_head"]
            != final_candidate.get("expected_previous_head")
            or head == value["previous_external_monotonic_head"]
        ):
            raise GenerationTerminationError("external execution anchor commit response drifted")
        return {
            "authority_uid": self.expected_service_uid,
            "candidate_digest": candidate_digest,
            "current_external_monotonic_head": head,
            "previous_external_monotonic_head": value["previous_external_monotonic_head"],
            "publication_status": value["publication_status"],
        }


def _validate_external_authority_socket(
    path: Path,
    *,
    expected_uid: int | None = None,
    expected_gid: int | None = None,
    expected_socket_gid: int | None = None,
    return_snapshot: bool = False,
) -> Path | tuple[Path, tuple[int, int, int, int, int]]:
    path = Path(path)
    if not path.is_absolute() or path.is_symlink() or not path.exists():
        raise GenerationTerminationError("external completion authority socket is missing or unsafe")
    try:
        info = os.lstat(path)
    except OSError as error:
        raise GenerationTerminationError("cannot inspect external completion authority socket") from error
    if not stat.S_ISSOCK(info.st_mode):
        raise GenerationTerminationError("external completion authority endpoint is not a Unix socket")
    service_uid, socket_gid = _validate_external_authority_socket_metadata(
        info,
        expected_uid=expected_uid,
        expected_socket_gid=expected_socket_gid,
    )
    cursor = path.parent
    first_parent = True
    while cursor != cursor.parent:
        if cursor.is_symlink() or not cursor.is_dir():
            raise GenerationTerminationError("external completion authority parent chain is unsafe")
        parent_info = cursor.stat()
        if parent_info.st_uid == os.getuid() or stat.S_IMODE(parent_info.st_mode) & 0o022:
            raise GenerationTerminationError("external completion authority parent is replaceable")
        if first_parent and (parent_info.st_uid != service_uid or parent_info.st_gid != socket_gid):
            raise GenerationTerminationError("external completion authority parent identity drifted")
        first_parent = False
        cursor = cursor.parent
    if return_snapshot:
        return path, _external_authority_socket_identity(info)
    return path


def _external_authority_socket_identity(
    info: os.stat_result | object,
) -> tuple[int, int, int, int, int]:
    """Return the exact metadata bound to one validated socket request."""

    return (
        int(info.st_dev),
        int(info.st_ino),
        int(info.st_mode),
        int(info.st_uid),
        int(info.st_gid),
    )


def _validate_external_authority_socket_metadata(
    info: os.stat_result | object,
    *,
    expected_uid: int | None = None,
    expected_socket_gid: int | None = None,
) -> tuple[int, int]:
    """Validate the non-path identity contract for one Authority socket."""

    if info.st_uid == os.getuid():
        raise GenerationTerminationError("external completion authority must be owned by a different UID")
    if expected_uid is not None and info.st_uid != expected_uid:
        raise GenerationTerminationError("external completion authority socket UID pin drifted")
    if expected_socket_gid is not None and info.st_gid != expected_socket_gid:
        raise GenerationTerminationError("external completion authority socket GID pin drifted")
    if stat.S_IMODE(info.st_mode) != 0o660:
        raise GenerationTerminationError("external completion authority socket must be service-owned 0660")
    return int(info.st_uid), int(info.st_gid)


def _validate_connected_peer(
    client: socket.socket,
    *,
    expected_uid: int | None = None,
    expected_gid: int | None = None,
) -> None:
    if not hasattr(socket, "SO_PEERCRED"):
        raise GenerationTerminationError("external completion authority peer credentials are unavailable")
    raw = client.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    if len(raw) < 8:
        raise GenerationTerminationError("external completion authority peer credentials are invalid")
    peer_uid = int.from_bytes(raw[4:8], "little")
    peer_gid = int.from_bytes(raw[8:12], "little") if len(raw) >= 12 else None
    if peer_uid == os.getuid():
        raise GenerationTerminationError("external completion authority peer is not external")
    if expected_uid is not None and peer_uid != expected_uid:
        raise GenerationTerminationError("external completion authority peer UID drifted")
    if expected_gid is not None and peer_gid != expected_gid:
        raise GenerationTerminationError("external completion authority peer GID drifted")


def install_completion_authority(authority: CompletionAuthority) -> None:
    """Install a host-provided signer/verifier for the current process.

    The live default is deliberately unset.  A real deployment must install a
    signer backed by a different OS principal or an external append-only
    authority; the JSON markers are never trusted as their own authority.
    """

    raise GenerationTerminationError(
        "process-local completion authorities cannot be installed; use the fixed external authority socket"
    )


def clear_completion_authority() -> None:
    """Compatibility no-op; production authority is never process-installed."""


def get_completion_authority() -> CompletionAuthority:
    """Return the externally installed authority or fail closed."""
    key_id = _read_authority_pin(_DEFAULT_AUTHORITY_KEY_ID, "key")
    approved_task12_packet_digest = _read_approved_task12_packet_digest()
    if _DIGEST.fullmatch(key_id) is None:
        raise GenerationTerminationError("external completion authority key pin is invalid")

    service_uid_text = _read_authority_pin(_DEFAULT_AUTHORITY_SERVICE_UID, "service UID")
    service_gid_text = _read_authority_pin(_DEFAULT_AUTHORITY_SERVICE_GID, "service GID")
    client_uid_text = _read_authority_pin(_DEFAULT_AUTHORITY_CLIENT_UID, "client UID")
    client_gid_text = _read_authority_pin(_DEFAULT_AUTHORITY_CLIENT_GID, "client GID")
    socket_gid_text = _read_authority_pin(_DEFAULT_AUTHORITY_SOCKET_GID, "socket access GID")
    if (
        not service_uid_text.isdigit()
        or not service_gid_text.isdigit()
        or not client_uid_text.isdigit()
        or not client_gid_text.isdigit()
        or not socket_gid_text.isdigit()
    ):
        raise GenerationTerminationError("external completion authority identity pin is invalid")
    service_uid = int(service_uid_text, 10)
    service_gid = int(service_gid_text, 10)
    client_uid = int(client_uid_text, 10)
    client_gid = int(client_gid_text, 10)
    socket_gid = int(socket_gid_text, 10)
    if min(service_uid, service_gid, client_uid, client_gid, socket_gid) < 0:
        raise GenerationTerminationError("external completion authority identity pin is invalid")
    if service_uid == client_uid or service_gid == client_gid:
        raise GenerationTerminationError("external completion authority service and client identities must differ")
    if client_uid != os.getuid() or client_gid != os.getgid():
        raise GenerationTerminationError("external completion authority client identity does not match process")
    return ExternalCompletionAuthority(
        approved_task12_packet_digest=approved_task12_packet_digest,
        expected_key_id=key_id,
        expected_service_uid=service_uid,
        expected_service_gid=service_gid,
        expected_client_uid=client_uid,
        expected_client_gid=client_gid,
        expected_socket_gid=socket_gid,
    )


def _validate_authority_pin_parent_chain(path: Path) -> None:
    cursor = path.parent
    while True:
        try:
            info = os.lstat(cursor)
        except OSError as error:
            raise GenerationTerminationError("external completion authority pin parent is unavailable") from error
        if stat.S_ISLNK(info.st_mode) or not stat.S_ISDIR(info.st_mode):
            raise GenerationTerminationError("external completion authority pin parent is unsafe")
        if info.st_uid == os.getuid() or stat.S_IMODE(info.st_mode) & 0o022:
            raise GenerationTerminationError("external completion authority pin parent is replaceable")
        if cursor == cursor.parent:
            return
        cursor = cursor.parent


def _validate_task12_packet_pin_parent_chain(path: Path) -> None:
    """Require the dedicated Task12 digest pin's root-owned parent chain."""

    cursor = path.parent
    while True:
        try:
            info = os.lstat(cursor)
        except OSError as error:
            raise GenerationTerminationError(
                "approved Task12 packet pin parent is unavailable"
            ) from error
        if (
            stat.S_ISLNK(info.st_mode)
            or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != 0
            or info.st_gid != 0
            or stat.S_IMODE(info.st_mode) & 0o022
        ):
            raise GenerationTerminationError(
                "approved Task12 packet pin parent is unsafe"
            )
        if cursor == cursor.parent:
            return
        cursor = cursor.parent


def _read_authority_pin(path: Path, label: str) -> str:
    """Read an operator-owned pin without trusting a replaceable pathname."""

    path = Path(path)
    if not path.is_absolute():
        raise GenerationTerminationError(f"external completion authority {label} pin path is not absolute")
    _validate_authority_pin_parent_chain(path)
    try:
        before = os.lstat(path)
    except OSError as error:
        raise GenerationTerminationError(f"external completion authority {label} pin is missing") from error
    if stat.S_ISLNK(before.st_mode) or not stat.S_ISREG(before.st_mode):
        raise GenerationTerminationError(f"external completion authority {label} pin is not a regular file")
    if before.st_nlink != 1:
        raise GenerationTerminationError(f"external completion authority {label} pin has unsafe link count")
    if before.st_uid == os.getuid():
        raise GenerationTerminationError(f"external completion authority {label} pin is adapter-owned")
    if stat.S_IMODE(before.st_mode) & 0o222:
        raise GenerationTerminationError(f"external completion authority {label} pin is writable")
    if before.st_size > 4096:
        raise GenerationTerminationError(f"external completion authority {label} pin is oversized")
    if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "O_CLOEXEC"):
        raise GenerationTerminationError("safe authority pin open flags are unavailable")
    fd = -1
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        held = os.fstat(fd)
        if (
            held.st_dev,
            held.st_ino,
            held.st_mode,
            held.st_uid,
            held.st_gid,
            held.st_nlink,
            held.st_size,
        ) != (
            before.st_dev,
            before.st_ino,
            before.st_mode,
            before.st_uid,
            before.st_gid,
            before.st_nlink,
            before.st_size,
        ):
            raise GenerationTerminationError(f"external completion authority {label} pin changed during open")
        raw = os.read(fd, 4097)
        after = os.fstat(fd)
        if (after.st_dev, after.st_ino, after.st_nlink, after.st_size) != (
            before.st_dev,
            before.st_ino,
            before.st_nlink,
            before.st_size,
        ):
            raise GenerationTerminationError(f"external completion authority {label} pin changed during read")
        if len(raw) > 4096:
            raise GenerationTerminationError(f"external completion authority {label} pin is oversized")
        try:
            return raw.decode("ascii").strip()
        except UnicodeDecodeError as error:
            raise GenerationTerminationError(f"external completion authority {label} pin is not ASCII") from error
    except OSError as error:
        raise GenerationTerminationError(f"external completion authority {label} pin cannot be read safely") from error
    finally:
        if fd >= 0:
            os.close(fd)


def _read_approved_task12_packet_digest() -> str:
    """Read the independent packet pin without whitespace normalization."""

    path = Path(_DEFAULT_AUTHORITY_TASK12_PACKET_DIGEST)
    if not path.is_absolute():
        raise GenerationTerminationError(
            "approved Task12 packet pin path is not absolute"
        )
    _validate_task12_packet_pin_parent_chain(path)
    try:
        before = os.lstat(path)
    except OSError as error:
        raise GenerationTerminationError(
            "approved Task12 packet pin is missing"
        ) from error
    if (
        stat.S_ISLNK(before.st_mode)
        or not stat.S_ISREG(before.st_mode)
        or before.st_nlink != 1
        or before.st_uid != 0
        or before.st_gid != 0
        or stat.S_IMODE(before.st_mode) != 0o444
        or before.st_size != 72
    ):
        raise GenerationTerminationError("approved Task12 packet pin is unsafe")
    fd = -1
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC)
        held = os.fstat(fd)
        raw = os.read(fd, 73)
        after = os.fstat(fd)
        identity = lambda item: (
            item.st_dev, item.st_ino, item.st_mode, item.st_uid,
            item.st_gid, item.st_nlink, item.st_size,
        )
        if identity(held) != identity(before) or identity(after) != identity(before):
            raise GenerationTerminationError(
                "approved Task12 packet pin changed during read"
            )
    except OSError as error:
        raise GenerationTerminationError(
            "approved Task12 packet pin cannot be read safely"
        ) from error
    finally:
        if fd >= 0:
            os.close(fd)
    if len(raw) != 72 or raw[-1:] != b"\n" or raw.count(b"\n") != 1:
        raise GenerationTerminationError(
            "approved Task12 packet pin bytes are invalid"
        )
    try:
        value = raw[:-1].decode("ascii")
    except UnicodeDecodeError as error:
        raise GenerationTerminationError(
            "approved Task12 packet pin bytes are invalid"
        ) from error
    if _DIGEST.fullmatch(value) is None:
        raise GenerationTerminationError(
            "approved Task12 packet pin digest is invalid"
        )
    return value


def ensure_completion_authority_ready(*, authority: CompletionAuthority | None = None) -> None:
    """Probe completion authority before any Provider-facing execution."""

    selected = get_completion_authority() if authority is None else authority
    probe = getattr(selected, "probe", None)
    if not callable(probe):
        raise GenerationTerminationError("completion authority probe is unavailable")
    result = probe()
    if result is not None and isinstance(result, Mapping):
        if result.get("append_only") is not True or result.get("ready") is not True:
            raise GenerationTerminationError("external completion authority is not ready")


def prepare_completion_authority(
    binding: bytes, *, authority: CompletionAuthority | None = None
) -> str:
    """Reserve a generation-bound transaction before Provider execution."""

    selected = get_completion_authority() if authority is None else authority
    prepare = getattr(selected, "prepare", None)
    if not callable(prepare):
        raise GenerationTerminationError("completion authority reservation is unavailable")
    token = prepare(binding)
    if not isinstance(token, str) or not token:
        raise GenerationTerminationError("completion authority reservation token is invalid")
    return token


def commit_completion_authority(
    reservation_token: str,
    payload: bytes,
    *,
    authority: CompletionAuthority | None = None,
) -> str:
    selected = get_completion_authority() if authority is None else authority
    commit = getattr(selected, "commit", None)
    if not callable(commit):
        raise GenerationTerminationError("completion authority commit is unavailable")
    signature = commit(reservation_token, payload)
    if not isinstance(signature, str) or not signature:
        raise GenerationTerminationError("completion authority commit signature is invalid")
    return signature


def abort_completion_authority(
    reservation_token: str,
    reason: bytes,
    *,
    authority: CompletionAuthority | None = None,
) -> None:
    selected = get_completion_authority() if authority is None else authority
    abort = getattr(selected, "abort", None)
    if not callable(abort):
        raise GenerationTerminationError("completion authority abort is unavailable")
    abort(reservation_token, reason)


def authority_root() -> Path:
    """Return the one process-authority-owned root for all generations."""

    base = _DEFAULT_ROOT_BASE / str(os.getuid()) / "termination"
    if not base.is_absolute():
        raise GenerationTerminationError("generation termination root must be absolute")
    if base.exists() and base.is_symlink():
        raise GenerationTerminationError("generation termination root cannot be a symlink")
    if base.exists():
        if not base.is_dir():
            raise GenerationTerminationError("generation termination root must be a directory")
        if base.stat().st_uid != os.getuid():
            raise GenerationTerminationError("generation termination root is not owned by the operator")
        if stat.S_IMODE(base.stat().st_mode) & 0o077:
            raise GenerationTerminationError("generation termination root must be private")
    cursor = base.parent
    while cursor != cursor.parent:
        if cursor.exists() and (cursor.is_symlink() or not cursor.is_dir()):
            raise GenerationTerminationError("generation termination parent chain is unsafe")
        cursor = cursor.parent
    return base


def receipt_consumption_path(report_digest: str) -> Path:
    """Return the authority-owned, digest-keyed receipt consumption marker."""

    if not isinstance(report_digest, str) or _DIGEST.fullmatch(report_digest) is None:
        raise GenerationTerminationError("receipt report digest is invalid")
    root = authority_root() / _RECEIPT_CONSUMPTION_DIR
    _ensure_private_root(root)
    return root / f"{report_digest[7:]}.consumed"


def _parse_utc_timestamp(value: object, label: str) -> datetime:
    if not isinstance(value, str) or _UTC_TIMESTAMP.fullmatch(value) is None:
        raise GenerationTerminationError(f"{label} must be an RFC3339 UTC timestamp")
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as error:
        raise GenerationTerminationError(f"{label} must be an RFC3339 UTC timestamp") from error
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(None):
        raise GenerationTerminationError(f"{label} must be an RFC3339 UTC timestamp")
    return parsed


def _canonical_digest(value: object) -> str:
    payload = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return "sha256:" + hashlib.sha256(payload).hexdigest()


def _validate_optional_digest(value: object, label: str) -> None:
    if value is not None and (not isinstance(value, str) or _DIGEST.fullmatch(value) is None):
        raise GenerationTerminationError(f"{label} is invalid")


def generation_termination_path(
    generation: str, *, root: Path | None = None
) -> Path:
    """Return one deterministic, generation-scoped terminal record path."""

    try:
        validate_generation_name(generation)
    except (TypeError, ValueError) as error:
        raise GenerationTerminationError(str(error)) from error
    base = authority_root() if root is None else Path(root)
    if not base.is_absolute():
        raise GenerationTerminationError("generation termination root must be absolute")
    generation_digest = hashlib.sha256(generation.encode("utf-8")).hexdigest()
    return base / f"{generation_digest}.json"


def generation_state_root_from_boundary(boundary: Mapping[str, object]) -> Path:
    """Return the authority-owned root, never a packet-selected root."""

    registry_value = boundary.get("replay_registry_path")
    if not isinstance(registry_value, str) or not Path(registry_value).is_absolute():
        raise GenerationTerminationError("permit replay registry path is missing")
    registry = Path(registry_value)
    if registry.is_symlink() or registry.parent.is_symlink():
        raise GenerationTerminationError("permit replay registry path is unsafe")
    return authority_root()


def _generation_marker_path(generation: str, *, root: Path | None, suffix: str) -> Path:
    return generation_termination_path(generation, root=root).with_name(
        generation_termination_path(generation, root=root).stem + suffix
    )


def generation_lease_path(generation: str, *, root: Path | None = None) -> Path:
    return _generation_marker_path(generation, root=root, suffix=".lease.json")


def generation_completion_path(generation: str, *, root: Path | None = None) -> Path:
    return _generation_marker_path(generation, root=root, suffix=".complete.json")


def _ensure_private_root(root: Path) -> None:
    if root.exists() and (root.is_symlink() or not root.is_dir()):
        raise GenerationTerminationError("generation termination root is unsafe")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    root.chmod(0o700)
    mode = stat.S_IMODE(root.stat().st_mode)
    if mode & 0o077:
        raise GenerationTerminationError("generation termination root must be private")


def assert_generation_open(
    generation: str, *, root: Path | None = None
) -> None:
    """Fail closed when this generation has a persisted terminal record."""

    path = generation_termination_path(generation, root=root)
    if not path.exists():
        return
    if path.is_symlink() or not path.is_file():
        raise GenerationTerminationError("generation termination record is unsafe")
    raise GenerationTerminatedError(
        "experiment generation is terminally stopped after a prior Canary failure"
    )


def _write_marker(path: Path, body: Mapping[str, object]) -> str:
    payload_body = dict(body)
    marker_digest = _canonical_digest(payload_body)
    payload_body["record_digest"] = marker_digest
    payload = json.dumps(
        payload_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(path, flags, 0o600)
    except FileExistsError as error:
        raise GenerationTerminatedError(
            "experiment generation already has a Canary admission marker"
        ) from error
    except OSError as error:
        raise GenerationTerminationError("cannot create generation admission marker") from error
    try:
        os.write(fd, payload)
        os.fsync(fd)
    except OSError as error:
        raise GenerationTerminationError("cannot persist generation admission marker") from error
    finally:
        os.close(fd)
    return marker_digest


def acquire_generation_lease(
    generation: str,
    *,
    authorization_id: str,
    source_digest: str,
    authorization_scope_digest: str | None = None,
    boundary_digest: str | None = None,
    single_use_nonce_digest: str | None = None,
    root: Path | None = None,
) -> str:
    """Atomically reserve the only Canary admission for one generation."""

    if not isinstance(authorization_id, str) or not authorization_id:
        raise GenerationTerminationError("authorization_id is required")
    if not isinstance(source_digest, str) or _DIGEST.fullmatch(source_digest) is None:
        raise GenerationTerminationError("source_digest is invalid")
    _validate_optional_digest(authorization_scope_digest, "authorization_scope_digest")
    _validate_optional_digest(boundary_digest, "boundary_digest")
    _validate_optional_digest(single_use_nonce_digest, "single_use_nonce_digest")
    terminal = generation_termination_path(generation, root=root)
    lease = generation_lease_path(generation, root=root)
    completed = generation_completion_path(generation, root=root)
    _ensure_private_root(terminal.parent)
    if terminal.exists() or completed.exists():
        raise GenerationTerminatedError(
            "experiment generation has already completed or terminated a Canary"
        )
    body = {
        "record_type": "stage_d_generation_lease_v1",
        "experiment_generation": generation,
        "authorization_id": authorization_id,
        "source_digest": source_digest,
        "authorization_scope_digest": authorization_scope_digest,
        "boundary_digest": boundary_digest,
        "single_use_nonce_digest": single_use_nonce_digest,
        "acquired_at_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    }
    return _write_marker(lease, body)


def complete_generation_lease(
    generation: str,
    *,
    report_digest: str,
    report_bytes_digest: str,
    egress_receipt_digest: str,
    reservation_token: str,
    authority: CompletionAuthority | None = None,
    root: Path | None = None,
) -> str:
    """Persist a successful Canary completion and retain the lease marker."""

    if not isinstance(report_digest, str) or _DIGEST.fullmatch(report_digest) is None:
        raise GenerationTerminationError("report_digest is invalid")
    if not isinstance(report_bytes_digest, str) or _DIGEST.fullmatch(report_bytes_digest) is None:
        raise GenerationTerminationError("report_bytes_digest is invalid")
    if not isinstance(egress_receipt_digest, str) or _DIGEST.fullmatch(egress_receipt_digest) is None:
        raise GenerationTerminationError("egress_receipt_digest is invalid")
    if not isinstance(reservation_token, str) or not reservation_token:
        raise GenerationTerminationError("completion authority reservation is required")
    lease = generation_lease_path(generation, root=root)
    if lease.is_symlink() or not lease.is_file():
        raise GenerationTerminationError("generation Canary lease is missing")
    try:
        lease_value = json.loads(lease.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise GenerationTerminationError("generation Canary lease is invalid") from error
    if not isinstance(lease_value, Mapping):
        raise GenerationTerminationError("generation Canary lease is invalid")
    if lease_value.get("experiment_generation") != generation:
        raise GenerationTerminationError("generation Canary lease generation drifted")
    authorization_id = lease_value.get("authorization_id")
    source_digest = lease_value.get("source_digest")
    if not isinstance(authorization_id, str) or not authorization_id:
        raise GenerationTerminationError("generation Canary lease authorization is invalid")
    if not isinstance(source_digest, str) or _DIGEST.fullmatch(source_digest) is None:
        raise GenerationTerminationError("generation Canary lease source digest is invalid")
    lease_digest = _canonical_digest(lease_value)
    completed = generation_completion_path(generation, root=root)
    unsigned_body = {
        "record_type": "stage_d_generation_completion_v1",
        "experiment_generation": generation,
        "lease_digest": lease_digest,
        "report_digest": report_digest,
        "report_bytes_digest": report_bytes_digest,
        "egress_receipt_digest": egress_receipt_digest,
        "authorization_id": authorization_id,
        "source_digest": source_digest,
        "authorization_scope_digest": lease_value.get("authorization_scope_digest"),
        "boundary_digest": lease_value.get("boundary_digest"),
        "single_use_nonce_digest": lease_value.get("single_use_nonce_digest"),
        "completed_at_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
    }
    selected = get_completion_authority() if authority is None else authority
    authority_id = getattr(selected, "authority_id", None)
    algorithm = getattr(selected, "algorithm", None)
    if not isinstance(authority_id, str) or not authority_id:
        raise GenerationTerminationError("completion authority id is invalid")
    if not isinstance(algorithm, str) or not algorithm:
        raise GenerationTerminationError("completion authority algorithm is invalid")
    unsigned_body["authority_id"] = authority_id
    unsigned_body["authority_algorithm"] = algorithm
    signature = commit_completion_authority(
        reservation_token,
        json.dumps(unsigned_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
        authority=selected,
    )
    if not isinstance(signature, str) or not signature:
        raise GenerationTerminationError("completion authority returned an invalid signature")
    body = dict(unsigned_body)
    body["authority_signature"] = signature
    return _write_marker(completed, body)


def validate_generation_completion_record(
    generation: str,
    *,
    report_digest: str,
    authority: CompletionAuthority | None = None,
    root: Path | None = None,
) -> None:
    """Verify the authority-owned success marker binds the persisted report."""

    if not isinstance(report_digest, str) or _DIGEST.fullmatch(report_digest) is None:
        raise GenerationTerminationError("report_digest is invalid")
    path = generation_completion_path(generation, root=root)
    if path.is_symlink() or not path.is_file():
        raise GenerationTerminationError("generation Canary completion marker is missing")
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise GenerationTerminationError("generation Canary completion marker is invalid") from error
    if not isinstance(value, Mapping):
        raise GenerationTerminationError("generation Canary completion marker is invalid")
    expected_fields = {
        "record_type",
        "experiment_generation",
        "lease_digest",
        "report_digest",
        "report_bytes_digest",
        "egress_receipt_digest",
        "authorization_id",
        "source_digest",
        "authorization_scope_digest",
        "boundary_digest",
        "single_use_nonce_digest",
        "completed_at_utc",
        "authority_id",
        "authority_algorithm",
        "authority_signature",
        "record_digest",
    }
    if set(value) != expected_fields:
        raise GenerationTerminationError("generation Canary completion marker fields are not closed")
    if value["record_type"] != "stage_d_generation_completion_v1":
        raise GenerationTerminationError("generation Canary completion marker type is invalid")
    if value["experiment_generation"] != generation:
        raise GenerationTerminationError("generation Canary completion marker generation drifted")
    if value["report_digest"] != report_digest:
        raise GenerationTerminationError("generation Canary completion marker report drifted")
    for field in (
        "lease_digest",
        "report_digest",
        "report_bytes_digest",
        "egress_receipt_digest",
        "source_digest",
        "record_digest",
    ):
        if not isinstance(value[field], str) or _DIGEST.fullmatch(value[field]) is None:
            raise GenerationTerminationError(f"generation Canary completion marker {field} is invalid")
    for field in ("authorization_scope_digest", "boundary_digest", "single_use_nonce_digest"):
        _validate_optional_digest(value[field], f"generation Canary completion marker {field}")
    if not isinstance(value["authorization_id"], str) or not value["authorization_id"]:
        raise GenerationTerminationError("generation Canary completion marker authorization is invalid")
    if not isinstance(value["authority_id"], str) or not value["authority_id"]:
        raise GenerationTerminationError("generation Canary completion marker authority is invalid")
    if not isinstance(value["authority_algorithm"], str) or not value["authority_algorithm"]:
        raise GenerationTerminationError("generation Canary completion marker authority algorithm is invalid")
    if not isinstance(value["authority_signature"], str) or not value["authority_signature"]:
        raise GenerationTerminationError("generation Canary completion marker authority signature is invalid")
    _parse_utc_timestamp(value["completed_at_utc"], "completed_at_utc")
    body = dict(value)
    supplied = body.pop("record_digest")
    if _canonical_digest(body) != supplied:
        raise GenerationTerminationError("generation Canary completion marker digest is invalid")
    lease = generation_lease_path(generation, root=root)
    if lease.is_symlink() or not lease.is_file():
        raise GenerationTerminationError("generation Canary lease is missing")
    try:
        lease_value = json.loads(lease.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise GenerationTerminationError("generation Canary lease is invalid") from error
    if not isinstance(lease_value, Mapping):
        raise GenerationTerminationError("generation Canary lease is invalid")
    if _canonical_digest(lease_value) != value["lease_digest"]:
        raise GenerationTerminationError("generation Canary completion marker lease drifted")
    if lease_value.get("experiment_generation") != generation:
        raise GenerationTerminationError("generation Canary lease generation drifted")
    for field in (
        "authorization_id",
        "source_digest",
        "authorization_scope_digest",
        "boundary_digest",
        "single_use_nonce_digest",
    ):
        if value[field] != lease_value.get(field):
            raise GenerationTerminationError(f"generation Canary completion marker {field} drifted")
    unsigned_body = dict(value)
    unsigned_body.pop("authority_signature")
    unsigned_body.pop("record_digest")
    selected = get_completion_authority() if authority is None else authority
    if getattr(selected, "authority_id", None) != value["authority_id"]:
        raise GenerationTerminationError("generation Canary completion authority id is not trusted")
    if getattr(selected, "algorithm", None) != value["authority_algorithm"]:
        raise GenerationTerminationError("generation Canary completion authority algorithm is not trusted")
    try:
        selected.verify(
            json.dumps(unsigned_body, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8"),
            value["authority_signature"],
        )
    except Exception as error:
        raise GenerationTerminationError("generation Canary completion authority proof is invalid") from error


def record_generation_termination(
    generation: str,
    *,
    authorization_id: str,
    failure_event_digest: str,
    source_digest: str,
    failure_stage: str,
    failure_code: str,
    failure_retryable: bool,
    started_at_utc: str,
    finished_at_utc: str,
    root: Path | None = None,
) -> str:
    """Atomically persist one redacted terminal failure for a generation."""

    if not isinstance(authorization_id, str) or not authorization_id:
        raise GenerationTerminationError("authorization_id is required")
    for label, value in (
        ("failure_event_digest", failure_event_digest),
        ("source_digest", source_digest),
    ):
        if not isinstance(value, str) or _DIGEST.fullmatch(value) is None:
            raise GenerationTerminationError(f"{label} is invalid")
    if not isinstance(failure_stage, str) or not failure_stage:
        raise GenerationTerminationError("failure_stage is required")
    if not isinstance(failure_code, str) or not failure_code:
        raise GenerationTerminationError("failure_code is required")
    if type(failure_retryable) is not bool:
        raise GenerationTerminationError("failure_retryable must be boolean")
    for label, value in (
        ("started_at_utc", started_at_utc),
        ("finished_at_utc", finished_at_utc),
    ):
        _parse_utc_timestamp(value, label)
    started = _parse_utc_timestamp(started_at_utc, "started_at_utc")
    finished = _parse_utc_timestamp(finished_at_utc, "finished_at_utc")
    if finished < started:
        raise GenerationTerminationError("finished_at_utc precedes started_at_utc")

    target = generation_termination_path(generation, root=root)
    _ensure_private_root(target.parent)
    body: dict[str, object] = {
        "record_type": "stage_d_generation_termination_v1",
        "experiment_generation": generation,
        "authorization_id": authorization_id,
        "failure_event_digest": failure_event_digest,
        "source_digest": source_digest,
        "failure_stage": failure_stage,
        "failure_code": failure_code,
        "failure_retryable": failure_retryable,
        "started_at_utc": started_at_utc,
        "finished_at_utc": finished_at_utc,
        "terminated_at_utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "evidence_mode": "runtime",
        "projection_version": None,
        "source_report_digest": None,
    }
    record_digest = _canonical_digest(body)
    body["record_digest"] = record_digest
    payload = json.dumps(
        body, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC
    if hasattr(os, "O_NOFOLLOW"):
        flags |= os.O_NOFOLLOW
    try:
        fd = os.open(target, flags, 0o600)
    except FileExistsError as error:
        raise GenerationTerminatedError(
            "experiment generation is terminally stopped after a prior Canary failure"
        ) from error
    except OSError as error:
        raise GenerationTerminationError("cannot create generation termination record") from error
    try:
        os.write(fd, payload)
        os.fsync(fd)
    except OSError as error:
        raise GenerationTerminationError("cannot persist generation termination record") from error
    finally:
        os.close(fd)
    return record_digest


def validate_generation_termination_record(value: object) -> dict[str, object]:
    """Validate a redacted terminal record and its self-digest."""

    if not isinstance(value, Mapping):
        raise GenerationTerminationError("generation termination record must be an object")
    fields = {
        "record_type",
        "experiment_generation",
        "authorization_id",
        "failure_event_digest",
        "source_digest",
        "failure_stage",
        "failure_code",
        "failure_retryable",
        "started_at_utc",
        "finished_at_utc",
        "terminated_at_utc",
        "evidence_mode",
        "projection_version",
        "source_report_digest",
        "record_digest",
    }
    if set(value) != fields:
        raise GenerationTerminationError("generation termination record fields are not closed")
    if value["record_type"] != "stage_d_generation_termination_v1":
        raise GenerationTerminationError("generation termination record type is invalid")
    try:
        validate_generation_name(value["experiment_generation"])
    except (TypeError, ValueError) as error:
        raise GenerationTerminationError("generation termination generation is invalid") from error
    for field in (
        "failure_event_digest",
        "source_digest",
        "record_digest",
    ):
        if not isinstance(value[field], str) or _DIGEST.fullmatch(value[field]) is None:
            raise GenerationTerminationError(f"generation termination {field} is invalid")
    source_report_digest = value["source_report_digest"]
    if source_report_digest is not None and (
        not isinstance(source_report_digest, str)
        or _DIGEST.fullmatch(source_report_digest) is None
    ):
        raise GenerationTerminationError("generation termination source report digest is invalid")
    if not isinstance(value["authorization_id"], str) or not value["authorization_id"]:
        raise GenerationTerminationError("generation termination authorization identity is invalid")
    for field in ("failure_stage", "failure_code"):
        if not isinstance(value[field], str) or not value[field]:
            raise GenerationTerminationError(f"generation termination {field} is invalid")
    if type(value["failure_retryable"]) is not bool:
        raise GenerationTerminationError("generation termination retryable flag is invalid")
    started = _parse_utc_timestamp(value["started_at_utc"], "started_at_utc")
    finished = _parse_utc_timestamp(value["finished_at_utc"], "finished_at_utc")
    terminated = _parse_utc_timestamp(value["terminated_at_utc"], "terminated_at_utc")
    if finished < started or terminated < finished:
        raise GenerationTerminationError("generation termination timestamps are out of order")
    if value["evidence_mode"] not in {"runtime", "historical-normalized-projection"}:
        raise GenerationTerminationError("generation termination evidence mode is invalid")
    if value["evidence_mode"] == "runtime":
        if value["projection_version"] is not None or source_report_digest is not None:
            raise GenerationTerminationError("runtime termination record has projection metadata")
    else:
        if value["projection_version"] != _HISTORICAL_PROJECTION or source_report_digest is None:
            raise GenerationTerminationError("historical termination record lacks projection binding")
    body = dict(value)
    supplied = body.pop("record_digest")
    if _canonical_digest(body) != supplied:
        raise GenerationTerminationError("generation termination record digest is not self-consistent")
    return dict(value)


__all__ = [
    "GenerationTerminationError",
    "GenerationTerminatedError",
    "acquire_generation_lease",
    "assert_generation_open",
    "authority_root",
    "CompletionAuthority",
    "ExternalCompletionAuthority",
    "clear_completion_authority",
    "abort_completion_authority",
    "commit_completion_authority",
    "complete_generation_lease",
    "ensure_completion_authority_ready",
    "get_completion_authority",
    "install_completion_authority",
    "prepare_completion_authority",
    "validate_generation_completion_record",
    "generation_completion_path",
    "generation_lease_path",
    "generation_state_root_from_boundary",
    "receipt_consumption_path",
    "generation_termination_path",
    "record_generation_termination",
    "validate_generation_termination_record",
]
