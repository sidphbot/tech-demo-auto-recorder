"""CLI entry point using Typer."""

from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from tech_demo import __version__

app = typer.Typer(
    name="tech-demo",
    help="Programmatic tech demo video maker from workflow definitions.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def run(
    workflow: Path = typer.Argument(..., help="Path to workflow YAML file"),
    dry_run: bool = typer.Option(False, "--dry-run", help="Validate and log actions without executing"),
):
    """Execute a workflow and record a demo video."""
    from tech_demo.engine.runner import load_workflow, run_workflow
    from tech_demo.validation.checker import run_preflight

    try:
        if not dry_run:
            run_preflight()
        wf = load_workflow(workflow)
        console.print(f"[bold]Running:[/bold] {wf.name}")
        run_workflow(wf, dry_run=dry_run)
        if dry_run:
            console.print("[green]Dry run complete. Workflow is valid.[/green]")
        else:
            output = Path(wf.settings.output_dir) / wf.settings.output_filename
            console.print(f"[green]Done![/green] Output: {output}")
    except Exception as e:
        console.print(f"[red]Error:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def validate(
    workflow: Path = typer.Argument(..., help="Path to workflow YAML file"),
):
    """Validate a workflow YAML file without executing it."""
    from tech_demo.engine.runner import load_workflow

    try:
        wf = load_workflow(workflow)
        console.print(f"[green]Valid workflow:[/green] {wf.name}")
        console.print(f"  Segments: {len(wf.segments)}")
        total_actions = sum(len(s.actions) for s in wf.segments)
        console.print(f"  Total actions: {total_actions}")
    except Exception as e:
        console.print(f"[red]Validation failed:[/red] {e}")
        raise typer.Exit(1)


@app.command()
def check():
    """Run pre-flight system checks."""
    from tech_demo.validation.checker import (
        check_display,
        check_tmux_available,
        check_tool,
    )

    table = Table(title="System Checks")
    table.add_column("Check", style="bold")
    table.add_column("Status")

    checks = {
        "tmux": check_tool("tmux"),
        "xdotool": check_tool("xdotool"),
        "ffmpeg": check_tool("ffmpeg"),
        "X11 Display": check_display(),
        "tmux session": check_tmux_available(),
    }

    all_ok = True
    for name, err in checks.items():
        if err:
            table.add_row(name, f"[red]FAIL[/red] {err}")
            all_ok = False
        else:
            table.add_row(name, "[green]OK[/green]")

    console.print(table)
    if not all_ok:
        raise typer.Exit(1)


@app.command()
def schema():
    """Print the JSON schema for workflow files."""
    import json

    from tech_demo.models.workflow import Workflow

    console.print(json.dumps(Workflow.model_json_schema(), indent=2))


@app.command()
def init(
    output: Path = typer.Option("workflow.yaml", "--output", "-o", help="Output file path"),
):
    """Generate a starter workflow YAML file."""
    starter = """\
name: "My Demo"
description: "A demo video showing off my project"
version: 1

settings:
  resolution: "1920x1080"
  framerate: 30
  output_dir: "./output"
  output_filename: "demo.mp4"

segments:
  - name: "intro"
    description: "Show the CLI"
    actions:
      - action: "terminal.open"
        session_name: "demo"

      - action: "terminal.type"
        session: "demo"
        text: "echo Hello, World!"
        keystroke_delay_ms: 80

      - action: "terminal.wait"
        seconds: 2.0

      - action: "terminal.close"
        session: "demo"
"""
    if output.exists():
        console.print(f"[yellow]File already exists:[/yellow] {output}")
        raise typer.Exit(1)
    output.write_text(starter)
    console.print(f"[green]Created:[/green] {output}")


@app.command()
def version():
    """Print the version."""
    console.print(f"tech-demo v{__version__}")


if __name__ == "__main__":
    app()
