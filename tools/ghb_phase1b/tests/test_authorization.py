from __future__ import annotations

import inspect
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from typing import Mapping, get_type_hints
from unittest import mock

from tools.ghb_phase1b import authorization
from tools.ghb_phase1b.authority_deployment import (
    AuthorityDeploymentError,
    E4PhasePermit,
    _TestCompletionAuthority,
)
from tools.ghb_phase1b.authorization import AuthorizationError
from tools.ghb_phase1b.external_execution_lock import ExternalExecutionLockError
from tools.ghb_phase1b.tests.test_authorization_packet import (
    DORMANT_E4_VERIFICATION_TIME,
    _dormant_packet_case,
)


class Task12AuthorizationAnchorTests(unittest.TestCase):
    def test_authorization_revalidates_current_anchor_before_issue_or_audit(self) -> None:
        public = getattr(authorization, "issue_e4_first_reservation_permit", None)
        private = getattr(
            authorization, "_issue_e4_first_reservation_permit_for_test", None
        )
        self.assertTrue(callable(public), "missing e4 first-reservation issue entry")
        self.assertTrue(callable(private), "missing private e4 issue test seam")
        self.assertEqual(
            tuple(inspect.signature(public).parameters),
            ("authorization_packet", "validation_context"),
        )
        self.assertEqual(
            tuple(inspect.signature(private).parameters),
            (
                "authorization_packet",
                "validation_context",
                "fixed_root",
                "authority",
                "now_utc",
                "allow_test_seam",
            ),
        )
        self.assertEqual(
            get_type_hints(public),
            {
                "authorization_packet": Mapping[str, object],
                "validation_context": Mapping[str, object],
                "return": E4PhasePermit,
            },
        )
        self.assertEqual(
            get_type_hints(private),
            {
                "authorization_packet": Mapping[str, object],
                "validation_context": Mapping[str, object],
                "fixed_root": Path,
                "authority": _TestCompletionAuthority,
                "now_utc": datetime,
                "allow_test_seam": object,
                "return": E4PhasePermit,
            },
        )
        packet, context, _scope = _dormant_packet_case("canary")
        for forbidden in (
            "fixed_root", "authority", "now_utc", "head", "digest", "verifier",
            "callback",
        ):
            with self.subTest(forbidden=forbidden), self.assertRaises(TypeError):
                public(
                    authorization_packet=packet,
                    validation_context=context,
                    **{forbidden: object()},
                )
        with tempfile.TemporaryDirectory() as raw:
            fixed_root = Path(raw)
            fixed_root.chmod(0o700)
            authority_root = fixed_root / "authority"
            authority_root.mkdir(mode=0o700)
            fake = _TestCompletionAuthority(authority_root)
            effects = {"verify": 0, "issue": 0, "audit": 0}

            def stale(**_values: object) -> object:
                effects["verify"] += 1
                raise AuthorityDeploymentError("stale")

            def forbidden_issue(*_args: object, **_values: object) -> object:
                effects["issue"] += 1
                raise AssertionError("issue ran after stale verifier")

            with mock.patch.object(
                authorization,
                "_verify_current_e4_external_execution_anchor_for_test",
                side_effect=stale,
            ), mock.patch.object(
                fake, "issue_e4_phase_permit", side_effect=forbidden_issue
            ):
                with self.assertRaises(AuthorizationError):
                    private(
                        authorization_packet=packet,
                        validation_context=context,
                        fixed_root=fixed_root,
                        authority=fake,
                        now_utc=DORMANT_E4_VERIFICATION_TIME,
                        allow_test_seam=True,
                    )
            self.assertEqual(effects, {"verify": 1, "issue": 0, "audit": 0})
        with mock.patch.object(
            authorization, "configured_e4_fixed_root"
        ) as root_provider, mock.patch.object(
            authorization, "verify_current_e4_external_execution_anchor"
        ) as verifier, mock.patch.object(
            authorization, "issue_e4_phase_permit"
        ) as issue:
            with self.assertRaisesRegex(
                ExternalExecutionLockError, "^generation-execution-locked$"
            ):
                public(authorization_packet=packet, validation_context=context)
            root_provider.assert_not_called()
            verifier.assert_not_called()
            issue.assert_not_called()


if __name__ == "__main__":
    unittest.main()
