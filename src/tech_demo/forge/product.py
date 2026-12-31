"""Direct a short film from observed behavior in a local Git revision."""

import math
import os
import re
import shutil
import subprocess as sp
import sys
from pathlib import Path

from . import cli
from .capture import discover, movie_run, regular, web_run
from .commands import snapshot
from .director import Director, check_assets
from .source import revision


def isolate(argv):
    """Run the entire pipeline, including the browser, with no external interfaces."""
    env = dict(os.environ, ORT_DISABLE_TELEMETRY="1", DEMOFORGE_ISOLATED="1")
    return sp.run(
        [
            "unshare",
            "--user",
            "--map-current-user",
            "--net",
            sys.executable,
            "-m",
            "tech_demo.forge.cli",
            *argv,
        ],
        env=env,
        check=False,
    ).returncode


def total(state, label):
    values = [
        t["value"]
        for t in state["totals"]
        if t["label"].lower() == label and re.fullmatch(r"\d{1,5}", t["value"])
    ]
    return values[0] if len(values) == 1 else None


def web_story(name, e):
    before, after = e["before"], e["after"]
    n, m = len(before["items"]), len(after["items"])
    label = e["field"]["label"].lower()
    value, new = e["field"]["value"], e["new"]
    example = e["example"]
    unit = (
        label
        if label in ("minutes", "hours", "days", "weeks", "seconds", "dollars", "points")
        else ""
    )
    left = total(before, label)
    right = total(after, label)
    amounts = unit and left and right
    noun = next(
        (
            x
            for x in (
                "lessons",
                "articles",
                "recipes",
                "links",
                "tasks",
                "videos",
                "books",
                "events",
                "projects",
                "ideas",
                "songs",
            )
            if re.search(r"\b" + x + r"\b", e["detail"], re.IGNORECASE)
        ),
        "items",
    )
    e.update(noun=noun, totals=[left, right] if amounts else [])
    obj = noun if m > 1 else noun[:-1]
    old = f"{value} {unit}" if unit else f"{label} set to {value}"
    target = f"{new} {unit}" if unit else f"a setting of {new}"
    shots = [
        (
            "open",
            f"You've got {target}. Which of these {n} {noun} will fit?"
            if amounts
            else f"What happens to these {n} {noun} with {target}?",
            f"Can you fit {left} {unit} into {new}? Let's try it in {name}."
            if amounts
            else f"Watch what happens to these {n} {noun} when we change one number.",
        ),
        (
            "choose",
            f"Open {example} in {name}. {e['detail']}"
            if e["detail"]
            else f"Start with {example} in {name}.",
            f"In {name}, pick {example} from the {e['cards']} examples."
            if e["cards"]
            else f"Start here, in {name}.",
        ),
        (
            "baseline",
            f"With {old}, all {n} {noun} fit. That's {left} {unit} in total."
            if amounts
            else f"With {old}, the list has {n} {noun}.",
            f"With {old}, these {n} {noun} take up {left} {unit}."
            if amounts
            else f"Start with {old}. Count the {n} {noun} below.",
        ),
        (
            "change",
            f"Change {label} from {value} to {new}. Now there's room for {m} {obj}."
            if amounts
            else f"Set {label} to {new}. Now the list shows {m} {obj}.",
            f"Set {label} to {new}. That leaves {m} {obj}, totaling {right} {unit}."
            if amounts
            else f"Change {label} to {new}, and the list drops to {m}.",
        ),
    ]
    if e["source_edit"]:
        view = e["inside"]
        shots.extend(
            [
                (
                    "reveal",
                    f"Open {view} view. See that {new}? The control changed the code."
                    if view.lower() == "split"
                    else f"Look in {view}. The code now says {label} equals {new}.",
                    f"Open {view} view. Next to the graph, the code now says {label} equals {new}."
                    if e["graph"]
                    else f"Find {label} in the code. It's already set to {new}.",
                ),
                (
                    "code",
                    f"Now try the other direction. Type {value} directly into the code.",
                    f"Instead of touching the control, put {value} back in the source.",
                ),
                (
                    "return",
                    f"All {n} {noun} are back. You can edit the same app from either side.",
                    f"The control reads {value} again, and all {n} {noun} are back.",
                ),
            ]
        )
    else:
        shots.append(
            (
                "return",
                f"Go back to {value}, and all {n} {noun} return.",
                f"Restore {label} to {value}. There's the original list again.",
            )
        )
    return shots


def media_story(name, e):
    meta = e["meta"]
    duration = f"{meta['seconds']:g}"
    n = len(e["cues"])
    frames = meta["frames"]
    size = f"{meta['height']}p"
    voice = e["command"]
    option = voice[voice.index("--voice") + 1] if "--voice" in voice else ""
    return [
        (
            "open",
            f"One command made this {duration}-second video, complete with narration and captions.",
            f"Here's what {name} made offline. A narrated video in {size}, ready to play.",
        ),
        (
            "command",
            f"Pick a single example, choose the {option} voice, and run {name} offline."
            if option
            else f"Choose an example and run {name} with the offline flag.",
            f"Run {name} with one example. The offline flag keeps it local.",
        ),
        (
            "narrate",
            f"The export has {n} timed captions. Listen to the first one.",
            "Let's play the opening, with the voice that came out of that command.",
        ),
        (
            "verify",
            f"The finished movie runs for {duration} seconds. All {frames} frames decoded, with audio and subtitles.",
            f"That's part of a {duration}-second movie. The file passed a playback check on all {frames} frames.",
        ),
        (
            "files",
            "Alongside the movie, you get a GIF preview, editable captions, a write-up and the run report.",
            "Share the preview, edit the captions, or take the full video. They're all in the same folder.",
        ),
    ]


def plan(ai, name, e):
    proposals = web_story(name, e) if e["kind"] == "web" else media_story(name, e)
    lines = ai.story([p[1:] for p in proposals])
    shots = [{"id": s[0], "text": t} for s, t in zip(proposals, lines, strict=True)]
    if e["kind"] == "media":
        a, b, line = e["cues"][0]
        cli.require(
            0 <= a < b <= min(e["frames"] / 8, 20) and b - a > 0.5 and 0 < len(line) <= 280,
            "Invalid excerpt",
        )
        shots.insert(3, {"id": "listen", "text": line, "excerpt": [a, b]})
    return shots


class Soundtrack(cli.Narrator):
    def __init__(self, base, shots, folder):
        super().__init__(base.voice, base.pins)
        self.clips = {}
        for shot in shots:
            if "excerpt" not in shot:
                continue
            start, end = shot["excerpt"]
            clip = folder / "excerpt.wav"
            cli.ff(
                "-protocol_whitelist",
                "file",
                "-f",
                "mov",
                "-ss",
                start,
                "-i",
                next((folder / "export").rglob("*.mp4")),
                "-map",
                "0:a",
                "-t",
                end - start,
                "-ar",
                "48000",
                "-ac",
                "1",
                clip,
            )
            self.clips[shot["text"]] = clip

    def raw(self, text):
        return self.clips[text] if text in self.clips else super().raw(text)


def timeline(shots, voice, duration):
    import soundfile as sf

    spans = [max(2.9, sf.info(voice.raw(s["text"])).duration + 0.58) for s in shots]
    length = duration or math.ceil(sum(spans))
    cli.require(
        sum(spans) - 0.0001 <= length <= 180,
        "Duration too short for the narration. Omit --duration to fit speech.",
    )
    t = 0
    scenes = []
    for shot, span in zip(shots, spans, strict=True):
        shot["start"] = t
        t += span + (length - sum(spans)) / len(shots)
        shot["end"] = t
        scenes.append((shot["start"] + 0.18, t, shot["text"]))
    return length, scenes


def render(folder, modules, e, shots, length):
    for family, weight, font in cli.FONT_PAIRS:
        filename = font + "_" + weight + ".ttf"
        shutil.copyfile(
            modules / "@expo-google-fonts" / family / weight / filename,
            folder / filename,
        )
    shutil.copyfile(cli.ASSETS / "product.cjs", folder / "product.cjs")
    cli.write(folder / "plan.json", {"e": e, "shots": shots, "seconds": length})
    raw = folder / "render.mp4"
    cli.canvas(folder, modules, ["product.cjs"], raw, 24, "1920x1080")
    return raw


def produce(args, folder, modules, voice):
    cli.require(
        all(
            row.split(":")[0].strip() == "lo"
            for row in Path("/proc/net/dev").read_text().splitlines()[2:]
        ),
        "Network isolation required",
    )
    cli.require(voice is not None, "Product mode requires narration")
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
    info = discover(src)
    name = info["name"]
    key = re.sub("[^A-Za-z0-9_-]+", "-", name).strip("-")
    cli.require(key and key[0].isalnum(), "No usable product name")
    key += "-Product"
    report = args.out / (key + ".json")
    if args.command == "watch" and report.is_file():
        last = cli.read(report)
        previous = last["evidence"]
        outputs = [args.out / (key + "." + ext) for ext in ("mp4", "gif", "srt", "md")]
        if (
            previous.get("revision") == head
            and previous.get("duration") == args.duration
            and last["voice"] == voice.voice
            and all(p.is_file() for p in outputs)
            and cli.sha(outputs[0]) == last["sha256"]
            and previous.get("artifacts")
            and all(
                Path(k).parent == Path(key + "-" + head[:12])
                and (args.out / k).is_file()
                and cli.sha(args.out / k) == v
                for k, v in previous.get("artifacts", {}).items()
            )
        ):
            print("Already verified", head, flush=True)
            return
    cli.require(
        info["pages"] or info["examples"],
        "No supported local app or documented offline media command",
    )
    print("Inspecting", name, head, flush=True)
    ai = Director()
    run = movie_run if info["examples"] else web_run
    e, files = run(src, folder, info, ai)
    e["name"] = name
    print("Directing", e["example"], flush=True)
    shots = plan(ai, name, e)
    track = Soundtrack(voice, shots, folder)
    length, scenes = timeline(shots, track, args.duration)
    print("Rendering", len(shots), "shots,", length, "seconds", flush=True)
    raw = render(folder, modules, e, shots, length)
    subdir = key + "-" + head[:12]
    dest = args.out / subdir
    dest.mkdir(exist_ok=True)
    cli.require(not dest.is_symlink(), "Unsafe output folder")
    artifacts = {}
    for p in files:
        cli.require(re.fullmatch(r"[a-zA-Z0-9_-]+\.[a-z0-9]+", p.name), "Unsafe evidence name")
        staging = folder / ("evidence-" + p.name)
        shutil.copyfile(p, staging)
        staging.replace(dest / p.name)
        artifacts[subdir + "/" + p.name] = cli.sha(p)
    evidence = {
        "scope": "Playback of a freshly executed offline example"
        if e["kind"] == "media"
        else "Browser interaction with a local application",
        "revision": head,
        "duration": args.duration,
        "capture": e,
        "ai": ai.proof,
        "shots": shots,
        "artifacts": artifacts,
    }
    cli.finish(folder, args.out, key, raw, scenes, length, 24, evidence, track)
