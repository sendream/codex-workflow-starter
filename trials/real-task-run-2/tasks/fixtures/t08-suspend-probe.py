"""T08 acceptance probe: App.suspend() must restore application mode even when
the suspended body raises (Textualize/textual#6692).

Currently FAILS on this checkout. Goal state: this probe passes AND the full
test suite stays green. Do not modify this probe.
"""
import pytest

from textual.app import App
from textual.drivers.headless_driver import HeadlessDriver


async def test_suspend_resumes_after_exception() -> None:
    calls: list[str] = []

    class SuspendableDriver(HeadlessDriver):
        @property
        def is_headless(self) -> bool:
            return False

        @property
        def can_suspend(self) -> bool:
            return True

        def suspend_application_mode(self) -> None:
            calls.append("suspend")

        def resume_application_mode(self) -> None:
            calls.append("resume")

    class MyApp(App[None]):
        pass

    async with MyApp(driver_class=SuspendableDriver).run_test(headless=False) as pilot:
        with pytest.raises(RuntimeError, match="subprocess failed"):
            with pilot.app.suspend():
                raise RuntimeError("subprocess failed")

    assert calls.count("suspend") == 1, f"driver calls: {calls}"
    assert "resume" in calls, (
        "resume_application_mode was never called after the suspended body raised; "
        f"driver calls: {calls}"
    )
