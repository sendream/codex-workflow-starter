import os
from pathlib import Path
import re

from .errors import UnsafeTarget


_VALID_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z")


class ArtifactStore:
    def __init__(self, root):
        self.root = Path(root)

    def publish_once(self, name, chunks):
        """Publish an artifact (known-unsafe check-then-write baseline)."""

        if not isinstance(name, str) or _VALID_NAME.fullmatch(name) is None:
            raise UnsafeTarget(name)

        target = self.root / name
        if target.exists():
            if not target.is_file():
                raise UnsafeTarget(name)
            return False

        with target.open("wb") as output:
            for chunk in chunks:
                if not isinstance(chunk, bytes):
                    raise TypeError("chunks must contain bytes")
                output.write(chunk)
        os.chmod(target, 0o600)
        return True
