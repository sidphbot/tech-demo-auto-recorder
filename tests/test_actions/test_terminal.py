"""Tests for terminal action handlers."""

import pytest

from tech_demo.actions.base import get_handler
from tech_demo.actions.terminal import TerminalOpenHandler
from tech_demo.engine.context import RunContext
from tech_demo.errors import ActionExecutionError
from tech_demo.models.actions import TerminalClose, TerminalOpen, TerminalWait


class TestHandlerRegistry:
    def test_terminal_open_registered(self):
        handler = get_handler("terminal.open")
        assert isinstance(handler, TerminalOpenHandler)

    def test_unknown_handler(self):
        from tech_demo.errors import TechDemoError

        with pytest.raises(TechDemoError, match="No handler registered"):
            get_handler("nonexistent.action")


class TestTerminalOpenPreconditions:
    def test_rejects_duplicate_session(self):
        ctx = RunContext()
        ctx.tmux_sessions["demo"] = None
        handler = TerminalOpenHandler()
        action = TerminalOpen(action="terminal.open", session_name="demo")
        with pytest.raises(ActionExecutionError, match="already open"):
            handler.validate_preconditions(action, ctx)


class TestTerminalWait:
    @pytest.mark.integration
    def test_wait_handler(self):
        handler = get_handler("terminal.wait")
        ctx = RunContext()
        action = TerminalWait(action="terminal.wait", seconds=0.01)
        handler.execute(action, ctx)  # should not raise
