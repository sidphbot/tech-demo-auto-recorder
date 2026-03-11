"""Pre-flight system checks."""

import shutil
import subprocess

from tech_demo.errors import PreflightError


def check_tool(name: str, path: str | None = None) -> str | None:
    """Return None if tool is available, or an error message."""
    resolved = shutil.which(path or name)
    if resolved is None:
        return f"{name} not found (looked for '{path or name}')"
    return None


def check_display() -> str | None:
    """Check if an X11 display is available."""
    import os

    display = os.environ.get("DISPLAY")
    if not display:
        return "No DISPLAY environment variable set (X11 required for recording)"
    return None


def check_tmux_available() -> str | None:
    """Check if tmux can start a session."""
    try:
        result = subprocess.run(
            ["tmux", "-V"], capture_output=True, text=True, timeout=5
        )
        if result.returncode != 0:
            return f"tmux check failed: {result.stderr}"
    except FileNotFoundError:
        return "tmux not found"
    return None


def run_preflight(
    *, require_display: bool = True, require_ffmpeg: bool = True
) -> None:
    """Run all pre-flight checks. Raises PreflightError on failure."""
    failures = []

    for tool in ["tmux", "xdotool"]:
        err = check_tool(tool)
        if err:
            failures.append(err)

    if require_ffmpeg:
        err = check_tool("ffmpeg")
        if err:
            failures.append(err)

    if require_display:
        err = check_display()
        if err:
            failures.append(err)

    err = check_tmux_available()
    if err:
        failures.append(err)

    if failures:
        raise PreflightError(failures)
