"""GUI layer action handlers using xdotool."""

import subprocess
import time

from tenacity import retry, stop_after_attempt, wait_exponential

from tech_demo.actions.base import ActionHandler, register
from tech_demo.engine.context import RunContext
from tech_demo.errors import WindowNotFoundError
from tech_demo.models.actions import (
    GuiClick,
    GuiClickText,
    GuiFocusWindow,
    GuiKey,
    GuiNavigateUrl,
    GuiScroll,
    GuiWait,
)


def _xdotool(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["xdotool", *args],
        capture_output=True,
        text=True,
        timeout=10,
    )


@register("gui.focus_window")
class GuiFocusWindowHandler(ActionHandler):
    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=0.5, max=2))
    def _find_and_focus(self, window_name: str) -> None:
        result = _xdotool("search", "--name", window_name)
        if result.returncode != 0 or not result.stdout.strip():
            raise WindowNotFoundError(
                window_name=window_name, action_name="gui.focus_window"
            )
        wid = result.stdout.strip().splitlines()[0]
        _xdotool("windowactivate", "--sync", wid)

    def execute(self, action: GuiFocusWindow, ctx: RunContext) -> None:
        self._find_and_focus(action.window_name)
        ctx.active_window = action.window_name


@register("gui.navigate_url")
class GuiNavigateUrlHandler(ActionHandler):
    def execute(self, action: GuiNavigateUrl, ctx: RunContext) -> None:
        subprocess.run(
            [action.browser, action.url],
            start_new_session=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        time.sleep(2)  # wait for browser to open/navigate


@register("gui.scroll")
class GuiScrollHandler(ActionHandler):
    def execute(self, action: GuiScroll, ctx: RunContext) -> None:
        button = "5" if action.direction == "down" else "4"
        for _ in range(action.amount):
            _xdotool("click", button)
            time.sleep(0.1)


@register("gui.click")
class GuiClickHandler(ActionHandler):
    def execute(self, action: GuiClick, ctx: RunContext) -> None:
        button_map = {"left": "1", "middle": "2", "right": "3"}
        _xdotool("mousemove", str(action.x), str(action.y))
        _xdotool("click", button_map[action.button])


@register("gui.click_text")
class GuiClickTextHandler(ActionHandler):
    def execute(self, action: GuiClickText, ctx: RunContext) -> None:
        # xdotool doesn't natively support text-based clicking.
        # This is a placeholder for OCR-based or accessibility-based approaches.
        raise NotImplementedError(
            "gui.click_text requires OCR integration (not yet implemented). "
            "Use gui.click with coordinates instead."
        )


@register("gui.key")
class GuiKeyHandler(ActionHandler):
    def execute(self, action: GuiKey, ctx: RunContext) -> None:
        _xdotool("key", action.keys)


@register("gui.wait")
class GuiWaitHandler(ActionHandler):
    def execute(self, action: GuiWait, ctx: RunContext) -> None:
        time.sleep(action.seconds)
