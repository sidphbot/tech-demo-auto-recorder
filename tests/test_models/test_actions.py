"""Tests for action model validation and discriminated union."""

import pytest
from pydantic import TypeAdapter, ValidationError

from tech_demo.models.actions import (
    Action,
    GuiClick,
    GuiScroll,
    TerminalOpen,
    TerminalRun,
    TerminalType,
)

ActionAdapter = TypeAdapter(Action)


class TestActionDiscriminator:
    def test_terminal_open(self):
        action = ActionAdapter.validate_python(
            {"action": "terminal.open", "session_name": "demo"}
        )
        assert isinstance(action, TerminalOpen)
        assert action.session_name == "demo"

    def test_terminal_run(self):
        action = ActionAdapter.validate_python(
            {"action": "terminal.run", "command": "ls -la", "session": "demo"}
        )
        assert isinstance(action, TerminalRun)
        assert action.command == "ls -la"
        assert action.timeout == 30.0

    def test_terminal_type_defaults(self):
        action = ActionAdapter.validate_python(
            {"action": "terminal.type", "text": "hello"}
        )
        assert isinstance(action, TerminalType)
        assert action.keystroke_delay_ms == 80
        assert action.send_enter is True

    def test_gui_click(self):
        action = ActionAdapter.validate_python(
            {"action": "gui.click", "x": 100, "y": 200}
        )
        assert isinstance(action, GuiClick)
        assert action.button == "left"

    def test_gui_scroll(self):
        action = ActionAdapter.validate_python(
            {"action": "gui.scroll", "direction": "up", "amount": 10}
        )
        assert isinstance(action, GuiScroll)

    def test_invalid_action_type(self):
        with pytest.raises(ValidationError):
            ActionAdapter.validate_python({"action": "invalid.action"})

    def test_missing_required_field(self):
        with pytest.raises(ValidationError):
            ActionAdapter.validate_python({"action": "terminal.run"})  # missing command


class TestYamlRoundtrip:
    def test_action_to_dict_and_back(self):
        original = TerminalRun(
            action="terminal.run",
            session="demo",
            command="echo hi",
            expect_output="hi",
            timeout=5.0,
        )
        data = original.model_dump()
        restored = ActionAdapter.validate_python(data)
        assert isinstance(restored, TerminalRun)
        assert restored.command == "echo hi"
        assert restored.expect_output == "hi"
