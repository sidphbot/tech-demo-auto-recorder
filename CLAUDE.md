# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
# Install (editable, with dev deps)
pip install -e ".[dev]"

# Run tests (unit only, no X11 needed)
python3 -m pytest tests/ -v -m "not integration"

# Run all tests (needs X11 display, tmux, xdotool, ffmpeg)
python3 -m pytest tests/ -v

# Run a single test
python3 -m pytest tests/test_models/test_actions.py::test_terminal_run_defaults -v

# CLI commands
tech-demo check                              # verify system deps
tech-demo validate workflows/examples/hello_world.yaml
tech-demo run --dry-run workflows/examples/hello_world.yaml
tech-demo run workflows/examples/hello_world.yaml
tech-demo schema                             # print JSON schema for IDE autocomplete
tech-demo init -o my_demo.yaml               # generate starter workflow
```

## Architecture

**Action dispatch flow**: YAML → Pydantic discriminated union (on `action` field) → `get_handler(action_name)` from registry → `handler.validate_preconditions()` → `handler.execute()`.

**Key patterns**:

- **Discriminated union** (`models/actions.py`): Each action class has `action: Literal["terminal.run"]` etc. Pydantic routes to the correct class via `Field(discriminator="action")`. Use `TypeAdapter(Action).validate_python()` to test.
- **Handler registry** (`actions/base.py`): `@register("action.name")` decorator stores handler classes in `_REGISTRY` dict. Handlers are stateless—instantiated fresh for each action. All mutable state lives in `RunContext`.
- **RunContext** (`engine/context.py`): Dataclass passed to every handler holding `tmux_sessions` dict, `active_window`, `recorder`, and `variables`. Handlers read/write this for cross-action state.
- **Runner** (`engine/runner.py`): `load_workflow()` parses YAML → Pydantic. `run_workflow()` iterates segments/actions, wraps all handler exceptions in `ActionExecutionError` with segment name and step index.

**Exception hierarchy** (`errors.py`): `TechDemoError` base → `WorkflowValidationError`, `SystemRequirementError`, `ActionExecutionError` (with subtypes `TerminalTimeoutError`, `WindowNotFoundError`), `RecordingError`, `PreflightError`. Never bare `except Exception: pass`.

**Terminal control**: All terminal actions go through tmux named sessions (never raw subprocess). Sessions tracked in `ctx.tmux_sessions`. Pane content captured via `tmux capture-pane`.

**Recording**: ffmpeg x11grab wrapper. Pause/resume via SIGSTOP/SIGCONT on ffmpeg process.

## Development Rules

- New action handlers: create model class with `Literal` action field in `models/actions.py`, add to `Action` union, create handler with `@register("action.name")` in appropriate `actions/` file
- Use tenacity `@retry` for transient failures (window focus, terminal expect)
- GUI control via xdotool subprocess calls
- Integration tests requiring X11/tmux: mark with `@pytest.mark.integration`
- Test fixtures in `tests/conftest.py`: `minimal_workflow_dict` and `minimal_workflow`

## Workflow YAML Schema

```yaml
name: string (required)
description: string
version: 1
settings:
  display: ":0"
  resolution: "1920x1080"
  framerate: 30
  output_dir: "./output"
  output_filename: "demo.mp4"
  shell: "/bin/bash"
  recording_mode: "full_screen"  # or "window"
  target_window: null

segments:
  - name: string (required)
    description: string
    actions: [Action...]
```

**Available actions**:

| Action | Key Fields | Layer |
|--------|-----------|-------|
| `terminal.open` | `session_name`, `working_dir` | CLI |
| `terminal.run` | `session`, `command`, `expect_output`, `timeout` | CLI |
| `terminal.type` | `session`, `text`, `keystroke_delay_ms`, `send_enter` | CLI |
| `terminal.wait` | `seconds` | CLI |
| `terminal.verify` | `session`, `pattern` (regex), `timeout` | CLI |
| `terminal.close` | `session` | CLI |
| `gui.focus_window` | `window_name` | GUI |
| `gui.navigate_url` | `url`, `browser` | GUI |
| `gui.scroll` | `direction` (up/down), `amount` | GUI |
| `gui.click` | `x`, `y`, `button` (left/right/middle) | GUI |
| `gui.key` | `keys` (xdotool syntax: "ctrl+l") | GUI |
| `gui.wait` | `seconds` | GUI |
| `recording.pause` | — | Recording |
| `recording.resume` | — | Recording |
| `annotate.caption` | `text`, `position` (top/bottom/center), `duration` | Annotation |

**Constraints**:
- Every terminal action (except `open`) must reference a session opened by a prior `terminal.open`
- `terminal.close` should be in a cleanup segment at the end
- Prefer `terminal.type` over `terminal.run` for visual demos (shows typing)
- Use `terminal.run` with `expect_output` for setup commands that must succeed
- `gui.navigate_url` launches the browser—no need for separate `gui.focus_window` first

---

## AI Modes

### Product Mode: Generate Executable Workflows

**Invoke**: "create a workflow for [description]" or "generate a demo workflow"

1. Ask what the user wants to demo (commands, URLs, expected outputs)
2. Output complete, valid workflow YAML conforming to the schema above
3. Use `terminal.type` with `keystroke_delay_ms` for human-like typing
4. Add `terminal.verify` after commands to ensure expected state before proceeding
5. Use `terminal.wait` / `gui.wait` for pacing—demos should breathe
6. Group related actions into named segments with descriptions

### Marketing Mode: Guided Video Planning

**Invoke**: "plan a demo video" or "help me create marketing demo content"

**Phase 1 - Discovery** (ask these questions):
1. What is the product/tool?
2. Who is the target audience?
3. What is the video's goal? (adoption, awareness, fundraising, tutorial)
4. Desired tone? (professional, casual, energetic, technical, minimal)
5. Target length? (30s teaser, 2min overview, 5min deep-dive)
6. Key value propositions to highlight?
7. What should the viewer do after watching?

**Phase 2 - Segment Planning**: Produce a segment plan as a markdown table with columns: #, Segment, Duration, What's Shown, Key Message, Tone. Include exact commands/URLs, pacing notes, narration suggestions, and transition notes.

**Phase 3 - Workflow Generation**: Convert each approved segment into executable workflow YAML. One YAML file per segment (`01_hook.yaml`, `02_problem.yaml`, etc.) so they can be reviewed, recorded, and stitched independently.

**Phase 4 - Stitching Plan**: Provide a script that concatenates segment recordings via `compositor.concatenate_segments()`.
