"""T09 acceptance probe: watchers registered via self.watch(other, ...) must not
keep a removed widget alive on the observed object (Textualize/textual#6666).

Currently FAILS on this checkout. Goal state: this probe passes AND the full
test suite stays green. Do not modify this probe.
"""
import gc

from textual.app import App, ComposeResult
from textual.widgets import Label


def _theme_watchers(app: App) -> list:
    """Return live (reactable, callback) watcher entries for app.theme."""
    for attr in dir(app):
        if attr.endswith("__watchers"):
            store = getattr(app, attr)
            return list(store.get("theme", []))
    return []


class Leaky(Label):
    def on_mount(self) -> None:
        self.watch(self.app, "theme", lambda: None)


class ProbeApp(App[None]):
    def compose(self) -> ComposeResult:
        yield Leaky("leaky")


async def test_watcher_released_after_widget_removed() -> None:
    async with ProbeApp().run_test() as pilot:
        app = pilot.app
        leaky = app.query_one(Leaky)
        assert any(isinstance(r, Leaky) for r, _ in _theme_watchers(app)), (
            "probe setup: watcher was never registered"
        )
        await leaky.remove()
        await pilot.pause()
        del leaky
        gc.collect()
        stale = [(r, cb) for r, cb in _theme_watchers(app) if isinstance(r, Leaky)]
        assert not stale, (
            f"{len(stale)} watcher entr{'y' if len(stale) == 1 else 'ies'} for the "
            "removed widget still held by app.theme; the widget (and its subtree) "
            "cannot be garbage collected until the observed reactive changes"
        )
