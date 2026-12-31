"""Turn checked examples, browser workflows and Git changes into local narrated demos."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import os
import re
import shutil
import subprocess as sp
import sys
import tempfile
import textwrap
import time
import urllib.request
from pathlib import Path

from .commands import checked_cli
from .source import source_review

ASSETS = Path(__file__).resolve().parent / "assets"
CACHE = Path(os.environ.get("DEMOFORGE_CACHE", "~/.cache/demoforge")).expanduser().resolve()
PINS = {
    "kokoro-v1.0.onnx": {
        "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a",
        "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    },
    "voices-v1.0.bin": {"bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d"},
}
PW = "1.66.1"
CHROME = "161.0.8219.4"
MODEL_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1/"
FONT_PAIRS = [
    ("space-grotesk", "700Bold", "SpaceGrotesk"),
    ("dm-mono", "400Regular", "DMMono"),
    ("inter", "400Regular", "Inter"),
    ("inter", "700Bold", "Inter"),
]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def write(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def setup(offline, voice):
    cache = CACHE / "renderer"
    cache.mkdir(parents=True, exist_ok=True)
    lock = ASSETS / "package-lock.json"
    modules = cache / "node_modules"
    if (
        not (cache / lock.name).is_file()
        or sha(cache / lock.name) != sha(lock)
        or not all(
            (modules / k / "package.json").is_file()
            for k in read(ASSETS / "package.json")["dependencies"]
        )
    ):
        require(not offline, "Run demoforge setup online first")
        for file in ("package.json", "package-lock.json"):
            shutil.copyfile(ASSETS / file, cache / file)
        sp.run(
            ["npm", "ci", "--ignore-scripts", "--no-fund", "--no-audit"],
            check=True,
            cwd=cache,
            timeout=300,
        )
    pins = {}
    if voice not in ("none", "flite"):
        for name, valid in PINS.items():
            dest = CACHE / name
            if not dest.is_file():
                require(not offline, "Missing model " + name)
                with tempfile.TemporaryDirectory(dir=CACHE) as d:
                    part = Path(d) / name
                    with (
                        urllib.request.urlopen(MODEL_URL + name, timeout=90) as r,
                        part.open("wb") as out,
                    ):
                        require(r.url.startswith("https://"), "Insecure redirect")
                        while chunk := r.read(1048576):
                            out.write(chunk)
                            require(out.tell() <= 400000000, "Model too large")
                    require(sha(part) in valid, "Unexpected model digest")
                    part.replace(dest)
            pins[name] = sha(dest)
            require(pins[name] in valid, "Unexpected model digest " + name)
    return modules, pins


def prepare(folder, modules):
    for name in (
        "display.cjs",
        "samples.cjs",
        "hotcb.cjs",
        "checks.py",
        "read_logs.py",
        "traces.json",
        "ideas.json",
    ):
        shutil.copyfile(ASSETS / name, folder / name)
    (folder / "proof").mkdir()
    for family, weight, font in FONT_PAIRS:
        name = font + "_" + weight + ".ttf"
        target = folder / "fonts" / family
        target.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(modules / "@expo-google-fonts" / family / weight / name, target / name)
    for check in ("checks.py", "read_logs.py"):
        sp.run([sys.executable, "-I", "-B", check], cwd=folder, check=True, timeout=120)
    require(
        [r["result"] for r in read(folder / "proof/uv.json")["runs"]] == [0, 1, 0, 0],
        "uv evidence changed",
    )
    require(
        [r["status"] for r in read(folder / "proof/fastapi.json")["events"]] == [422, 201],
        "FastAPI evidence changed",
    )
    hot = read(folder / "proof/hotcb.json")
    require(
        hot["before"]["export_replay"]["error"] == "no_params"
        and hot["after"]["bound"] == hot["after"]["export_replay"],
        "Replay evidence changed",
    )


def ff(*args, **kwargs):
    sp.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-y", *map(str, args)],
        check=True,
        timeout=1200,
        **kwargs,
    )


def stamp(t):
    seconds, ms = divmod(round(t * 1000), 1000)
    minutes, s = divmod(seconds, 60)
    h, m = divmod(minutes, 60)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def srt(cues):
    return "".join(
        f"{i}\n{stamp(a)} --> {stamp(b)}\n{textwrap.fill(text, 43)}\n\n"
        for i, (a, b, text) in enumerate(cues, 1)
    )


class Narrator:
    def __init__(self, voice, pins):
        self.voice, self.pins, self.model = voice, pins, None

    def raw(self, text):
        import soundfile as sf

        key = hashlib.sha256(json.dumps([text, self.voice, self.pins]).encode()).hexdigest()
        dest = CACHE / "speech" / (key + ".wav")
        if dest.exists():
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        spoken = re.sub(r"\buv\b", "U V", text).replace("0.003", "zero point zero zero three")
        with tempfile.TemporaryDirectory(dir=dest.parent) as d:
            part = Path(d) / "speech.wav"
            if self.voice == "flite":
                (Path(d) / "speech.txt").write_text(spoken)
                ff("-f", "lavfi", "-i", "flite=textfile=speech.txt:voice=slt", part, cwd=d)
            else:
                if self.model is None:
                    import onnxruntime as rt
                    from kokoro_onnx import Kokoro

                    options = rt.SessionOptions()
                    options.intra_op_num_threads = 3
                    session = rt.InferenceSession(
                        str(CACHE / "kokoro-v1.0.onnx"), options, providers=["CPUExecutionProvider"]
                    )
                    self.model = Kokoro.from_session(session, str(CACHE / "voices-v1.0.bin"))
                data, rate = self.model.create(
                    spoken,
                    voice=self.voice,
                    lang="en-gb" if self.voice.startswith("b") else "en-us",
                )
                sf.write(part, data, rate)
            part.replace(dest)
        return dest

    def mix(self, folder, scenes, length):
        import numpy as np
        import soundfile as sf

        rate = 48000
        full = np.zeros(length * rate, dtype="float32")
        cues = []
        for start, end, text in scenes:
            raw = self.raw(text)
            window = end - start - 0.18
            tempo = max(1, sf.info(raw).duration / (window - 0.06))
            require(tempo <= 1.55, "Speech too long. Increase duration or shorten " + text)
            part = folder / "cue.wav"
            ff("-i", raw, "-af", f"atempo={tempo:.6f},aresample={rate}", "-ac", "1", part)
            data, _ = sf.read(part, dtype="float32")
            require(
                0 < len(data) <= round(window * rate) and np.max(np.abs(data)) > 0.003,
                "Bad speech cue",
            )
            i = round(start * rate)
            full[i : i + len(data)] = data
            cues.append((start, start + len(data) / rate, text))
        sf.write(folder / "voice.wav", full, rate)
        return cues


def canvas(folder, modules, args, dest, fps, size):
    env = {"PATH": os.environ["PATH"], "NODE_PATH": str(modules), "HOME": str(folder)}
    with sp.Popen(["node", *args], cwd=folder, env=env, stdout=sp.PIPE) as node:
        try:
            ff(
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgba",
                "-s:v",
                size,
                "-framerate",
                fps,
                "-i",
                "pipe:0",
                "-vf",
                "scale=out_color_matrix=bt709,format=yuv420p",
                "-colorspace",
                "bt709",
                "-color_trc",
                "bt709",
                "-color_primaries",
                "bt709",
                "-c:v",
                "libx264",
                "-threads",
                4,
                "-preset",
                "veryfast",
                "-crf",
                16,
                dest,
                stdin=node.stdout,
            )
            require(node.wait(timeout=15) == 0, "Canvas renderer failed")
        finally:
            if node.poll() is None:
                node.kill()


def join(folder, parts, dest):
    listing = folder / "join.txt"
    require(
        all(p.parent == folder and re.fullmatch(r"[a-zA-Z0-9_-]+\.mp4", p.name) for p in parts),
        "Unexpected media path",
    )
    listing.write_text("".join(f"file {p.name}\n" for p in parts))
    ff("-f", "concat", "-safe", 1, "-i", listing, "-map", "0:v", "-map", "0:a?", "-c", "copy", dest)


def finish(
    folder, out, key, src, scenes, length, fps, evidence, voice=None, audio=False, preview=True
):
    require(re.fullmatch(r"[a-zA-Z0-9_-]+", key), "Invalid output key")
    movie = folder / (key + ".mp4")
    sub = movie.with_suffix(".srt")
    cues = voice.mix(folder, scenes, length) if voice else scenes
    sub.write_text(srt(cues), encoding="utf-8")
    args = [
        "-i",
        src,
        "-i",
        sub,
        "-map",
        "0:v",
        "-map",
        "1:s",
        "-c:v",
        "copy",
        "-c:s",
        "mov_text",
        "-metadata:s:s:0",
        "language=eng",
        "-movflags",
        "+faststart",
    ]
    if voice:
        args[2:2] = ["-i", folder / "voice.wav"]
        args[args.index("1:s")] = "2:s"
        args.extend(
            [
                "-map",
                "1:a",
                "-af",
                "loudnorm=I=-16:LRA=7:TP=-1.5,aresample=48000,apad",
                "-t",
                length,
                "-c:a",
                "aac",
                "-b:a",
                "144k",
            ]
        )
    elif audio:
        args.extend(["-map", "0:a", "-c:a", "copy"])
    ff(*args, movie)
    streams = json.loads(
        sp.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", movie], timeout=30
        )
    )["streams"]
    by_type = {s["codec_type"]: s for s in streams}
    video = by_type["video"]
    require(
        video["codec_name"] == "h264"
        and int(video["nb_frames"]) == length * fps
        and abs(float(video["duration"]) - length) < 0.1
        and "subtitle" in by_type
        and ("audio" in by_type) == bool(audio or voice),
        "Media verification failed",
    )
    if audio or voice:
        import numpy as np

        require(abs(float(by_type["audio"]["duration"]) - length) < 0.12, "Audio duration mismatch")
        pcm = sp.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                movie,
                "-map",
                "0:a",
                "-ar",
                "8000",
                "-ac",
                "1",
                "-f",
                "s16le",
                "pipe:1",
            ],
            timeout=90,
        )
        samples = np.frombuffer(pcm, dtype="<i2")
        require(
            abs(len(samples) / 8000 - length) < 0.12
            and np.max(np.abs(samples.astype(float))) > 200,
            "Silent or incomplete narration",
        )
    ff("-xerror", "-i", movie, "-map", "0:v", "-map", "0:a?", "-f", "null", "-")
    files = [movie, sub]
    if preview:
        gif = movie.with_suffix(".gif")
        ff(
            "-i",
            movie,
            "-filter_complex",
            f"setpts=PTS/{max(1, length / 10)},fps=8,scale=720:-2,split[x][y];"
            "[x]palettegen=max_colors=112[p];[y][p]paletteuse=dither=bayer:bayer_scale=4",
            "-loop",
            0,
            gif,
        )
        files.append(gif)
    md = movie.with_suffix(".md")
    md.write_text(
        f"# {key}\n\n{evidence['scope']}\n\n[Video]({movie.name})\n\n"
        + " ".join(c[2] for c in cues)
        + "\n\n## Social draft\n\n"
        + cues[0][2]
        + " "
        + cues[-1][2]
        + "\n",
        encoding="utf-8",
    )
    report = movie.with_suffix(".json")
    write(
        report,
        {
            "seconds": length,
            "frames": length * fps,
            "cues": cues,
            "sha256": sha(movie),
            "evidence": evidence,
            "models": voice.pins if voice else {},
            "voice": voice.voice if voice else ("mixed" if audio else "silent"),
        },
    )
    (out / report.name).unlink(missing_ok=True)
    for path in [*files, md, report]:
        staging = folder / ("export-" + path.name)
        shutil.copyfile(path, staging)
        staging.replace(out / path.name)
    print("Verified", out / movie.name, flush=True)
    return movie, cues


def reproduce(args, folder, modules, voice):
    print("Checking local examples and preparing the renderer", flush=True)
    prepare(folder, modules)
    scripts = read(ASSETS / "narration.json")
    ideas = {x["id"]: x for x in read(ASSETS / "ideas.json")}
    require(args.only in {"all", "portfolio", "samples", *scripts, *ideas}, "Unknown demo")
    for group, items, reel, fps, length in [
        ("portfolio", scripts, "DemoForge-Reel", 24, 25),
        ("samples", ideas, "DemoForge-Samples", 20, 15),
    ]:
        parts, combined = [], []
        for key, item in items.items():
            if args.only not in ("all", group, key):
                continue
            raw = folder / "source.mp4"
            if group == "portfolio":
                pieces = []
                for i in range(4):
                    piece = folder / f"part{i}.mp4"
                    canvas(folder, modules, ["display.cjs", key, str(i)], piece, fps, "1920x1080")
                    pieces.append(piece)
                    print(f"{key}    Scene {i + 1} of 4 rendered", flush=True)
                join(folder, pieces, raw)
                scenes = [
                    (a, 25 if i == 3 else 6 * (i + 1), text) for i, (a, _, text) in enumerate(item)
                ]
                evidence = {
                    "scope": {
                        "hotcb": "Archived CLI results from two revisions",
                        "fastapi": "In-memory HTTP assertions",
                        "uv": "Offline uv lock checks",
                    }[key],
                    "observations": read(folder / "proof" / (key + ".json")),
                }
                speaker = voice
            else:
                canvas(folder, modules, ["samples.cjs", key], raw, fps, "1280x720")
                scenes = [(5 * i, 5 * (i + 1), beat[1]) for i, beat in enumerate(item["beats"])]
                evidence = {
                    "scope": "Independent concept with sample data",
                    "source": item["source"],
                }
                speaker = None
            print(f"{key}    Assembling {length}s of video and checking output", flush=True)
            mp4, cues = finish(
                folder,
                args.out,
                key,
                raw,
                scenes,
                length,
                fps,
                evidence,
                speaker,
                preview=group == "portfolio",
            )
            offset = len(parts) * length
            combined.extend((a + offset, b + offset, text) for a, b, text in cues)
            parts.append(mp4)
        if len(parts) == len(items):
            raw = folder / "combined.mp4"
            join(folder, parts, raw)
            finish(
                folder,
                args.out,
                reel,
                raw,
                combined,
                length * len(parts),
                fps,
                {"scope": group, "parts": [p.name for p in parts]},
                audio=bool(voice and group == "portfolio"),
                preview=False,
            )


def check_driver():
    require(importlib.metadata.version("playwright") == PW, "Unexpected Playwright version")
    import playwright

    package = Path(playwright.__file__).parent / "driver/package"
    require(read(package / "package.json")["version"] == PW, "Unexpected Playwright driver")
    browsers = {
        b["name"]: b.get("browserVersion") for b in read(package / "browsers.json")["browsers"]
    }
    for key in ["chromium", "chromium-headless-shell"]:
        require(browsers.get(key) == CHROME, "Unexpected browser manifest")
    return browsers["chromium-headless-shell"]


def checked_browser(recipe, folder):
    check_driver()
    from playwright.sync_api import expect, sync_playwright

    data = read(recipe)
    require(1 <= len(data["steps"]) <= 12, "Invalid step count")
    require(len(data["html"]) < 300000, "Fixture too large")
    for step in data["steps"]:
        require(
            step.get("action", "observe") in ("observe", "click", "fill"),
            "Unsupported browser action",
        )
        require(
            all(
                isinstance(step.get(field), str) and step[field].strip() and len(step[field]) <= 160
                for field in ("heading", "target", "expect")
            ),
            "Invalid browser assertion",
        )
    panels = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=True, chromium_sandbox=True, timeout=20000)
        try:
            require(browser.version == CHROME, "Unexpected running Chromium version")
            ctx = browser.new_context(
                viewport={"width": 1280, "height": 720},
                service_workers="block",
                accept_downloads=False,
                permissions=[],
            )
            ctx.set_default_timeout(5000)
            origin = "https://demo.invalid/"

            def route(r):
                if (
                    r.request.url == origin
                    and r.request.resource_type == "document"
                    and r.request.method == "GET"
                ):
                    r.fulfill(
                        body=data["html"],
                        content_type="text/html; charset=utf-8",
                        headers={
                            "Content-Security-Policy": "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; form-action 'none'; base-uri 'none'"
                        },
                    )
                else:
                    r.abort()

            ctx.route("**/*", route)
            ctx.route_web_socket("**/*", lambda ws: ws.close())
            page = ctx.new_page()
            page.goto(origin)
            for i, step in enumerate(data["steps"]):
                action = step.get("action", "observe")
                require(action in ("observe", "click", "fill"), "Unsupported browser action")
                if action == "click":
                    page.locator(step["selector"]).click()
                if action == "fill":
                    page.locator(step["selector"]).fill(step["value"])
                target = page.locator(step["target"])
                expect(target).to_be_visible()
                expect(target).to_have_text(step["expect"])
                require(page.url == origin and len(ctx.pages) == 1, "Unexpected navigation")
                page.screenshot(path=str(folder / f"frame{i}.png"), animations="disabled")
                panels.append(
                    {
                        "title": step["heading"],
                        "text": step.get("narration", step["expect"]),
                        "picture": True,
                        "rows": [action, step["expect"], "Passed"],
                    }
                )
        finally:
            browser.close()
    return (
        "browser-demo",
        panels,
        {"scope": "Checked browser fixture", "playwright": PW, "chromium": CHROME},
    )


def generate(args, folder, modules, voice):
    if args.workflow:
        require(
            not args.base and args.pr is None and not args.model,
            "Workflows cannot be combined with PR or planning options",
        )
        kind = read(args.workflow).get("type", "browser")
        if kind == "cli":
            key, panels, evidence = checked_cli(args)
        elif kind == "browser":
            require(
                args.repo == "." and not args.image and args.head == "HEAD",
                "Browser fixtures are self-contained",
            )
            key, panels, evidence = checked_browser(args.workflow, folder)
        else:
            raise ValueError("Expected browser or cli workflow")
    else:
        key, panels, evidence = source_review(args)
    length = args.duration
    require(
        4 * len(panels) <= length <= 180, "Use four or more seconds per scene, 180 seconds maximum"
    )
    # A model can select different scenes for the same commit, and a template
    # update can change the video without changing the source comparison.
    if not args.workflow:
        plan = json.dumps(panels, sort_keys=True, ensure_ascii=False).encode("utf-8")
        evidence["scenes_sha256"] = hashlib.sha256(plan).hexdigest()
        evidence["renderer_sha256"] = sha(ASSETS / "review.cjs")
    movie = args.out / (key + ".mp4")
    report = movie.with_suffix(".json")
    if args.command == "watch" and report.is_file() and movie.is_file():
        try:
            last = read(report)
        except json.JSONDecodeError:
            last = {}
        if (
            isinstance(last, dict)
            and last.get("models") == (voice.pins if voice else {})
            and last.get("evidence") == evidence
            and last.get("sha256") == sha(movie)
            and last.get("seconds") == length
            and last.get("voice") == (voice.voice if voice else "silent")
            and all(movie.with_suffix(s).is_file() for s in (".srt", ".gif", ".md"))
        ):
            print("Already verified", key, flush=True)
            return
    write(folder / "panels.json", {"panels": panels, "seconds": length, "scope": evidence["scope"]})
    shutil.copyfile(ASSETS / "review.cjs", folder / "review.cjs")
    raw = folder / "source.mp4"
    canvas(folder, modules, ["review.cjs"], raw, 24, "1920x1080")
    interval = length / len(panels)
    scenes = [
        (i * interval + 0.18, (i + 1) * interval, panel["text"]) for i, panel in enumerate(panels)
    ]
    finish(folder, args.out, key, raw, scenes, length, 24, evidence, voice)


def audit():
    with tempfile.TemporaryDirectory() as d:
        requirements = Path(d) / "runtime.txt"
        with requirements.open("wb") as stream:
            sp.run(
                [
                    "uv",
                    "export",
                    "--locked",
                    "--extra",
                    "forge",
                    "--extra",
                    "browser",
                    "--no-dev",
                    "--no-emit-project",
                    "--no-hashes",
                ],
                stdout=stream,
                check=True,
            )
        py = sp.run(
            ["uvx", "pip-audit==2.10.1", "--no-deps", "--disable-pip", "-r", requirements],
            check=False,
        )
        js = sp.run(["npm", "audit", "--package-lock-only", "--omit=dev"], cwd=ASSETS, check=False)
        return int(bool(py.returncode or js.returncode))


def run(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "command",
        choices=[
            "setup",
            "doctor",
            "reproduce",
            "generate",
            "watch",
            "audit",
            "product",
            "explore",
        ],
    )
    parser.add_argument(
        "--product",
        action="store_true",
        help="Include local product mode for setup, doctor or watch",
    )
    parser.add_argument(
        "--explore",
        action="store_true",
        help="Explore and record live sessions in watch, setup or doctor",
    )
    parser.add_argument("--browser", action="store_true", help="Include browser in setup or doctor")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--voice", default="am_michael")
    parser.add_argument("--out", type=Path, default=Path("demoforge-output"))
    parser.add_argument("--only", default="all")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--pr", type=int)
    parser.add_argument("--model", help="Optional local Ollama model to rank file changes")
    parser.add_argument("--image", help="Pinned rootless Podman image for CLI workflows")
    parser.add_argument("--style", choices=["cinematic"], default="cinematic")
    parser.add_argument("--tts", choices=["kokoro", "flite", "none"])
    parser.add_argument("--base")
    parser.add_argument("--head", default="HEAD")
    parser.add_argument("--workflow", type=Path)
    parser.add_argument("--duration", type=int)
    parser.add_argument("--interval", type=int, default=300)
    parser.add_argument("--once", action="store_true")
    parser.add_argument("--verify", action="store_true", help="All builds are always checked")
    args = parser.parse_args(argv)
    require(
        not args.product or args.command in ("watch", "doctor", "setup"),
        "Use --product with setup, doctor or watch",
    )
    require(
        not args.explore or (not args.product and args.command in ("watch", "doctor", "setup")),
        "Use --explore with watch, doctor or setup",
    )
    exploring = args.command == "explore" or (args.command == "watch" and args.explore)
    require(
        not exploring or args.duration is None, "Screen recording duration follows real actions"
    )
    product_run = (
        exploring or args.command == "product" or (args.command == "watch" and args.product)
    )
    if product_run:
        from . import product

        require(
            not args.pr
            and not args.workflow
            and not args.base
            and not args.model
            and not args.image
            and args.only == "all",
            "Use a local repository and optional --head for product mode",
        )
        if os.environ.get("DEMOFORGE_ISOLATED") != "1":
            return product.isolate(sys.argv[1:] if argv is None else argv)
        args.offline = True
    elif args.duration is None:
        args.duration = 30
    if args.command == "audit":
        require(not args.offline, "Audit needs access to package advisories")
        return audit()
    require(
        args.duration is None or 4 <= args.duration <= 180,
        "Duration must be between 4 and 180 seconds",
    )
    require(args.interval >= 15, "Use an interval of at least 15 seconds")
    require(
        not args.workflow or args.command == "generate",
        "Use generate for checked workflows",
    )
    require(
        not args.browser or args.command in ("setup", "doctor"),
        "Use --browser with setup or doctor",
    )
    require(not args.image or args.workflow, "Supply a CLI workflow with --image")
    if args.command == "watch":
        require("://" not in args.repo and args.pr is None, "Watch a local Git repository")
    if args.tts in ("flite", "none"):
        args.voice = args.tts
    name = {"professional": "am_michael", "warm": "af_heart"}.get(args.voice, args.voice)
    require(
        name in ("none", "flite") or re.fullmatch(r"[ab][mf]_[a-z]+", name),
        "English voice required",
    )
    if args.command == "reproduce" and args.only in {
        "samples",
        *(x["id"] for x in read(ASSETS / "ideas.json")),
    }:
        name = "none"
    if args.command in ("setup", "doctor"):
        for tool in ("git", "ffmpeg", "ffprobe", "node", "uv"):
            require(shutil.which(tool), "Missing program " + tool)
    modules, pins = setup(args.offline or args.command == "doctor", name)
    if args.command in ("setup", "doctor"):
        if args.product or args.explore:
            from .director import check_assets

            check_driver()
            check_assets(args.offline or args.command == "doctor")
            sp.run(["unshare", "--user", "--map-current-user", "--net", "true"], check=True)
            print("Local product assets verified", PW, CHROME)
        if args.browser:
            check_driver()
            if args.command == "setup" and not args.offline:
                sp.run(
                    [
                        sys.executable,
                        "-m",
                        "playwright",
                        "install",
                        "chromium",
                        "--only-shell",
                    ],
                    check=True,
                    timeout=600,
                )
            from playwright.sync_api import sync_playwright

            with sync_playwright() as pw:
                browser = pw.chromium.launch(headless=True, chromium_sandbox=True)
                try:
                    require(browser.version == CHROME, "Unexpected running Chromium version")
                    print("Playwright", PW, "Chromium", browser.version)
                finally:
                    browser.close()
        print("Prepared local assets in", CACHE)
        return 0
    voice = None if name == "none" else Narrator(name, pins)
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            with tempfile.TemporaryDirectory(dir=args.out) as temp:
                if exploring:
                    from . import explore

                    explore.produce(args, Path(temp), modules, voice)
                elif product_run:
                    product.produce(args, Path(temp), modules, voice)
                elif args.command == "reproduce":
                    reproduce(args, Path(temp), modules, voice)
                else:
                    generate(args, Path(temp), modules, voice)
        except Exception as exc:
            if args.command != "watch" or args.once:
                raise
            print("Build failed. Retrying on next poll.", exc, file=sys.stderr, flush=True)
        if args.command != "watch" or args.once:
            return 0
        time.sleep(args.interval)


def main(argv=None):
    try:
        return run(argv)
    except KeyboardInterrupt:
        return 130
    except (
        OSError,
        ValueError,
        RuntimeError,
        ImportError,
        KeyError,
        TypeError,
        sp.SubprocessError,
        importlib.metadata.PackageNotFoundError,
    ) as exc:
        print(f"DemoForge stopped. {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
