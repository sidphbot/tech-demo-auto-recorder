"""Runtime context passed between action handlers during execution."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import pexpect

if TYPE_CHECKING:
    from tech_demo.recording.recorder import Recorder


@dataclass
class RunContext:
    """Mutable state shared across actions within a workflow run."""

    tmux_sessions: dict[str, pexpect.spawn] = field(default_factory=dict)
    active_window: str | None = None
    recorder: Recorder | None = None
    variables: dict[str, str] = field(default_factory=dict)

    def cleanup(self) -> None:
        """Kill all tmux sessions and stop recording."""
        import subprocess

        for session_name in list(self.tmux_sessions):
            try:
                subprocess.run(
                    ["tmux", "kill-session", "-t", session_name],
                    capture_output=True,
                    timeout=5,
                )
            except Exception:
                pass
        self.tmux_sessions.clear()

        if self.recorder is not None:
            try:
                self.recorder.stop()
            except Exception:
                pass
