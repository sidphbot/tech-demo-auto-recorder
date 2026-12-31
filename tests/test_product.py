"""Guard the product discovery boundary and the link from observations to film."""

import json
import os
import subprocess as sp
from unittest.mock import Mock

import pytest

from tech_demo.forge import capture, cli, director, product


def test_discovery_only_accepts_named_offline_exports(tmp_path):
    (tmp_path / "pyproject.toml").write_text('[project.scripts]\nmovie = "package.cli:main"\n')
    (tmp_path / "README.md").write_text("""# Movie
movie make --only demo --offline
movie make --only b --voice warm --offline
movie make --only samples --offline
movie make --only a --offline && echo no
movie make --only a --offline --out shared
movie upload --only a --network --offline
movie make --only a --voice --offline
movie make --only a
movie make --only ../file --offline
other make --only a --offline
""")
    info = capture.discover(tmp_path)
    assert info["name"] == "Movie"
    assert info["examples"] == [
        ["movie", "make", "--only", "demo", "--offline"],
        ["movie", "make", "--only", "b", "--voice", "warm", "--offline"],
    ]


def test_no_external_file_or_request(tmp_path):
    (tmp_path / "app.css").write_text("body {}")
    route = Mock()
    route.request.method = "GET"
    for path in [
        "https://example.net/app.css",
        capture.ORIGIN + "/%2e%2e/app.css",
        capture.ORIGIN + "/.env",
    ]:
        route.request.url = path
        capture.serve(tmp_path, route)
    assert route.abort.call_count == 3
    route.request.url = capture.ORIGIN + "/app.css"
    capture.serve(tmp_path, route)
    assert route.fulfill.call_args.kwargs["body"] == b"body {}"


def test_reject_export_links(tmp_path):
    (tmp_path / "escape.mp4").symlink_to(tmp_path.parent)
    with pytest.raises(ValueError, match="Unsafe output"):
        capture.regular(tmp_path)


def test_disallow_shell_build(tmp_path):
    (tmp_path / "package.json").write_text(
        json.dumps({"scripts": {"build": "node a.js && echo b"}})
    )
    with pytest.raises(ValueError, match="index.html"):
        capture.build_web(tmp_path, tmp_path, capture.discover(tmp_path))


def test_bad_cache_no_download(tmp_path, monkeypatch):
    net = Mock()
    monkeypatch.setattr(director.urllib.request, "urlopen", net)
    with pytest.raises(ValueError, match="Missing"):
        director.install(tmp_path, "vocab.txt", True)
    (tmp_path / "vocab.txt").write_text("different")
    with pytest.raises(ValueError, match="Corrupt"):
        director.install(tmp_path, "vocab.txt", True)
    net.assert_not_called()


def test_choice_cannot_write_script_or_command(monkeypatch):
    d = director.Director.__new__(director.Director)
    d.proof = {"choices": []}
    monkeypatch.setattr(d, "decode", lambda *a: "3. do something else")
    with pytest.raises(ValueError, match="invalid choice"):
        d.choose("choose", ["a", "b"])
    with pytest.raises(ValueError, match="invalid script"):
        d.story([("yes", "no")])
    monkeypatch.setattr(d, "decode", lambda *a: "BA [end of text]\n")
    assert d.story([("first", "second"), ("third", "fourth")]) == ["second", "third"]


def test_reported_numbers_only():
    def state(values, minutes):
        return {"items": values, "totals": [{"label": "Minutes", "value": str(minutes)}]}

    e = {
        "before": state(["A", "B", "C", "D"], 39),
        "after": state(["A", "C"], 16),
        "field": {"label": "Minutes", "value": 40},
        "new": 20,
        "detail": "Select videos",
        "example": "Shelf",
        "cards": 9,
        "source_edit": None,
    }
    scenes = product.web_story("Shelf", e)
    assert e["totals"] == ["39", "16"]
    assert "2 videos" in scenes[3][2]
    assert not any(x[0] == "code" for x in scenes)
    e["after"]["totals"] = []
    product.web_story("Shelf", e)
    assert e["totals"] == []


def test_no_unverified_movie(monkeypatch, tmp_path):
    def run(src, command, dest, runtime):
        (dest / "clip.mp4").write_bytes(b"sample")
        (dest / "clip.json").write_text('{"sha256":"not-a-match","frames":22}')
        return ""

    monkeypatch.setattr(capture, "sandbox", run)
    monkeypatch.setattr(
        capture,
        "inspected_media",
        lambda *a: {"audio": "aac", "captions": "mov_text", "frames": 22},
    )
    info = {
        "entries": {"app": "app:run"},
        "examples": [["app", "make", "--only", "test", "--offline"]],
    }
    ai = Mock()
    ai.rank.return_value = [0]
    ai.choose.return_value = 0
    with pytest.raises(ValueError, match="checksum"):
        capture.movie_run(tmp_path, tmp_path, info, ai)


def test_product_mode_requires_local_execution(monkeypatch):
    monkeypatch.delenv("DEMOFORGE_ISOLATED", raising=False)
    isolation = Mock(return_value=4)
    monkeypatch.setattr(product, "isolate", isolation)
    assert cli.run(["product", "--repo", "."]) == 4
    isolation.assert_called_once_with(["product", "--repo", "."])
    with pytest.raises(ValueError, match="local repository"):
        cli.run(["product", "--model", "external"])


@pytest.mark.skipif(
    not os.environ.get("DEMOFORGE_PRODUCT_TEST"), reason="requires installed offline assets"
)
def test_real_local_app(tmp_path):
    repo = tmp_path / "app"
    repo.mkdir()
    (repo / "README.md").write_text("# Reading list\n")
    (repo / "index.html").write_text("""<!doctype html><h1>Reading list</h1>
    <label>Limit<input type="number" value="4" oninput="document.querySelector('li').hidden=this.value<4"></label>
    <ul><li>Book one</li><li>Book two</li></ul>""")
    for args in [["init", "-q"], ["add", "."], ["commit", "-qm", "fixture"]]:
        sp.run(
            ["git", "-c", "user.name=Demo", "-c", "user.email=test@example.invalid", *args],
            check=True,
            cwd=repo,
        )
    out = tmp_path / "render"
    sp.run(
        ["demoforge", "product", "--repo", repo, "--offline", "--out", out], check=True, timeout=900
    )
    rec = cli.read(out / "Reading-list-Product.json")
    assert rec["evidence"]["capture"]["after"]["items"] == ["Book two"]
    assert rec["sha256"] == cli.sha(out / "Reading-list-Product.mp4")
