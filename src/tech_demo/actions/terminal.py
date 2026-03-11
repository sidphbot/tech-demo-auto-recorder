"""Terminal (CLI layer) action handlers using tmux + pexpect."""

import subprocess
import time

import pexpect
from tenacity import retry, stop_after_attempt, wait_exponential

from tech_demo.actions.base import ActionHandler, register
from tech_demo.engine.context import RunContext
from tech_demo.errors import ActionExecutionError, TerminalTimeoutError
from tech_demo.models.actions import (
    TerminalClose,
    TerminalOpen,
    TerminalRun,
    TerminalType,
    TerminalVerify,
    TerminalWait,
)


def _capture_pane(session_name: str) -> str:
    """Capture the current contents of a tmux pane."""
    result = subprocess.run(
        ["tmux", "capture-pane", "-p", "-t", session_name],
        capture_output=True,
        text=True,
        timeout=5,
    )
    return result.stdout


@register("terminal.open")
class TerminalOpenHandler(ActionHandler):
    def execute(self, action: TerminalOpen, ctx: RunContext) -> None:
        name = action.session_name
        subprocess.run(
            [
                "tmux",
                "new-session",
                "-d",
                "-s",
                name,
                "-x",
                "200",
                "-y",
                "50",
            ],
            check=True,
            capture_output=True,
            timeout=5,
        )
        if action.working_dir != "~":
            subprocess.run(
                ["tmux", "send-keys", "-t", name, f"cd {action.working_dir}", "Enter"],
                check=True,
                capture_output=True,
                timeout=5,
            )
            time.sleep(0.3)
        ctx.tmux_sessions[name] = None  # track session existence

    def validate_preconditions(self, action: TerminalOpen, ctx: RunContext) -> None:
        if action.session_name in ctx.tmux_sessions:
            raise ActionExecutionError(
                f"Session '{action.session_name}' already open",
                action_name="terminal.open",
            )


@register("terminal.run")
class TerminalRunHandler(ActionHandler):
    def execute(self, action: TerminalRun, ctx: RunContext) -> None:
        subprocess.run(
            ["tmux", "send-keys", "-t", action.session, action.command, "Enter"],
            check=True,
            capture_output=True,
            timeout=5,
        )
        if action.expect_output:
            self._wait_for_output(action.session, action.expect_output, action.timeout)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=0.5, max=2))
    def _wait_for_output(self, session: str, pattern: str, timeout: float) -> None:
        import re

        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            content = _capture_pane(session)
            if re.search(pattern, content):
                return
            time.sleep(0.3)
        raise TerminalTimeoutError(
            pattern=pattern, timeout=timeout, action_name="terminal.run"
        )

    def validate_preconditions(self, action: TerminalRun, ctx: RunContext) -> None:
        if action.session not in ctx.tmux_sessions:
            raise ActionExecutionError(
                f"Session '{action.session}' not open",
                action_name="terminal.run",
            )


@register("terminal.type")
class TerminalTypeHandler(ActionHandler):
    def execute(self, action: TerminalType, ctx: RunContext) -> None:
        for char in action.text:
            subprocess.run(
                ["tmux", "send-keys", "-t", action.session, "-l", char],
                check=True,
                capture_output=True,
                timeout=5,
            )
            time.sleep(action.keystroke_delay_ms / 1000.0)
        if action.send_enter:
            subprocess.run(
                ["tmux", "send-keys", "-t", action.session, "Enter"],
                check=True,
                capture_output=True,
                timeout=5,
            )

    def validate_preconditions(self, action: TerminalType, ctx: RunContext) -> None:
        if action.session not in ctx.tmux_sessions:
            raise ActionExecutionError(
                f"Session '{action.session}' not open",
                action_name="terminal.type",
            )


@register("terminal.wait")
class TerminalWaitHandler(ActionHandler):
    def execute(self, action: TerminalWait, ctx: RunContext) -> None:
        time.sleep(action.seconds)


@register("terminal.verify")
class TerminalVerifyHandler(ActionHandler):
    def execute(self, action: TerminalVerify, ctx: RunContext) -> None:
        import re

        deadline = time.monotonic() + action.timeout
        while time.monotonic() < deadline:
            content = _capture_pane(action.session)
            if re.search(action.pattern, content):
                return
            time.sleep(0.3)
        raise TerminalTimeoutError(
            pattern=action.pattern,
            timeout=action.timeout,
            action_name="terminal.verify",
        )

    def validate_preconditions(self, action: TerminalVerify, ctx: RunContext) -> None:
        if action.session not in ctx.tmux_sessions:
            raise ActionExecutionError(
                f"Session '{action.session}' not open",
                action_name="terminal.verify",
            )


@register("terminal.close")
class TerminalCloseHandler(ActionHandler):
    def execute(self, action: TerminalClose, ctx: RunContext) -> None:
        subprocess.run(
            ["tmux", "kill-session", "-t", action.session],
            capture_output=True,
            timeout=5,
        )
        ctx.tmux_sessions.pop(action.session, None)
