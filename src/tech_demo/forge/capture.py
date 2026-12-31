"""Discover a local application and collect evidence from a clean Git snapshot."""

import json
import mimetypes
import re
import shlex
import shutil
import stat
import subprocess as sp
import sys
import tempfile
import tomllib
from pathlib import Path
from urllib.parse import unquote, urlsplit

from . import cli
from .director import BROWSER, HOME

ORIGIN = "https://product.invalid"
VIEW = {"width": 1344, "height": 850}
SAFE = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_./-]{0,119}")


def clean(text, n=110):
    return " ".join(str(text).split())[:n]


def isolated_argv(src, argv, dest, runtime=False):
    """Expose just an isolated working copy, runtime and a bounded output directory."""
    args = [
        "unshare",
        "--user",
        "--map-current-user",
        "--net",
        "bwrap",
        "--unshare-user",
        "--unshare-pid",
        "--unshare-ipc",
        "--unshare-uts",
        "--new-session",
        "--die-with-parent",
        "--cap-drop",
        "ALL",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--symlink",
        "usr/bin",
        "/bin",
        "--proc",
        "/proc",
        "--dev",
        "/dev",
        "--size",
        "536870912",
        "--tmpfs",
        "/tmp",
        "--ro-bind-try",
        "/etc/alternatives",
        "/etc/alternatives",
        "--ro-bind-try",
        "/etc/fonts",
        "/etc/fonts",
        "--ro-bind",
        str(Path(shutil.which("node")).resolve()),
        "/tools/node",
        "--ro-bind",
        str(src),
        "/repo",
        "--bind",
        str(dest),
        "/export",
        "--chdir",
        "/repo",
    ]
    env = {
        "PATH": "/tools:/usr/bin",
        "HOME": "/tmp",
        "TMPDIR": "/tmp",
        "LC_ALL": "C.UTF-8",
        "ORT_DISABLE_TELEMETRY": "1",
        "UV_OFFLINE": "1",
        "UV_PYTHON_DOWNLOADS": "never",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if runtime:
        # Use the snapshot's Python sources, never an editable entry point from another checkout.
        base = Path(sys.base_prefix)
        if not base.is_relative_to("/usr"):
            args += ["--ro-bind", str(base), str(base)]
        import sysconfig

        args += [
            "--ro-bind",
            sysconfig.get_paths()["purelib"],
            "/deps",
            "--ro-bind",
            str(Path(shutil.which("uv")).resolve()),
            "/tools/uv",
            "--ro-bind",
            str(cli.CACHE / "renderer"),
            "/cache/renderer",
            "--dir",
            "/cache/speech",
        ]
        for key in cli.PINS:
            args += ["--ro-bind", str(cli.CACHE / key), "/cache/" + key]
        env.update(DEMOFORGE_CACHE="/cache", PYTHONPATH="/repo/src:/repo:/deps")
        if sys.prefix != sys.base_prefix:
            args += ["--ro-bind", sys.prefix, "/venv"]
            env["PATH"] = "/tools:/venv/bin:/usr/bin"
        else:
            args += ["--symlink", str(Path(sys.executable).resolve()), "/tools/python"]
    else:
        (src / "dist").mkdir(exist_ok=True)
        args += ["--bind", str(dest), "/repo/dist"]
    args += [
        "--",
        "prlimit",
        "--core=0",
        "--cpu=720",
        "--nproc=256",
        "--fsize=201326592",
        "--nofile=1024",
        "--",
        *argv,
    ]
    return args, env


def sandbox(src, argv, dest, runtime=False):
    args, env = isolated_argv(src, argv, dest, runtime)
    with tempfile.TemporaryFile() as logs:
        result = sp.run(
            args,
            stdin=sp.DEVNULL,
            stdout=logs,
            stderr=sp.STDOUT,
            env=env,
            timeout=900 if runtime else 80,
            check=False,
        )
        logs.seek(0)
        data = logs.read(200000)
    if result.returncode:
        raise ValueError(
            f"Isolated example exited {result.returncode}. {clean(data.decode('utf-8', 'replace')[-700:], 700)}"
        )
    return data.decode("utf-8", "replace")


def regular(root):
    # Reject symlinks, special files, and oversized output before reading from a child.
    total = 0
    files = []
    for p in root.rglob("*"):
        mode = p.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        cli.require(
            stat.S_ISREG(mode) and p.resolve().is_relative_to(root.resolve()),
            "Unsafe output file",
        )
        total += p.stat().st_size
        files.append(p)
        cli.require(len(files) <= 2500 and total <= 300_000_000, "Oversized example output")
    return sorted(files)


def discover(src):
    readme = next((p for p in src.iterdir() if p.name.lower() == "readme.md"), None)
    docs = readme.read_text(errors="replace")[:80000] if readme else ""
    package = src / "package.json"
    manifest = src / "pyproject.toml"
    node = cli.read(package) if package.is_file() else {}
    project = tomllib.loads(manifest.read_text()).get("project", {}) if manifest.is_file() else {}
    title = re.search(r"^#\s+([\w .+-]{2,45})", docs, re.MULTILINE)
    name = clean(
        title[1] if title else node.get("name") or project.get("name") or "Local app",
        36,
    )
    description = next(
        (clean(p, 260) for p in docs.split("\n\n") if p.strip() and p[0].isalpha()), ""
    )
    entries = project.get("scripts", {})
    clips = []
    for line in docs.splitlines():
        try:
            terms = shlex.split(line.strip().removeprefix("$ "))
        except ValueError:
            continue
        if not terms or terms[0] not in entries or "--offline" not in terms:
            continue
        # Narrow interface for offline programs which export a named sample.
        if not re.fullmatch(
            r"[a-zA-Z0-9_-]+ [a-zA-Z0-9_-]+ --only [a-zA-Z0-9_-]+(?: --voice [a-zA-Z0-9_-]+)? --offline",
            " ".join(terms),
        ) or any(t.startswith("-") for t in (terms[1], terms[3], terms[-2])):
            continue
        if (
            "--only" not in terms
            or "--out" in terms
            or not re.fullmatch(r"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*:[a-zA-Z_]\w*", entries[terms[0]])
        ):
            continue
        n = terms.index("--only") + 1
        if (
            n >= len(terms)
            or not SAFE.fullmatch(terms[n])
            or terms[n] in ("all", "samples", "portfolio")
        ):
            continue
        clips.append(terms)
    pages = sorted(src.rglob("index.html"))
    build = node.get("scripts", {}).get("build", "")
    return {
        "name": name,
        "description": description,
        "examples": clips,
        "entries": entries,
        "pages": pages,
        "build": build,
        "docs": docs,
    }


def inspected_media(path):
    probe = sp.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-f",
            "mov",
            "-show_streams",
            "-of",
            "json",
            path,
        ],
        timeout=30,
    )
    streams = json.loads(probe)["streams"]

    def stream(kind):
        return next((s for s in streams if s["codec_type"] == kind), {})

    v = stream("video")
    w, h = int(v["width"]), int(v["height"])
    secs = float(v["duration"])
    cli.require(
        320 <= w <= 4096 and 180 <= h <= 2400 and 1 <= secs <= 180 and v["codec_name"] == "h264",
        "Expected short H.264 movie",
    )
    return {
        "width": w,
        "height": h,
        "seconds": secs,
        "frames": int(v["nb_frames"]),
        "audio": stream("audio").get("codec_name"),
        "captions": stream("subtitle").get("codec_name"),
    }


def movie_run(src, folder, info, ai):
    examples = info["examples"][:9]
    question = "Which individual command will show a small, finished example with spoken narration?"
    order = ai.rank(question, [" ".join(x) for x in examples])
    candidates = [examples[i] for i in order]
    chosen = candidates[ai.choose(question, [" ".join(x) for x in candidates])]
    dest = folder / "export"
    dest.mkdir()
    module, method = info["entries"][chosen[0]].split(":")
    bootstrap = (
        "import importlib,sys,pathlib; m,f,name=sys.argv[1:4]; sys.argv=[name,*sys.argv[4:]]; "
        "mod=importlib.import_module(m); "
        "pathlib.Path(mod.__file__).resolve().relative_to('/repo'); "
        "sys.exit(getattr(mod, f)())"
    )
    command = [*chosen, "--out", "/export"]
    print("Launching", shlex.join(command), flush=True)
    logs = sandbox(src, ["python", "-c", bootstrap, module, method, *command], dest, runtime=True)
    files = regular(dest)
    films = [p for p in files if p.suffix == ".mp4"]
    cli.require(len(films) == 1, "Example must produce a single video")
    film = films[0]
    meta = inspected_media(film)
    cli.require(meta["audio"] and meta["captions"], "Example needs audio and subtitles")
    receipt = cli.read(film.with_suffix(".json"))
    digest = cli.sha(film)
    cli.require(
        digest == receipt["sha256"] and meta["frames"] == receipt["frames"],
        "Movie checksum or frames differ",
    )
    subs = film.with_suffix(".srt").read_text()
    cues = receipt["cues"]
    cli.require(
        len(cues) > 1 and subs.strip() == cli.srt(cues).strip(),
        "Subtitles differ from generated cues",
    )
    cli.require(film.with_suffix(".gif").read_bytes()[:4] == b"GIF8", "Missing preview")
    cli.ff(
        "-xerror",
        "-protocol_whitelist",
        "file",
        "-f",
        "mov",
        "-i",
        film,
        "-map",
        "0:v",
        "-map",
        "0:a",
        "-f",
        "null",
        "-",
    )
    cli.ff(
        "-protocol_whitelist",
        "file",
        "-f",
        "mov",
        "-i",
        film,
        "-vf",
        "fps=8,scale=864:486",
        "-frames:v",
        str(min(200, int(meta["seconds"] * 8))),
        folder / "clip%03d.jpg",
    )
    count = len(list(folder.glob("clip*.jpg")))
    cli.require(count >= 8, "Too few preview frames")
    pcm = sp.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-protocol_whitelist",
            "file",
            "-f",
            "mov",
            "-i",
            film,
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
        timeout=60,
    )
    import numpy as np

    y = np.frombuffer(pcm, dtype="<i2").astype(float)
    cli.require(
        all(
            0 <= a < b <= meta["seconds"] and np.max(np.abs(y[int(a * 8000) : int(b * 8000)])) > 200
            for a, b, _ in cues
        ),
        "No audible signal during a subtitle",
    )
    wave = [round(float(np.max(np.abs(c))) / 32768, 3) for c in np.array_split(y, 150)]
    # Only export the documented media and its matching sidecars.
    parts = [film.with_suffix(s) for s in (".mp4", ".gif", ".srt", ".md", ".json")]
    cli.require(all(p in files for p in parts), "Missing output artifacts")
    return {
        "kind": "media",
        "command": command,
        "exit": 0,
        "log": clean(logs.splitlines()[-1] if logs else "", 125),
        "meta": meta,
        "file": film.name,
        "example": chosen[chosen.index("--only") + 1],
        "files": [{"name": p.name, "size": p.stat().st_size, "hash": cli.sha(p)} for p in parts],
        "cues": cues,
        "wave": wave,
        "frames": count,
        "scope": clean(receipt["evidence"]["scope"]),
        "voice": clean(receipt["voice"], 32),
    }, parts


def build_web(src, folder, info):
    web = src
    log = ""
    command = info["build"]
    # No shell, installs, package hooks or arbitrary model-generated commands.
    if match := re.fullmatch(r"node\s+([a-zA-Z0-9_./-]+\.(?:js|mjs|cjs))", command):
        script = match[1]
        cli.require(
            SAFE.fullmatch(script) and ".." not in script and (src / script).is_file(),
            "Unsafe build path",
        )
        web = folder / "build"
        web.mkdir()
        log = sandbox(src, ["node", script], web)
    pages = [p for p in regular(web) if p.name == "index.html" and p.stat().st_size < 500000]
    cli.require(pages, "No static index.html in app or build")
    page = min(pages, key=lambda p: (len(p.relative_to(web).parts), len(str(p))))
    return web, page.relative_to(web).as_posix(), clean(log)


def serve(root, route):
    u = urlsplit(route.request.url)
    name = unquote(u.path[1:])
    if (
        f"{u.scheme}://{u.netloc}" == ORIGIN
        and route.request.method == "GET"
        and "\\" not in name
        and "\x00" not in name
    ):
        file = (root / name).resolve()
        if (
            file.is_relative_to(root.resolve())
            and file.suffix.lower()
            in {
                ".html",
                ".htm",
                ".js",
                ".mjs",
                ".css",
                ".svg",
                ".json",
                ".png",
                ".jpg",
                ".woff2",
                ".webp",
                ".ico",
            }
            and file.is_file()
            and file.stat().st_size < 8000000
        ):
            mime = (
                "text/javascript"
                if file.suffix in (".js", ".mjs")
                else mimetypes.guess_type(name)[0]
            )
            return route.fulfill(
                body=file.read_bytes(),
                content_type=mime or "application/octet-stream",
                headers={
                    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; form-action 'none'; object-src 'none'; frame-src 'none'; base-uri 'none'"
                },
            )
    return route.abort()


def observe(page):
    return page.evaluate("""() => {
      const shown=e=>e.getBoundingClientRect().width>0 && e.getBoundingClientRect().height>0;
      const str=e=>(e?.innerText||'').trim().replace(/\\s+/g,' ').slice(0,100);
      const groups=[...document.querySelectorAll('.results, [role=list], tbody, .items, ul, .cards')].filter(shown);
      const group=groups.find(g=>g.children.length && !g.closest('nav,header,footer'));
      const items=group?[...group.children].filter(shown).map(e=>str(e.querySelector('b,h3,h4,strong,td')||e)).slice(0,50):[];
      const box=e=>{if(!e)return null; const b=e.getBoundingClientRect();return [b.x,b.y,b.width,b.height].map(Math.round)};
      const fields=[...document.querySelectorAll('input[type=number]')].map((e,i)=>({i, label:str(e.labels?.[0])||e.getAttribute('aria-label')||e.name,value:e.valueAsNumber, box:box(e)})).filter(e=>e.box[2]&&e.label&&e.value>=1);
      const totals=[...document.querySelectorAll('.report > div')].filter(shown).map(e=>({label:str(e.querySelector('small')),value:str(e.querySelector('strong'))})).slice(0,8);
      return {title:str(document.querySelector('h1')),items,box:box(group),fields,totals};
    }""")


def numeric_trial(page, field, initial, grab):
    target = page.locator('input[type="number"]').nth(field["i"])
    old = int(field["value"])
    for new in dict.fromkeys([max(1, old // 2), max(1, old - 1)]):
        target.select_text()
        grab("selected")
        target.fill(str(new))
        target.press("Tab")
        page.wait_for_function(
            """n=>[...document.querySelectorAll('input[type=number]')].some(x=>x.valueAsNumber===n)""",
            arg=new,
        )
        after = observe(page)
        if (
            any(f["i"] == field["i"] and f["value"] == new for f in after["fields"])
            and 0 < len(after["items"]) < len(initial["items"])
            and set(after["items"]) < set(initial["items"])
        ):
            return new, after
        if after["items"] != initial["items"]:
            break
    return None


def web_run(src, folder, info, ai):
    from playwright.sync_api import Error, sync_playwright

    cli.check_driver()
    root, start, build_log = build_web(src, folder, info)
    origin = ORIGIN + "/" + start
    with sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=str(HOME / BROWSER / "chrome-headless-shell"),
            chromium_sandbox=True,
            headless=True,
            timeout=30000,
        )
        try:
            cli.require(browser.version == cli.CHROME, "Mismatched browser")
            ctx = browser.new_context(
                viewport=VIEW,
                accept_downloads=False,
                service_workers="block",
                permissions=[],
                reduced_motion="reduce",
            )
            ctx.set_default_timeout(4500)
            ctx.route("**/*", lambda route: serve(root, route))
            ctx.route_web_socket("**/*", lambda ws: ws.close())
            page = ctx.new_page()
            page.goto(origin)
            page.wait_for_selector("h1, input[type=number]")

            def grab(tag):
                cli.require(
                    page.url.split("#")[0] == origin and len(ctx.pages) == 1,
                    "Unexpected navigation",
                )
                page.screenshot(path=folder / (tag + ".png"), animations="disabled", caret="hide")

            grab("gallery")
            cards = page.locator('a[href^="#"]').evaluate_all("""els=>els.map((el,i)=>({
                i,title:el.querySelector('h3,h2,strong')?.innerText,detail:el.querySelector('p')?.innerText||''
                })).filter(x=>x.title).slice(0,60)""")
            cards = [
                {
                    "i": c["i"],
                    "title": clean(c["title"], 60),
                    "detail": clean(c["detail"]),
                }
                for c in cards
            ]
            if cards:
                task = (
                    "Show a useful example with a numeric control that narrows down a list of results. "
                    + info["description"][:90]
                )
                order = ai.rank(task, [c["title"] + " " + c["detail"] for c in cards])
                best = [cards[i] for i in order[:5]]
                choice = ai.choose(
                    "Pick a useful everyday example with a measurable limit and a list of results.",
                    [c["title"] + " " + c["detail"] for c in best],
                )
                best.insert(0, best.pop(choice))
            else:
                best = [{"title": info["name"], "detail": info["description"]}]
            attempts = []
            for card in best:
                try:
                    if cards:
                        page.goto(origin)
                        page.reload()
                        link = page.locator('a[href^="#"]').nth(card["i"])
                        link.scroll_into_view_if_needed()
                        cli.require(
                            clean(link.locator("h3,h2,strong").first.inner_text(), 60)
                            == card["title"],
                            "Card changed",
                        )
                        box = link.bounding_box()
                        grab("pick")
                        link.click()
                        page.get_by_role("heading", name=card["title"], exact=True).first.wait_for()
                    else:
                        box = None
                        grab("pick")
                    initial = observe(page)
                    if len(initial["items"]) < 2 or not initial["fields"]:
                        attempts.append(card["title"])
                        continue
                    field = initial["fields"][0]
                    if (
                        not float(field["value"]).is_integer()
                        or field["value"] <= 1
                        or len(field["label"]) > 36
                    ):
                        continue
                    grab("before")
                    result = numeric_trial(page, field, initial, grab)
                    if not result:
                        attempts.append(card["title"])
                        continue
                    new, after = result
                    grab("after")
                    buttons = page.get_by_role(
                        "button", name=re.compile("^(split|code|source|canvas)$", re.IGNORECASE)
                    )
                    view = ""
                    action = None
                    source_edit = None
                    graphs = False
                    if buttons.count():
                        button = page.get_by_role(
                            "button", name=re.compile("^split$", re.IGNORECASE)
                        )
                        button = button.first if button.count() else buttons.first
                        view = clean(button.inner_text(), 32)
                        action = button.bounding_box()
                        button.click()
                        page.locator(
                            "textarea:visible,pre:visible,canvas:visible,[role=tree]:visible"
                        ).first.wait_for()
                        grab("inside")
                        editor = page.locator("textarea:visible")
                        graphs = page.locator(".graph .node:visible").count() > 1
                        if editor.count() == 1:
                            code = editor.input_value()
                            label = field["label"].lower()
                            pattern = (
                                r"(?im)\b" + re.escape(label) + r"\s*=\s*(" + str(new) + r")\s*$"
                            )
                            matches = list(re.finditer(pattern, code))
                            if len(matches) == 1:
                                a, b = matches[0].span(1)
                                old = str(int(field["value"]))
                                source_edit = {
                                    "from": code[a:b],
                                    "to": old,
                                    "line": clean(matches[0][0]),
                                    "box": editor.bounding_box(),
                                    "row": code[:a].count("\n"),
                                    "style": editor.evaluate(
                                        """e=>{const s=getComputedStyle(e); return [parseFloat(s.paddingTop)-e.scrollTop,parseFloat(s.lineHeight)||parseFloat(s.fontSize)*1.5]}"""
                                    ),
                                }
                                editor.evaluate(
                                    "(e,range)=>{e.focus(); e.setSelectionRange(...range)}",
                                    [len(code[:k].encode("utf-16-le")) // 2 for k in (a, b)],
                                )
                                grab("edit")
                                page.keyboard.insert_text(old)
                                cli.require(
                                    editor.input_value() == code[:a] + old + code[b:],
                                    "Unexpected code edit",
                                )
                                grab("edited")
                    else:
                        grab("inside")
                    # Return to the app view and prove that the original list comes back.
                    if view:
                        app = page.get_by_role(
                            "button", name=re.compile("^(app|preview|results)$", re.IGNORECASE)
                        )
                        if app.count():
                            app.first.click()
                    target = page.locator('input[type="number"]').nth(field["i"])
                    if not source_edit:
                        target.fill(str(int(field["value"])))
                        target.press("Tab")
                    cli.require(
                        target.input_value() == str(int(field["value"])),
                        "Original value not restored",
                    )
                    restored = observe(page)
                    cli.require(
                        restored["items"] == initial["items"]
                        and restored["totals"] == initial["totals"],
                        "Result was not reversible",
                    )
                    grab("restored")
                    names = [
                        "gallery",
                        "pick",
                        "before",
                        "after",
                        "inside",
                        "restored",
                        "selected",
                    ] + (["edit", "edited"] if source_edit else [])
                    images = [folder / (n + ".png") for n in names]
                    cli.require(cli.sha(images[2]) != cli.sha(images[3]), "Unchanged pixels")
                    return {
                        "kind": "web",
                        "browser": browser.version,
                        "entry": start,
                        "build": build_log,
                        "cards": len(cards),
                        "source_edit": source_edit,
                        "graph": graphs,
                        "action": action,
                        "attempted": attempts,
                        "example": card["title"],
                        "detail": card["detail"],
                        "cardBox": box,
                        "field": field,
                        "new": new,
                        "before": initial,
                        "after": after,
                        "inside": view,
                        "restored": restored,
                        "screens": {p.name: cli.sha(p) for p in images},
                    }, images
                except (Error, ValueError):
                    attempts.append(card["title"])
            raise ValueError("No verifiable reversible list change in " + repr(attempts))
        finally:
            browser.close()
