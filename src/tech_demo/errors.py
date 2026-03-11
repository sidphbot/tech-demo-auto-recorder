"""Custom exception hierarchy for tech-demo."""


class TechDemoError(Exception):
    """Base exception for all tech-demo errors."""


class WorkflowValidationError(TechDemoError):
    """Invalid workflow YAML or schema mismatch."""

    def __init__(self, message: str, path: str | None = None):
        self.path = path
        super().__init__(message)


class SystemRequirementError(TechDemoError):
    """Missing system dependency (ffmpeg, xdotool, display, etc.)."""

    def __init__(self, tool: str, message: str | None = None):
        self.tool = tool
        super().__init__(message or f"Required tool not found: {tool}")


class ActionExecutionError(TechDemoError):
    """An action failed during workflow execution."""

    def __init__(
        self,
        message: str,
        action_name: str,
        segment_name: str | None = None,
        step_index: int | None = None,
    ):
        self.action_name = action_name
        self.segment_name = segment_name
        self.step_index = step_index
        detail = f"[{segment_name or '?'}#{step_index}] {action_name}: {message}"
        super().__init__(detail)


class TerminalTimeoutError(ActionExecutionError):
    """Terminal expect/verify timed out."""

    def __init__(self, pattern: str, timeout: float, **kwargs):
        self.pattern = pattern
        self.timeout = timeout
        super().__init__(
            f"Timed out waiting for pattern '{pattern}' after {timeout}s",
            **kwargs,
        )


class WindowNotFoundError(ActionExecutionError):
    """xdotool could not find the target window."""

    def __init__(self, window_name: str, **kwargs):
        self.window_name = window_name
        super().__init__(f"Window not found: '{window_name}'", **kwargs)


class RecordingError(TechDemoError):
    """ffmpeg recording failed."""

    def __init__(self, message: str, returncode: int | None = None):
        self.returncode = returncode
        super().__init__(message)


class PreflightError(TechDemoError):
    """Pre-flight system checks failed."""

    def __init__(self, failures: list[str]):
        self.failures = failures
        super().__init__(
            "Pre-flight checks failed:\n" + "\n".join(f"  - {f}" for f in failures)
        )
