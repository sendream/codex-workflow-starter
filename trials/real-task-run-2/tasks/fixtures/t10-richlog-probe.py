"""T10 acceptance probe: RichLog horizontal extent must shrink when the widest
line is trimmed out by max_lines (Textualize/textual#6699 "ghost scrollbar").

Currently FAILS on this checkout. Goal state: this probe passes AND the full
test suite stays green. Do not modify this probe.
"""
from textual.app import App, ComposeResult
from textual.widgets import RichLog


class ProbeApp(App[None]):
    def compose(self) -> ComposeResult:
        yield RichLog(max_lines=2)


async def test_virtual_width_shrinks_after_trim() -> None:
    async with ProbeApp().run_test(size=(40, 10)) as pilot:
        log = pilot.app.query_one(RichLog)
        log.write("X" * 300)
        await pilot.pause()
        assert log.virtual_size.width >= 300, "probe setup: wide line not registered"
        log.write("short-1")
        log.write("short-2")  # max_lines=2 trims the wide line out of the buffer
        await pilot.pause()
        width = log.virtual_size.width
        assert width < 300, (
            f"virtual width is still {width} after the 300-cell line left the "
            "buffer; the scrollbar allows scrolling into empty space"
        )
