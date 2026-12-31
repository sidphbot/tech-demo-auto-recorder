"""Autonomously discover, verify, record and narrate a local application."""

import re
import shutil
import subprocess as sp
from pathlib import Path

from playwright.sync_api import Error

from . import cli, console, reel, scout, screen, walk
from .capture import clean, regular, sandbox
from .commands import snapshot
from .director import Director, check_assets
from .product import Soundtrack
from .source import revision


def capture_cli(browser, folder, modules, src, info, ai, attempts):
    for i, command in enumerate(scout.pick_command(ai, info)[:3]):
        print("Trying", command, flush=True)
        stage = folder / f"command{i}"
        stage.mkdir()
        argv = info["commands"][command]["argv"]
        flags = set()
        if command.split()[0] in info["entries"]:
            helpdir = stage / "help"
            helpdir.mkdir()
            try:
                help_text = sandbox(src, [*argv[:6], "--help"], helpdir, runtime=True)
                flags = set(re.findall(r"(?<!\S)--[\w-]+(?=\s|,|$)", help_text))
            except (ValueError, sp.SubprocessError):
                pass
        try:
            e, raw, marks, files = console.run(
                browser, stage, modules, src, dict(info, flags=flags), command
            )
            e["help_flags"] = sorted(flags)
            return e, raw, marks, files, stage
        except (ValueError, Error, sp.SubprocessError) as err:
            attempts.append({"command": command, "reason": clean(err, 300)})
            print("Rejected", command, clean(err, 300), flush=True)
    raise ValueError("No verifiable offline command produced a result")


def verified(dest, key, head, voice):
    report = dest / (key + ".json")
    if not report.is_file():
        return False
    last = cli.read(report)
    evidence = last["evidence"]
    artifacts = evidence["artifacts"]
    return (
        head == evidence["revision"]
        and last["voice"] == voice.voice
        and key + "-Raw.webm" in artifacts
        and all((dest / (key + "." + ext)).is_file() for ext in ("mp4", "md", "gif", "srt"))
        and cli.sha(dest / (key + ".mp4")) == last["sha256"]
        and all(
            (dest / file).resolve().is_relative_to(dest)
            and (dest / file).is_file()
            and cli.sha(dest / file) == digest
            for file, digest in artifacts.items()
        )
    )


def produce(args, folder, modules, voice):
    cli.require(
        all(
            row.split(":")[0].strip() == "lo"
            for row in Path("/proc/net/dev").read_text().splitlines()[2:]
        ),
        "Network isolation required",
    )
    cli.require(voice is not None, "Use a local voice in explore mode")
    check_assets()
    repo = Path(args.repo).resolve(strict=True)
    head = revision(repo, args.head)
    src = folder / "src"
    src.mkdir()
    snapshot(repo, head, src)
    for p in regular(src):
        if (
            p.name.startswith(".env")
            or p.suffix.lower() in {".pem", ".key", ".p12", ".pyc", ".pyo"}
            or "__pycache__" in p.parts
        ):
            p.unlink()
    info = scout.inventory(src)
    name = info["name"]
    key = re.sub("[^A-Za-z0-9_-]+", "-", name).strip("-")
    cli.require(key and key[0].isalnum(), "No usable product name")
    key += "-Live"
    if args.command == "watch" and verified(args.out, key, head, voice):
        print("Already verified", head, flush=True)
        return
    print("Exploring", name, head, flush=True)
    ai = Director()
    attempts = []
    e = None
    files = []
    clip = None
    web = (
        any(p.name == "index.html" for p in info["pages"]) or info["build"] or not info["commands"]
    )
    with screen.chromium(folder) as browser:
        if web:
            try:
                e, route = walk.analyze(browser, src, folder, info, ai, 16)
            except (ValueError, Error, sp.SubprocessError) as exc:
                if not info["commands"]:
                    raise
                attempts.append({"web": clean(exc, 300)})
        if e:
            texts = ai.story(reel.web_lines(name, e["steps"]))
            print("Recording", sum(len(g["actions"]) for g in e["steps"]), "actions", flush=True)
            raw, marks = walk.record(browser, folder, e, route, reel.durations(texts, voice))
            ranges = reel.web_intervals(marks)
            scope = "Continuous recording of a verified browser session"
            track = voice
        else:
            e, raw, marks, files, stage = capture_cli(
                browser, folder, modules, src, info, ai, attempts
            )
            texts, ranges, clip = reel.terminal_plan(name, e, marks, ai)
            track = Soundtrack(voice, [clip], stage) if clip else voice
            scope = "Recording of a terminal session and its output in a local browser"
    seconds = screen.inspect(raw)
    lead = max(0, seconds - marks[-1]["at"])
    print("Captured", seconds, "seconds. Editing", len(ranges), "intervals", flush=True)
    movie, scenes, length, cuts = reel.edit(folder, raw, lead, texts, ranges, track, clip)
    subdir = key + "-" + head[:12]
    dest = args.out / subdir
    artifacts = {key + "-Raw.webm": cli.sha(raw)}
    if files:
        dest.mkdir(exist_ok=True)
        cli.require(not dest.is_symlink(), "Unsafe output folder")
        for p in files:
            staging = folder / ("evidence-" + p.name)
            shutil.copyfile(p, staging)
            staging.replace(dest / p.name)
            artifacts[subdir + "/" + p.name] = cli.sha(p)
    raw.replace(args.out / (key + "-Raw.webm"))
    evidence = {
        "scope": scope,
        "revision": head,
        "capture": e,
        "ai": ai.proof,
        "attempts": attempts,
        "marks": marks,
        "recording_seconds": seconds,
        "lead": lead,
        "cuts": cuts,
        "artifacts": artifacts,
    }
    cli.finish(folder, args.out, key, movie, scenes, length, screen.FPS, evidence, track)
