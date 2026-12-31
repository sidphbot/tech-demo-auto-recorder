"""Independent apps with no product-specific recipes."""

import json
from unittest.mock import Mock

import pytest

from tech_demo.forge import cli, console, reel, scout, walk


@pytest.mark.parametrize(
    "line",
    [
        "python ../../outside.py",
        "node example.js --deploy",
        "python -c print",
        "python foo.py && curl example",
        "python foo.py --auth",
        "sudo node app.js",
        "npm install",
        "python demo.py | bash",
        "tool send",
        "tool /etc/passwd",
        "node example.js --password foo",
        "python demo.py > leak",
        "python $USER.py",
    ],
)
def test_command_policy(line):
    assert scout.words(line) == []


def test_discovery(tmp_path):
    (tmp_path / "README.md").write_text(
        "# Letters\n\n$ python cli.py count words\nnpm run demo\npython missing.py\n"
    )
    (tmp_path / "package.json").write_text(
        json.dumps({"scripts": {"demo": "node hello.js", "demo2": "node hello.js && echo no"}})
    )
    for f in ("cli.py", "hello.js", "example.py"):
        (tmp_path / f).touch()
    commands = scout.inventory(tmp_path)["commands"]
    assert commands["python cli.py count words"]["argv"] == ["python", "cli.py", "count", "words"]
    assert commands["npm run demo"]["argv"] == ["node", "hello.js"]
    assert commands["python example.py"]["source"] == "example file"
    assert "npm run demo2" not in commands and "python missing.py" not in commands


def test_no_docs(tmp_path):
    (tmp_path / "examples").mkdir()
    (tmp_path / "examples" / "sum.py").write_text("print(2+2)")
    assert list(scout.inventory(tmp_path)["commands"]) == ["python examples/sum.py"]
    (tmp_path / "examples" / "sum.py").unlink()
    with pytest.raises(ValueError, match="No supported"):
        scout.pick_command(Mock(), scout.inventory(tmp_path))


def test_guidance_only_matches_controls():
    step = scout.guides("1. Click **Add**.\n2. Select “Week” and **Apply**.\n")[0][1]
    controls = [
        {"type": "button", "label": s, "i": i}
        for i, s in enumerate(("Delete", "Upload", "Login", "Apply", "Week"))
    ]
    choices = walk.candidates({"controls": controls}, step)
    assert [a["label"] for a in choices] == ["Apply", "Week"]
    assert walk.guided_choice(choices, step, True)["label"] == "Week"
    assert walk.guided_choice(choices, step, False)["label"] == "Apply"


def test_replay_rejects_mutation():
    state = {
        "text": "Distance 12",
        "title": "Distance",
        "modal": False,
        "columns": [],
        "rows": [],
        "items": ["12"],
        "code": False,
        "graph": False,
        "controls": [],
    }
    expected = walk.summary(state)
    assert not walk.evidence(state, state)
    walk.confirm(expected, state)
    walk.confirm(expected, state | {"text": "Distance 12. Saved"})
    with pytest.raises(ValueError):
        walk.confirm(
            expected,
            state
            | {"controls": [{"label": "On", "type": "checkbox", "value": "on", "checked": True}]},
        )
    with pytest.raises(ValueError):
        walk.confirm(expected, state | {"items": ["48"]})


def test_live_form_without_tutorial(monkeypatch):
    state = {
        "text": "Grocery list",
        "title": "Groceries",
        "modal": False,
        "columns": [],
        "rows": [],
        "items": [],
        "code": False,
        "graph": False,
        "controls": [
            {"type": "text", "i": 0, "label": "Item", "value": "", "hint": "", "checked": False},
            {"type": "button", "i": 1, "label": "Add", "checked": False},
        ],
    }
    ai = Mock()
    ai.rank.side_effect = lambda goal, options: list(range(len(options)))
    ai.choose.return_value = 0
    monkeypatch.setattr(walk, "view", lambda p: state)
    after = state | {"items": ["Plan a weekend hike"]}
    monkeypatch.setattr(
        walk,
        "perform",
        lambda p, a: (
            state
            | {"controls": [state["controls"][0] | {"value": a["value"]}, state["controls"][1]]}
            if a["op"] == "type"
            else after
        ),
    )
    groups, _ = walk.explore(None, {"docs": "", "description": "A list"}, ai, 2)
    assert [a["op"] for a in groups[0]["actions"]] == ["type", "click"]
    assert groups[0]["after"]["items"] == after["items"]


def test_terminal_drops_long_wait():
    marks = [{"event": kind, "at": t} for kind, t in [("exec", 4), ("exit", 58), ("end", 65)]]
    ai = Mock()
    ai.story.side_effect = lambda pairs: [p[0] for p in pairs]
    text, windows, clip = reel.terminal_plan(
        "Words",
        {"elapsed": 54, "discovered": "python example.py", "files": [], "stdout": "42 words"},
        marks,
        ai,
    )
    assert len(windows) == len(text) == 2 and not clip
    assert windows[0][1] < windows[1][0] and "42 words" in text[1]


def test_preview_rejects_symlink(tmp_path):
    (tmp_path / "secret.txt").symlink_to(tmp_path.parent)
    with pytest.raises(ValueError):
        console.outputs(tmp_path)


def test_no_recipe(tmp_path):
    with pytest.raises(ValueError, match="local repository"):
        cli.run(["explore", "--repo", str(tmp_path), "--workflow", "script.json"])


def test_cuts_keep_frame_clock(tmp_path, monkeypatch):
    import shutil
    import subprocess

    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("Needs FFmpeg and ffprobe")
    raw = tmp_path / "input.webm"
    cli.ff("-f", "lavfi", "-i", "testsrc2=s=160x96:r=24:d=5", "-c:v", "libvpx", raw)
    monkeypatch.setattr(reel, "durations", lambda *args: [1.01, 1.53, 1.77])
    movie, _, length, cuts = reel.edit(
        tmp_path, raw, 0, ["a", "b", "c"], [(0, 1.3), (1.3, 3.2), (3.2, 4.9)], None, None
    )
    stream = json.loads(
        subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", movie])
    )["streams"][0]
    assert int(stream["nb_frames"]) == length * 24 == sum(c["frames"] for c in cuts)
    assert abs(float(stream["duration"]) - length) < 0.01
