from __future__ import annotations

import subprocess
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import MappingProxyType
from unittest import mock

import tools.ghb_phase1b as package
from tools.ghb_phase1b import coordinator, execution_ledger, live_boundary, materials


FORMAL_DENIAL = "formal-disabled-this-round"
E4 = "ghb-stage-d-g10-gpt-5p6-sol-high-e4"


def formal_packet() -> dict[str, object]:
    """Inert packet shell: the execution deny must precede pure validation."""

    return {
        "authorization_phase": "formal",
        "experiment_generation": E4,
    }


def coordinator_manifest() -> dict[str, object]:
    return {"suite_generation": "ghb-calibration-v2-g10", "trial_cap": 120}


def formal_permit() -> live_boundary.LiveRunPermit:
    now = datetime.now(timezone.utc).replace(microsecond=0)
    boundary = MappingProxyType(
        {
            "authorization_phase": "formal",
            "authorization_valid_from_utc": (now - timedelta(minutes=1)).isoformat(),
            "authorization_expires_at_utc": (now + timedelta(minutes=1)).isoformat(),
            "experiment_generation": E4,
            "implementation_commit": "0" * 40,
            "runtime_commit": "0" * 40,
            "stage_d_source_digest": "sha256:" + "a" * 64,
        }
    )
    return live_boundary.LiveRunPermit(
        boundary=boundary,
        boundary_digest=live_boundary._canonical_digest(dict(boundary)),
        manifest_digest="sha256:" + "b" * 64,
        source_commit="0" * 40,
        stage_d_source_digest="sha256:" + "a" * 64,
        preflight_digest="sha256:" + "c" * 64,
        _seal=live_boundary._PERMIT_SEAL,
    )


class FormalHardDenyTests(unittest.TestCase):
    def test_formal_deny_precedes_exact_historical_boundary_after_public_alias_moves(self) -> None:
        historical_boundary = getattr(
            live_boundary, "validate_historical_e3_live_boundary_v1", None
        )
        historical_runner = getattr(
            coordinator, "run_historical_e3_screen_locked_v1", None
        )
        self.assertTrue(callable(historical_boundary), "missing exact historical boundary API")
        self.assertTrue(callable(historical_runner), "missing exact historical runner API")
        with mock.patch.object(
            live_boundary,
            "validate_authorization_packet",
            side_effect=AssertionError("formal deny called public packet validator"),
            create=True,
        ), mock.patch.object(
            live_boundary,
            "validate_manifest",
            side_effect=AssertionError("formal deny called public manifest validator"),
            create=True,
        ), self.assertRaisesRegex(
            live_boundary.LiveBoundaryError, f"^{FORMAL_DENIAL}$"
        ):
            historical_boundary(
                manifest={}, authorization_packet=formal_packet(), adapter_argv=()
            )

    def test_e4_phase_permit_protocol_does_not_create_a_formal_entrypoint(self) -> None:
        with self.assertRaises(coordinator.CoordinatorError) as raised:
            coordinator.run_formal(
                manifest=coordinator_manifest(),
                adapter=object(),  # type: ignore[arg-type]
                output_root=Path("/tmp/unused-stage-d-formal"),
            )
        self.assertEqual(str(raised.exception), FORMAL_DENIAL)

    def test_run_formal_denies_before_bundle_adapter_ledger_and_process(self) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            screen_root = root / "screen"
            screen_root.mkdir()
            (screen_root / "report.json").write_text("{}\n", encoding="utf-8")
            with mock.patch.object(
                coordinator, "_validate_manifest"
            ) as manifest_spy, mock.patch.object(
                coordinator, "_adapter_boundary", return_value=None
            ) as boundary_spy, mock.patch.object(
                coordinator, "_validate_screen_binding"
            ) as bundle_spy, mock.patch.object(
                coordinator, "_run_schedule"
            ) as adapter_spy, mock.patch.object(
                coordinator.AuthorizedCommandAdapter, "_begin_live_execution"
            ) as adapter_begin_spy, mock.patch.object(
                execution_ledger, "reserve_attempt"
            ) as ledger_spy, mock.patch.object(
                subprocess, "Popen"
            ) as popen_spy:
                with self.assertRaisesRegex(
                    coordinator.CoordinatorError, f"^{FORMAL_DENIAL}$"
                ):
                    coordinator.run_formal(
                        manifest=coordinator_manifest(),
                        adapter=object(),
                        output_root=root,
                    )

            manifest_spy.assert_not_called()
            boundary_spy.assert_not_called()
            bundle_spy.assert_not_called()
            adapter_spy.assert_not_called()
            adapter_begin_spy.assert_not_called()
            ledger_spy.assert_not_called()
            popen_spy.assert_not_called()
            self.assertFalse((root / "formal").exists())

    def test_run_authorized_formal_denies_before_lock_permit_adapter_and_process(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as raw:
            root = Path(raw)
            with mock.patch.object(
                coordinator, "assert_generation_execution_allowed"
            ) as generation_spy, mock.patch.object(
                coordinator, "authorize_live_run"
            ) as permit_spy, mock.patch.object(
                coordinator, "CommandAdapter"
            ) as adapter_spy, mock.patch.object(
                coordinator, "AuthorizedCommandAdapter"
            ) as authorized_adapter_spy, mock.patch.object(
                execution_ledger, "reserve_attempt"
            ) as ledger_spy, mock.patch.object(
                subprocess, "Popen"
            ) as popen_spy:
                with self.assertRaisesRegex(
                    coordinator.CoordinatorError, f"^{FORMAL_DENIAL}$"
                ):
                    coordinator.run_authorized_formal(
                        manifest=coordinator_manifest(),
                        review={},
                        authorization_packet=formal_packet(),
                        frozen=None,  # type: ignore[arg-type]
                        source_root=root,
                        adapter_argv=("/usr/bin/false",),
                        output_root=root / "output",
                        projection_factory=lambda *_args: b"unused",
                        evaluation_factory=lambda *_args: None,  # type: ignore[arg-type]
                    )

            generation_spy.assert_not_called()
            permit_spy.assert_not_called()
            adapter_spy.assert_not_called()
            authorized_adapter_spy.assert_not_called()
            ledger_spy.assert_not_called()
            popen_spy.assert_not_called()
            self.assertFalse((root / "output").exists())

    def test_live_boundary_formal_selectors_deny_before_validation_or_consumption(
        self,
    ) -> None:
        packet = formal_packet()
        with mock.patch.object(
            live_boundary, "validate_historical_e3_authorization_packet_v1"
        ) as packet_spy, mock.patch.object(
            live_boundary, "validate_historical_e3_manifest_v1"
        ) as manifest_spy:
            with self.assertRaisesRegex(
                live_boundary.LiveBoundaryError, f"^{FORMAL_DENIAL}$"
            ):
                live_boundary.validate_historical_e3_live_boundary_v1(
                    manifest={},
                    authorization_packet=packet,
                    adapter_argv=(),
                )
        packet_spy.assert_not_called()
        manifest_spy.assert_not_called()

        with mock.patch.object(
            live_boundary, "assert_generation_execution_allowed"
        ) as generation_spy, mock.patch.object(
            live_boundary, "validate_historical_e3_live_boundary_v1"
        ) as boundary_spy, mock.patch.object(
            live_boundary, "validate_historical_e3_manifest_v1"
        ) as manifest_spy:
            with self.assertRaisesRegex(
                live_boundary.LiveBoundaryError, f"^{FORMAL_DENIAL}$"
            ):
                live_boundary.authorize_live_run(
                    manifest={},
                    authorization_packet=packet,
                    review={},
                    frozen=None,  # type: ignore[arg-type]
                    source_root=Path.cwd(),
                    adapter_argv=(),
                )
        generation_spy.assert_not_called()
        boundary_spy.assert_not_called()
        manifest_spy.assert_not_called()

        with mock.patch.object(
            live_boundary, "assert_live_permit_active"
        ) as verify_spy, mock.patch.object(
            execution_ledger, "reserve_attempt"
        ) as ledger_spy, mock.patch.object(
            subprocess, "Popen"
        ) as popen_spy:
            with self.assertRaisesRegex(
                live_boundary.LiveBoundaryError, f"^{FORMAL_DENIAL}$"
            ):
                live_boundary.consume_live_permit(formal_permit(), phase="formal")
        verify_spy.assert_not_called()
        ledger_spy.assert_not_called()
        popen_spy.assert_not_called()

    def test_materials_operator_phase_denies_before_host_validation(self) -> None:
        self.assertTrue(
            hasattr(materials, "validate_operator_materials"),
            "materials operator phase selector is missing",
        )
        validate_operator_materials = materials.validate_operator_materials
        with mock.patch.object(materials, "_validate_materials") as runtime_spy:
            with self.assertRaisesRegex(
                materials.MaterialsError, f"^{FORMAL_DENIAL}$"
            ):
                validate_operator_materials({}, authorization_phase="formal")
        runtime_spy.assert_not_called()

    def test_executable_formal_helpers_are_not_public_exports(self) -> None:
        self.assertNotIn("run_formal", coordinator.__all__)
        self.assertNotIn("run_authorized_formal", coordinator.__all__)
        self.assertFalse(hasattr(package, "run_formal"))
        self.assertFalse(hasattr(package, "run_authorized_formal"))


if __name__ == "__main__":
    unittest.main()
