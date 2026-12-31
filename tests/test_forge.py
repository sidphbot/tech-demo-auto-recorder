"""Offline behavior checks and opt-in native integration tests."""

import hashlib
import json
import os
import subprocess as sp
from argparse import Namespace
from pathlib import Path
from unittest.mock import Mock

import pytest

from tech_demo.forge import cli, commands, source
from tech_demo.recording.compositor import concatenate_segments


@pytest.fixture
def repo(tmp_path):
    def run(*args):
        sp.run(
            ["git", "-c", "user.name=Demo", "-c", "user.email=demo@example.invalid", *args],
            check=True,
            cwd=tmp_path,
            capture_output=True,
        )

    run("init", "-q")
    (tmp_path / "main.py").write_text('raise RuntimeError("never run source")\n')
    run("add", "main.py")
    run("commit", "-m", "initial")
    (tmp_path / "main.py").write_text("def check_result():\n    return True\n")
    (tmp_path / "outside").symlink_to("/etc/hosts")
    run("add", "main.py", "outside")
    run("commit", "-m", "update")
    (tmp_path / "main.py").write_text("uncommitted")
    return tmp_path


def test_source(repo):
    head, base, changes = source.local(repo, None, "HEAD")
    assert base == source.revision(repo, "HEAD^")
    assert changes[0]["introduced"] == ["check_result"]
    assert "uncommitted" not in json.dumps(changes)
    assert source.local(repo, None, "HEAD~1")[1] is None
    assert source.local(repo, head, head)[2] == []


def test_snapshot(repo):
    folder = repo / "snapshot"
    folder.mkdir()
    commands.snapshot(repo, source.revision(repo, "HEAD"), folder)
    assert [p.name for p in folder.iterdir()] == ["main.py"]
    assert "check_result" in (folder / "main.py").read_text()


@pytest.mark.parametrize(
    "bad", ["--help", "https://foo", "a..b", "user@host", "head:secret", "stuff\nx"]
)
def test_bad_refs(bad):
    with pytest.raises(ValueError):
        source.ref(bad)


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com.evil/a/b",
        "file:///tmp/x",
        "http://example.org",
        "https://github.com/a/b",
    ],
)
def test_offline_never_fetches(url, monkeypatch):
    monkeypatch.setattr(source, "github", lambda *_: pytest.fail("offline network call"))
    with pytest.raises(ValueError):
        source.source_review(Namespace(repo=url, offline=True, model=None, pr=None))


def test_pr_uses_comparison_base(monkeypatch):
    httpx = pytest.importorskip("httpx")
    responses = {
        "pulls/7": {"head": {"sha": "aa"}, "base": {"sha": "bb"}},
        "commits/aa": {"sha": "aa"},
        "commits/bb": {"sha": "bb"},
        "compare/bb...aa": {
            "merge_base_commit": {"sha": "cc"},
            "files": [
                {
                    "filename": "main.py",
                    "additions": 2,
                    "deletions": 1,
                    "changes": 3,
                    "patch": "+def new_api():\n-pass",
                }
            ],
        },
    }
    real = httpx.Client

    def response(req):
        assert req.url.host == "api.github.com"
        return httpx.Response(200, json=responses[req.url.path.split("/repos/org/project/")[1]])

    monkeypatch.setattr(
        httpx, "Client", lambda **kw: real(transport=httpx.MockTransport(response), **kw)
    )
    head, base, changes = source.github("org/project", None, "HEAD", 7)
    assert head == "aa" and base == "cc" and changes[0]["introduced"] == ["new_api"]


def test_invalid_model_indices_fall_back(repo, monkeypatch):
    httpx = pytest.importorskip("httpx")
    bad = Mock()
    bad.json.return_value = {"response": '{"indices":[-1]}'}
    post = Mock(return_value=bad)
    monkeypatch.setattr(httpx, "post", post)
    _, planner = source.select(source.local(repo, None, "HEAD")[2], model="test")
    assert planner == "deterministic fallback" and post.call_count == 2


def test_examples(tmp_path):
    pytest.importorskip("fastapi")
    for name in ("checks.py", "traces.json", "read_logs.py"):
        (tmp_path / name).write_bytes((cli.ASSETS / name).read_bytes())
    for name in ("checks.py", "read_logs.py"):
        sp.run([cli.sys.executable, "-I", name], cwd=tmp_path, check=True)
    assert [r["status"] for r in cli.read(tmp_path / "proof/fastapi.json")["events"]] == [422, 201]
    assert [r["result"] for r in cli.read(tmp_path / "proof/uv.json")["runs"]] == [0, 1, 0, 0]
    assert cli.read(tmp_path / "proof/hotcb.json")["after"]["export_replay"]["final"] == "0.003"
    items = cli.read(cli.ASSETS / "ideas.json")
    assert len(items) == 10 and all(len(x["beats"]) == 3 and "contact" not in x for x in items)


def test_captions():
    assert cli.stamp(59.9999) == "00:01:00,000"
    assert cli.stamp(3600.125) == "01:00:00,125"
    assert "00:01:08,000" in cli.srt([(68, 70, "Ready")])


def test_old_driver_stops(monkeypatch):
    monkeypatch.setattr(cli.importlib.metadata, "version", lambda _: "1.62.0")
    with pytest.raises(ValueError, match="Unexpected Playwright"):
        cli.check_driver()


def test_driver_manifest():
    pytest.importorskip("playwright")
    assert cli.check_driver() == cli.CHROME


def test_malformed_browser_step(tmp_path, monkeypatch):
    pytest.importorskip("playwright")
    path = tmp_path / "steps.json"
    cli.write(path, {"html": "<p>Hi</p>", "steps": [{"action": "eval"}]})
    with pytest.raises(ValueError, match="Unsupported"):
        cli.checked_browser(path, tmp_path)


def test_missing_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "CACHE", tmp_path)
    with pytest.raises(ValueError, match="setup"):
        cli.setup(True, "am_michael")


def test_no_wrong_model(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "CACHE", tmp_path)
    cache = tmp_path / "renderer"
    cache.mkdir()
    for name in ("package.json", "package-lock.json"):
        (cache / name).write_bytes((cli.ASSETS / name).read_bytes())
    for name in cli.read(cache / "package.json")["dependencies"]:
        dest = cache / "node_modules" / name
        dest.mkdir(parents=True)
        (dest / "package.json").write_text("{}")
    (tmp_path / "kokoro-v1.0.onnx").write_bytes(b"wrong")
    with pytest.raises(ValueError, match="digest"):
        cli.setup(True, "am_michael")


def test_watch_failure_and_cache(repo, monkeypatch):
    out = repo / "movies"
    flags = [
        "watch",
        "--once",
        "--offline",
        "--repo",
        str(repo),
        "--out",
        str(out),
        "--tts",
        "none",
    ]
    fake = Mock(side_effect=ValueError("failed"))
    monkeypatch.setattr(cli, "setup", lambda *_: (repo, {}))
    monkeypatch.setattr(cli, "canvas", fake)
    assert cli.main(flags) == 1 and not list(out.glob("*.json"))
    name, panels, evidence = source.source_review(
        Namespace(
            repo=str(repo), base=None, head="HEAD", offline=True, model=None, pr=None, duration=30
        )
    )
    movie = out / (name + ".mp4")
    movie.write_bytes(b"checked")
    plan = json.dumps(panels, sort_keys=True, ensure_ascii=False).encode("utf-8")
    evidence["scenes_sha256"] = hashlib.sha256(plan).hexdigest()
    evidence["renderer_sha256"] = cli.sha(cli.ASSETS / "review.cjs")
    for suffix in [".gif", ".srt", ".md"]:
        movie.with_suffix(suffix).touch()
    cli.write(
        movie.with_suffix(".json"),
        {
            "evidence": evidence,
            "seconds": 30,
            "voice": "silent",
            "sha256": cli.sha(movie),
            "models": {},
        },
    )
    assert cli.main(flags) == 0 and fake.call_count == 1
    with monkeypatch.context() as patch:
        panels[0]["text"] = "Updated narration."
        patch.setattr(cli, "source_review", lambda args: (name, panels, evidence.copy()))
        assert cli.main(flags) == 1 and fake.call_count == 2
    movie.write_bytes(b"changed")
    assert cli.main(flags) == 1 and fake.call_count == 3


def test_no_unpinned_containers():
    with pytest.raises(ValueError, match="digest"):
        commands.checked_cli(Namespace(image="python:latest"))


def test_cli_checks_match_status_and_text(repo, monkeypatch):
    fake = Mock()
    fake.check_output.return_value = b"true\n"
    monkeypatch.setattr(commands, "sp", fake)

    def execute(args, **kw):
        assert "--network=none" in args and "--pull=never" in args
        assert "--cap-drop=all" in args and "--read-only" in args
        assert "shell" not in kw
        kw["stdout"].write(b"tech_demo.cli:app\ntech_demo.forge.cli:main")
        return sp.CompletedProcess(args, 0)

    fake.run.side_effect = execute
    args = Namespace(
        workflow=cli.ASSETS / "commands.json",
        repo=repo,
        head="HEAD",
        image="localhost/demo@sha256:" + "1" * 64,
    )
    assert len(commands.checked_cli(args)[1]) == 2
    recipe = cli.read(args.workflow)
    recipe["steps"][0]["expect"] = "missing"
    args.workflow = repo / "steps.json"
    cli.write(args.workflow, recipe)
    with pytest.raises(ValueError, match="CLI check"):
        commands.checked_cli(args)


def test_concat_uses_safe_generated_names(tmp_path, monkeypatch):
    first = tmp_path / "clip'\nfile extra"
    second = tmp_path / "two.mp4"
    for path in (first, second):
        path.write_bytes(b"clip")

    def check(cmd, **kwargs):
        assert cmd[cmd.index("-safe") + 1] == "1"
        assert Path(cmd[cmd.index("-i") + 1]).read_text() == "file part0.mp4\nfile part1.mp4\n"
        return sp.CompletedProcess(cmd, 0)

    monkeypatch.setattr(sp, "run", check)
    concatenate_segments([str(first), str(second)], str(tmp_path / "joined.mp4"))
    assert first.is_file() and second.is_file()


@pytest.mark.skipif(not os.getenv("DEMOFORGE_BROWSER_TEST"), reason="needs pinned Chromium")
def test_browser_recipe(tmp_path):
    _, panels, _ = cli.checked_browser(cli.ASSETS / "counter.json", tmp_path)
    assert len(panels) == 2 and (tmp_path / "frame1.png").is_file()


@pytest.mark.skipif(
    not os.getenv("DEMOFORGE_RENDER_TEST"), reason="needs cache and native renderer"
)
def test_media(tmp_path):
    out = tmp_path / "a ' quoted folder"
    assert cli.main(["reproduce", "--only", "hotcb", "--offline", "--out", str(out)]) == 0
    assert (out / "hotcb.gif").read_bytes().startswith(b"GIF")
    report = cli.read(out / "hotcb.json")
    assert report["frames"] == 600 and report["voice"] == "am_michael"
