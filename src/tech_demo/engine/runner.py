"""Workflow orchestrator: loads, validates, and executes workflows."""

from pathlib import Path

import structlog
import yaml

from tech_demo.actions.base import get_handler
from tech_demo.engine.context import RunContext
from tech_demo.errors import ActionExecutionError, WorkflowValidationError
from tech_demo.models.workflow import Workflow
from tech_demo.recording.recorder import Recorder

logger = structlog.get_logger()


def load_workflow(path: str | Path) -> Workflow:
    """Parse and validate a workflow YAML file."""
    path = Path(path)
    if not path.exists():
        raise WorkflowValidationError(f"File not found: {path}", path=str(path))

    try:
        raw = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise WorkflowValidationError(f"Invalid YAML: {e}", path=str(path)) from e

    if not isinstance(raw, dict):
        raise WorkflowValidationError("Workflow must be a YAML mapping", path=str(path))

    try:
        return Workflow.model_validate(raw)
    except Exception as e:
        raise WorkflowValidationError(str(e), path=str(path)) from e


def run_workflow(workflow: Workflow, *, dry_run: bool = False) -> None:
    """Execute a validated workflow."""
    ctx = RunContext()
    output_dir = Path(workflow.settings.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / workflow.settings.output_filename

    recorder = Recorder(
        display=workflow.settings.display,
        resolution=workflow.settings.resolution,
        framerate=workflow.settings.framerate,
        output_path=str(output_path),
    )
    ctx.recorder = recorder

    logger.info("starting_workflow", name=workflow.name, segments=len(workflow.segments))

    if not dry_run:
        recorder.start()

    try:
        for seg_idx, segment in enumerate(workflow.segments):
            logger.info("starting_segment", name=segment.name, index=seg_idx)
            for step_idx, action in enumerate(segment.actions):
                action_name = action.action
                logger.debug(
                    "executing_action",
                    action=action_name,
                    segment=segment.name,
                    step=step_idx,
                )
                if dry_run:
                    continue

                handler = get_handler(action_name)
                try:
                    handler.validate_preconditions(action, ctx)
                    handler.execute(action, ctx)
                except ActionExecutionError:
                    raise
                except Exception as e:
                    raise ActionExecutionError(
                        str(e),
                        action_name=action_name,
                        segment_name=segment.name,
                        step_index=step_idx,
                    ) from e
    finally:
        if not dry_run:
            recorder.stop()
        ctx.cleanup()

    logger.info("workflow_complete", output=str(output_path))
