"""Small g10-only atomic publisher for externally held Attestation sinks.

The publisher deliberately owns no qualification policy.  It only publishes a
canonical payload once, without replacing an existing final path, and reports
whether a post-publish durability step became uncertain.
"""

from __future__ import annotations

import os
import secrets
import stat
from pathlib import Path
from typing import Mapping

from shared.canonical import canonical_bytes, digest_value


ATTESTATION_NAME = "instrument-calibration-attestation.json"
_TEMP_PREFIX = ".ghb-attestation-"


class AttestationPublishError(RuntimeError):
    def __init__(self, message: str, *, code: str = "attestation_publish_failed"):
        super().__init__(message)
        self.code = code


def _directory_fd(root: Path) -> int:
    try:
        metadata = root.lstat()
    except OSError as error:
        raise AttestationPublishError("attestation sink is unavailable") from error
    if stat.S_ISLNK(metadata.st_mode) or not stat.S_ISDIR(metadata.st_mode):
        raise AttestationPublishError("attestation sink is not a directory")
    try:
        return os.open(
            root,
            os.O_RDONLY
            | getattr(os, "O_DIRECTORY", 0)
            | getattr(os, "O_CLOEXEC", 0)
            | getattr(os, "O_NOFOLLOW", 0),
        )
    except OSError as error:
        raise AttestationPublishError("attestation sink cannot be opened") from error


def _write_all(descriptor: int, payload: bytes, *, fault: str | None) -> None:
    view = memoryview(payload)
    first = True
    while view:
        if fault == "short_write" and first:
            first = False
            raise AttestationPublishError("injected short write", code="short_write")
        try:
            written = os.write(descriptor, view)
        except OSError as error:
            raise AttestationPublishError("attestation write failed") from error
        if written <= 0:
            raise AttestationPublishError("attestation write made no progress")
        view = view[written:]
        first = False


def _assert_final(descriptor: int, expected_size: int) -> None:
    metadata = os.fstat(descriptor)
    if (
        not stat.S_ISREG(metadata.st_mode)
        or stat.S_IMODE(metadata.st_mode) != 0o600
        or metadata.st_nlink != 1
        or metadata.st_size != expected_size
    ):
        raise AttestationPublishError("published Attestation metadata is invalid")


def publish_g10_attestation(
    root: Path,
    payload: Mapping[str, object],
    *,
    fault: str | None = None,
) -> dict[str, object]:
    """Publish one canonical object using a directory-relative no-replace link.

    ``fault`` is a deterministic test seam and is never read from production
    input.  Failures before the link commit remove the temporary object; a
    failure after the link keeps the complete final bytes and reports
    ``commit_state=uncertain``.
    """

    if not isinstance(payload, Mapping):
        raise AttestationPublishError("Attestation payload must be an object")
    raw = canonical_bytes(dict(payload))
    digest = digest_value(dict(payload))
    fd = _directory_fd(Path(root))
    temporary = f"{_TEMP_PREFIX}{secrets.token_hex(12)}"
    descriptor = -1
    published = False
    try:
        try:
            descriptor = os.open(
                temporary,
                os.O_RDWR
                | os.O_CREAT
                | os.O_EXCL
                | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0),
                0o600,
                dir_fd=fd,
            )
        except OSError as error:
            raise AttestationPublishError("temporary Attestation cannot be created") from error
        try:
            _write_all(descriptor, raw, fault=fault)
            if fault == "write_error":
                raise AttestationPublishError("injected write error", code="write_error")
            if fault == "file_fsync":
                raise AttestationPublishError("injected file fsync error", code="file_fsync")
            os.fsync(descriptor)
            if fault == "fstat":
                raise AttestationPublishError("injected fstat error", code="fstat")
            _assert_final(descriptor, len(raw))
            os.lseek(descriptor, 0, os.SEEK_SET)
            if fault == "readback":
                raise AttestationPublishError("injected readback error", code="readback")
            observed = os.read(descriptor, len(raw) + 1)
            if observed != raw:
                raise AttestationPublishError("temporary Attestation readback drifted")
        except AttestationPublishError:
            raise
        finally:
            os.close(descriptor)
            descriptor = -1

        if fault == "publish":
            raise AttestationPublishError("injected publish error", code="publish")
        try:
            os.link(
                temporary,
                ATTESTATION_NAME,
                src_dir_fd=fd,
                dst_dir_fd=fd,
                follow_symlinks=False,
            )
        except FileExistsError as error:
            raise AttestationPublishError(
                "Attestation final path already exists",
                code="attestation_exists",
            ) from error
        except OSError as error:
            raise AttestationPublishError("Attestation no-replace publish failed") from error
        published = True
        if fault == "temp_unlink":
            # The fault is injected after the temp has been safely removed so
            # the final object remains complete and no ambiguous second name
            # is left behind.
            os.unlink(temporary, dir_fd=fd)
            raise AttestationPublishError(
                "injected temporary unlink error",
                code="uncertain",
            )
        try:
            os.unlink(temporary, dir_fd=fd)
        except OSError as error:
            raise AttestationPublishError(
                "published Attestation temporary unlink is uncertain",
                code="uncertain",
            ) from error
        if fault == "directory_fsync":
            raise AttestationPublishError(
                "Attestation publish durability is uncertain",
                code="uncertain",
            )
        try:
            os.fsync(fd)
        except OSError as error:
            raise AttestationPublishError(
                "Attestation publish durability is uncertain",
                code="uncertain",
            ) from error
        if fault == "stdout":
            raise AttestationPublishError(
                "Attestation output reporting is uncertain",
                code="uncertain",
            )
        try:
            final_fd = os.open(
                ATTESTATION_NAME,
                os.O_RDONLY
                | getattr(os, "O_CLOEXEC", 0)
                | getattr(os, "O_NOFOLLOW", 0),
                dir_fd=fd,
            )
        except OSError as error:
            raise AttestationPublishError(
                "published Attestation cannot be reopened",
                code="uncertain",
            ) from error
        try:
            _assert_final(final_fd, len(raw))
            observed = os.read(final_fd, len(raw) + 1)
        finally:
            os.close(final_fd)
        if observed != raw:
            raise AttestationPublishError(
                "published Attestation bytes drifted",
                code="uncertain",
            )
        return {
            "name": ATTESTATION_NAME,
            "payload_digest": digest,
            "byte_count": len(raw),
            "commit_state": "committed",
        }
    except AttestationPublishError:
        if not published:
            try:
                os.unlink(temporary, dir_fd=fd)
            except FileNotFoundError:
                pass
            except OSError as error:
                raise AttestationPublishError(
                    "pre-commit failure left an unsafe temporary object",
                    code="uncertain",
                ) from error
        raise
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        os.close(fd)


__all__ = ["ATTESTATION_NAME", "AttestationPublishError", "publish_g10_attestation"]
