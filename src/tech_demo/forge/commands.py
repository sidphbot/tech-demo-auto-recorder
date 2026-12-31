"""Run caller-selected CLI checks in rootless Podman with a read-only Git snapshot."""

import json
import re
import subprocess as sp
import tempfile
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from .source import git, revision


class Step(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    heading: str = Field(min_length=1, max_length=100)
    argv: list[str] = Field(min_length=1, max_length=24)
    expect: str = Field(min_length=1, max_length=140)
    status: int = Field(default=0, ge=0, le=124)
    narration: str | None = Field(default=None, min_length=1, max_length=160)


def snapshot(repo, head, dest):
    rows = git(repo, "ls-tree", "-rlz", head, raw=True).split(b"\0")
    total = 0
    if len(rows) > 2001:
        raise ValueError("CLI snapshot exceeds 2000 files")
    for row in filter(None, rows):
        meta, raw = row.split(b"\t", 1)
        mode, kind, oid, size = meta.split()
        if mode not in (b"100644", b"100755") or kind != b"blob":
            continue
        path = raw.decode()
        if any(s in ("", ".", "..", ".git") for s in path.split("/")) or "\\" in path:
            raise ValueError("Invalid snapshot path")
        total += int(size)
        if total > 50_000_000:
            raise ValueError("CLI snapshot exceeds 50 MB")
        file = dest / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(git(repo, "cat-file", "blob", oid.decode(), raw=True))
        file.chmod(0o755 if mode == b"100755" else 0o644)


def checked_cli(args):
    if not args.image or not re.fullmatch(
        r"[A-Za-z0-9][A-Za-z0-9._/-]*@sha256:[a-f0-9]{64}", args.image
    ):
        raise ValueError("Pass --image with a local Podman image pinned by digest")
    recipe = json.loads(args.workflow.read_text())
    if not 1 <= len(recipe["steps"]) <= 12:
        raise ValueError("Use 1 to 12 steps")
    steps = [Step.model_validate(row) for row in recipe["steps"]]
    if (
        sp.check_output(
            ["podman", "info", "--format", "{{.Host.Security.Rootless}}"], timeout=10
        ).strip()
        != b"true"
    ):
        raise ValueError("Rootless Podman required")
    head = revision(args.repo, args.head)
    panels = []
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "snapshot"
        dest.mkdir()
        snapshot(args.repo, head, dest)
        for i, step in enumerate(steps):
            cmd = [
                "podman",
                "run",
                "--rm",
                "--pull=never",
                "--network=none",
                "--read-only",
                "--user=65534:65534",
                "--cap-drop=all",
                "--security-opt=no-new-privileges",
                "--pids-limit=64",
                "--memory=512m",
                "--cpus=1",
                "--timeout=30",
                "--http-proxy=false",
                "--tmpfs=/tmp:rw,noexec,nosuid,size=64m",
                "--volume",
                str(dest) + ":/demo:ro",
                "--workdir=/demo",
                "--entrypoint",
                step.argv[0],
                args.image,
                *step.argv[1:],
            ]
            with tempfile.TemporaryFile() as output:
                result = sp.run(
                    cmd, stdin=sp.DEVNULL, stdout=output, stderr=sp.STDOUT, timeout=45, check=False
                )
                output.seek(0)
                data = output.read(1_000_001)
                if (
                    len(data) > 1_000_000
                    or result.returncode != step.status
                    or step.expect.encode() not in data
                ):
                    raise ValueError(
                        f"CLI check {i + 1} failed. Exit {result.returncode}, expected {step.status}. Check the expected text and image."
                    )
            panels.append(
                {
                    "title": step.heading,
                    "text": step.narration
                    or f"The command returned {step.status} and printed the expected text.",
                    "rows": [step.argv[0], step.expect, "Exit code " + str(step.status)],
                }
            )
    return (
        "cli-" + head[:12],
        panels,
        {"scope": "Rootless Podman / checked CLI", "image": args.image, "head": head},
    )
