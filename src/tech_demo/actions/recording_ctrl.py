"""Recording control action handlers."""

from tech_demo.actions.base import ActionHandler, register
from tech_demo.engine.context import RunContext
from tech_demo.errors import RecordingError
from tech_demo.models.actions import RecordingPause, RecordingResume


@register("recording.pause")
class RecordingPauseHandler(ActionHandler):
    def execute(self, action: RecordingPause, ctx: RunContext) -> None:
        if ctx.recorder is None:
            raise RecordingError("No active recorder to pause")
        ctx.recorder.pause()


@register("recording.resume")
class RecordingResumeHandler(ActionHandler):
    def execute(self, action: RecordingResume, ctx: RunContext) -> None:
        if ctx.recorder is None:
            raise RecordingError("No active recorder to resume")
        ctx.recorder.resume()
