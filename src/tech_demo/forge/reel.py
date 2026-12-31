"""Edit continuous recorded intervals and narrate facts measured during exploration."""

import re

from . import cli
from .capture import clean
from .screen import FPS


def list_text(values):
    values = [str(x) for x in values]
    return (
        ", ".join(values[:-1]) + " and " + values[-1]
        if len(values) > 1
        else values[0]
        if values
        else ""
    )


def comparison(step):
    values = [a["value"] for a in step["actions"] if a["value"]]
    if (
        len(values) == 3
        and values[0] in step["after"]["columns"]
        and re.fullmatch(r"\d+", values[-1])
    ):
        return values
    return None


def web_lines(name, groups):
    """Offer the local director alternatives tied to the action and its observed result."""
    rule = next((comparison(g) for g in groups if comparison(g)), None)
    intro = (f"Let's see what we can do with {name}.", f"Here's {name} in action.")
    if rule:
        field, op, limit = rule
        intro = (
            f"Which entries are {op} {limit} {field.lower()}? Let's find out in {name}.",
            f"Let's use {name} to find entries with {field.lower()} {op} {limit}.",
        )
    lines = [intro]
    for g in groups:
        a, b = g["before"], g["after"]
        title = b["title"].strip(". ")
        first = g["actions"][0]["label"].strip(". ")
        prompt = next((x["value"] for x in g["actions"] if x["op"] == "type"), "")
        rows = b["rows"]
        count = len(rows)
        columns = b["columns"]
        if b["code"] and b["graph"] and not (a["code"] and a["graph"]):
            line = (
                f"Open {first}. Now you can see the code and follow the same steps on the canvas.",
                f"Switch to {first}. There's the code on one side, and a diagram of the program on the other.",
            )
        elif rows and columns and not a["rows"]:
            fields = list_text([c.lower() for c in columns[:5]])
            line = (
                f"Choose {first}. The table opens with {count} rows, each with {fields}.",
                f"Start with {first}. That gives us a {title} with {count} rows to work with.",
            )
        elif rows and comparison(g) and 0 < count < len(a["rows"]):
            field, op, n = comparison(g)
            k = columns.index(field)
            kept = list_text([r[k] for r in rows[:4] if len(r) > k])
            result = (
                f"The remaining values are {kept}."
                if kept and count <= 4
                else f"Now there are {count} rows."
            )
            line = (
                f"Choose {first}. Set the field to {field}, choose {op}, and enter {n}. Apply the change. {result}",
                f"Now add a filter. Select {field}, then {op}, and type {n}. After applying it, we're down to {count} rows. {result}",
            )
        elif rows and prompt and a["rows"] != rows and sorted(rows) == sorted(a["rows"]):
            key = next(
                (
                    i
                    for i, c in enumerate(columns)
                    if c and c.casefold() in prompt.casefold() and all(len(r) > i for r in rows)
                ),
                None,
            )
            result = "The same rows appear in a different order."
            if key is not None and count <= 5:
                result = f"Read down the {columns[key]} column. It now goes {list_text([r[key] for r in rows])}."
            line = (
                f"Open {first} and type, {prompt}. Review the suggestion, then apply it. {result}",
                f"In {first}, ask for a change. {prompt}. Apply the suggestion and watch the order change. {result}",
            )
        else:
            result = (
                f"The list now has {len(b['items'])} entries." if b["items"] != a["items"] else ""
            )
            if a["rows"] != rows:
                result = f"There are now {count} rows."
            if not result and title and title != a["title"]:
                result = f"Now we're in {title}."
            if not result:
                extra = clean(b["excerpt"].removeprefix(a["excerpt"]), 85)
                if extra != b["excerpt"][:85] and extra:
                    result = f"The page shows {extra}."
            act = f"Enter {prompt}" if prompt else f"Choose {first}"
            last = g["actions"][-1]
            if len(g["actions"]) > 1 and last["op"] == "click":
                act += f", then choose {last['label']}"
            line = (
                f"{act}. {result}".strip(),
                f"Next, {act[0].lower() + act[1:]}. {result}".strip(),
            )
        lines.append(line)
    return lines


def web_intervals(marks):
    starts = [0]
    prior = "opening"
    for m in marks:
        if prior in ("confirmed", "opening") and m["event"] in ("click", "type", "select"):
            starts.append(m["at"])
        prior = m["event"]
    return list(zip(starts, starts[1:] + [marks[-1]["at"]]))


def terminal_plan(name, e, marks, ai):
    """Skip long compute waits. The uncut view and actual elapsed time remain in evidence."""
    t = {m["event"]: m["at"] for m in marks}
    a = t["exec"]
    end = t["end"]
    done = t["exit"]
    words = e["discovered"].split()
    example = words[words.index("--only") + 1] if "--only" in words[:-1] else ""
    target = "the " + example + " example" if example else "the example"
    opening = (
        f"Let's run {target} with {name} and check the result.",
        f"What does {name} produce with one command? Let's run {target}.",
    )
    if e.get("movie"):
        voice = " with a local voice" if "--voice" in words else ""
        opening = (
            f"One command in {name} turns {target} into a video{voice}. Let's play the result.",
            f"Can {name} render a video{voice}? Here we run {target} and open the output.",
        )
    elapsed = round(e["elapsed"])
    wait = done - a > 9
    start = done - 1.6 if wait else done
    ranges = [(0, a + 2.6 if wait else done)]
    pairs = [opening]
    movie = e.get("meta")
    files = e["files"]
    prefix = f"After {elapsed} seconds, " if wait else ""
    if movie:
        n = round(movie["seconds"], 1)
        result = (
            f"{prefix}the export is ready. It's a {n:g} second video with {movie['frames']} frames.",
            f"{prefix}the command finishes. Here's the {n:g} second movie, at {movie['width']} by {movie['height']}.",
        )
    elif files:
        result = (
            f"{prefix}the command finishes and saves {files[0]}.",
            f"{prefix}the first file is {files[0]}. Let's open it.",
        )
    else:
        text = clean(e["stdout"], 95)
        result = (
            f"{prefix}the terminal prints, {text}",
            f"{prefix}the command exits successfully. Here's the output. {text}",
        )
    pairs.append(tuple(s[0].upper() + s[1:] for s in result))
    play = next((m for m in marks if m["event"] == "play"), None)
    video_start = play["at"] - play["position"] if play else t.get("preview", end)
    ranges.append((start, t.get("text", video_start)))
    if "text" in t:
        n = len(e.get("cues", []))
        pair = (
            "Open the subtitle file. Each line is timed to the video. Now let's press play.",
            "The subtitles have their own file. Let's check them against the video.",
        )
        if n:
            pair = (
                f"Here's the subtitle file. It has {n} timed captions. Let's play the video.",
                pair[1],
            )
        pairs.append(pair)
        ranges.append((t["text"], video_start))
    clip = None
    if play:
        right = t["playback"]
        if movie["audio"] and e.get("cues"):
            cues = [c for c in e["cues"] if 0 <= c[0] < c[1] and c[1] <= right - video_start - 0.12]
            if cues:
                stop = min(cues[-1][1] + 0.45, right - video_start)
                clip = {"text": " ".join(c[2] for c in cues), "excerpt": (0, stop)}
                right = video_start + stop
        if not clip:
            w, h = movie["width"], movie["height"]
            pairs.append(
                (
                    f"Here's the movie in the player. It's running at {w} by {h} pixels.",
                    f"The playhead is moving through the exported video. The file contains {movie['frames']} frames.",
                )
            )
        ranges.append((video_start, right))
    elif "preview" in t:
        pairs.append(
            (
                f"Here's {files[0]}, opened straight from the output directory.",
                f"Now we can inspect {files[0]}.",
            )
        )
        ranges.append((t["preview"], t["return"]))
    if "return" in t:
        ranges.append((t["return"] - 0.45, end))
        if movie and movie["audio"] and movie["captions"]:
            pairs.append(
                (
                    "That one command produced the video, narration and captions.",
                    "The finished video has both a voice track and selectable captions.",
                )
            )
        else:
            pairs.append(
                (
                    "Back in the terminal, the command has exited successfully.",
                    "The terminal confirms a successful run.",
                )
            )
    texts = ai.story(pairs)
    if clip:
        texts.insert(-1, clip["text"])
    return texts, ranges, clip


def durations(texts, voice):
    import soundfile as sf

    return [sf.info(voice.raw(text)).duration + 0.72 for text in texts]


def edit(folder, raw, lead, texts, ranges, track, clip):
    """Encode chronological video ranges. No reconstruction or replacement imagery."""
    parts = []
    scenes = []
    cuts = []
    frames = 0
    for i, ((start, stop), line, needed) in enumerate(
        zip(ranges, texts, durations(texts, track), strict=True)
    ):
        cli.require(stop > start >= 0, "Invalid source window")
        real = stop - start
        sound = bool(clip and line == clip["text"])
        seconds = max(needed, real if sound else real / 1.65)
        size = round(seconds * FPS)
        if i == len(texts) - 1:
            size += (-(frames + size)) % FPS
        length = size / FPS
        factor = 1 if sound else length / real
        part = folder / f"cut{i}.mp4"
        filters = (
            f"setpts=(PTS-STARTPTS)*{factor:.8f},fps={FPS},"
            f"tpad=stop_mode=clone:stop_duration=2,trim=end_frame={size},settb=expr=1/{FPS},setpts=N,format=yuv420p"
        )
        cli.ff(
            "-ss",
            lead + start,
            "-t",
            real,
            "-i",
            raw,
            "-an",
            "-vf",
            filters,
            "-fps_mode",
            "cfr",
            "-r",
            FPS,
            "-frames:v",
            size,
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-threads",
            4,
            "-crf",
            16,
            part,
        )
        parts.append(part)
        scenes.append((frames / FPS + (0.02 if sound else 0.18), (frames + size) / FPS, line))
        cuts.append(
            {"start": lead + start, "end": lead + stop, "frames": size, "original_audio": sound}
        )
        frames += size
    dest = folder / "edit.mp4"
    cli.join(folder, parts, dest)
    return dest, scenes, frames // FPS, cuts
