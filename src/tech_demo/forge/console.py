"""Record a real PTY in xterm.js. Accept only the prevalidated argv for this run."""

import fcntl
import mimetypes
import os
import pty
import re
import struct
import subprocess as sp
import termios
import time
from urllib.parse import urlsplit

from . import cli
from .capture import ORIGIN, clean, inspected_media, isolated_argv, regular
from .screen import Take, session

SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,70}$")
TEXT = {".txt", ".md", ".srt", ".csv", ".json", ".log"}
PICTURE = {".png", ".jpg", ".jpeg", ".webp", ".gif"}


def serve_console(modules, files, route):
    req = route.request
    url = urlsplit(req.url)
    if f"{url.scheme}://{url.netloc}" != ORIGIN or req.method != "GET":
        return route.abort()
    lib = modules / "@xterm/xterm"
    mapping = {
        "/": cli.ASSETS / "terminal.html",
        "/xterm.js": lib / "lib/xterm.js",
        "/xterm.css": lib / "css/xterm.css",
    }
    file = mapping.get(url.path) or files.get(url.path)
    if not file:
        return route.abort()
    hdr = {
        "Content-Security-Policy": "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; media-src 'self'; img-src 'self' data:; connect-src 'none'; object-src 'none'; base-uri 'none'",
        "X-Content-Type-Options": "nosniff",
    }
    mime = mimetypes.guess_type(file.name)[0] or "application/octet-stream"
    if file.suffix == ".mp4":
        size = file.stat().st_size
        r = re.fullmatch(r"bytes=(\d+)-(\d*)", req.headers.get("range", ""))
        if r:
            start, end = int(r[1]), min(int(r[2] or size - 1), size - 1)
            if not 0 <= start <= end < size:
                return route.fulfill(status=416)
            hdr.update({"Accept-Ranges": "bytes", "Content-Range": f"bytes {start}-{end}/{size}"})
            with file.open("rb") as f:
                f.seek(start)
                return route.fulfill(
                    status=206, body=f.read(end - start + 1), headers=hdr, content_type=mime
                )
    return route.fulfill(path=file, content_type=mime, headers=hdr)


def clean_terminal(data):
    return re.sub(
        r"[^\x20-\x7e\n\r\t]",
        "",
        re.sub(r"\x1b\[[0-9;]*[a-zA-Z]", "", data.decode("utf8", "replace")),
    )


def outputs(dest):
    paths = []
    for f in regular(dest):
        if (
            f.suffix.lower() not in TEXT | PICTURE | {".mp4"}
            or not SAFE_NAME.fullmatch(f.name)
            or not f.stat().st_size
        ):
            continue
        if f.stat().st_size > 45_000_000:
            continue
        paths.append(f)
    paths.sort(
        key=lambda f: (f.suffix != ".mp4", f.suffix != ".srt", f.suffix not in PICTURE, f.name)
    )
    keep = []
    names = set()
    for f in paths:
        if f.name not in names and len(keep) < 5:
            names.add(f.name)
            keep.append(f)
    return keep


def verify_files(paths):
    evidence = {}
    for path in paths:
        if path.suffix == ".mp4":
            meta = inspected_media(path)
            cli.ff(
                "-xerror",
                "-protocol_whitelist",
                "file",
                "-f",
                "mov",
                "-i",
                path,
                "-map",
                "0:v",
                "-map",
                "0:a?",
                "-f",
                "null",
                "-",
            )
            receipt = path.with_suffix(".json")
            if receipt in paths:
                data = cli.read(receipt)
                if isinstance(data, dict) and "sha256" in data:
                    cli.require(data["sha256"] == cli.sha(path), "Export hash mismatch")
                    if "frames" in data:
                        cli.require(data["frames"] == meta["frames"], "Frame count mismatch")
                    evidence["source_scope"] = clean(data.get("evidence", {}).get("scope", ""))
                    if "cues" in data and path.with_suffix(".srt") in paths:
                        cli.require(
                            cli.srt(data["cues"]).strip()
                            == path.with_suffix(".srt").read_text().strip(),
                            "Bad captions",
                        )
                        evidence["cues"] = data["cues"]
            evidence.update(movie=path.name, meta=meta)
            break
    return evidence


def available(files):
    return [
        {
            "name": f.name,
            "path": k,
            "type": "video" if f.suffix == ".mp4" else "img" if f.suffix in PICTURE else "pre",
            "text": f.read_bytes()[:3500].decode("utf-8", "replace") if f.suffix in TEXT else "",
        }
        for k, f in files.items()
    ]


def read_ready(master):
    data = b""
    while len(data) < 32768:
        try:
            part = os.read(master, 4096)
        except BlockingIOError:
            break
        if not part:
            break
        data += part
    return clean_terminal(data)


def launch(page, take, src, dest, command, argv, master, slave):
    argv, env = isolated_argv(src, argv, dest, runtime=True)
    env.update(PYTHONUNBUFFERED="1", TERM="dumb", NO_COLOR="1")

    def write(d):
        page.evaluate("s=>window.writeData(s)", d)

    fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack("HHHH", 18, 92, 0, 0))
    os.set_blocking(master, False)
    pending = []
    page.expose_function("inputKeys", lambda text: pending.append(text))
    write("\x1b[32m$ \x1b[0m")
    take.pause(1.0)
    take.mark("typing", command=command)
    # xterm sends keystrokes to a canonical PTY. Compare the full input before dispatch.
    for i in range(0, len(command), 5):
        page.keyboard.type(command[i : i + 5], delay=29)
        take.pause(0.016)
        if pending:
            os.write(master, "".join(pending).encode())
            pending.clear()
            write(read_ready(master))
    take.pause(1.1)
    page.keyboard.press("Enter")
    page.wait_for_function("() => document.hasFocus()")
    take.pause(0.15)
    os.write(master, "".join(pending).encode())
    write(read_ready(master))
    import select

    cli.require(select.select([slave], [], [], 2)[0], "Terminal did not submit the command")
    typed = os.read(slave, 4096).decode().rstrip("\r\n")
    cli.require(typed == command, "Terminal input differs from approved argv")
    take.mark("exec", command=typed)
    start = time.monotonic()
    log = ""
    with sp.Popen(argv, stdin=sp.DEVNULL, stdout=slave, stderr=slave, env=env) as proc:
        try:
            previous = -1
            while True:
                expired = time.monotonic() - start
                cli.require(expired < 850, "Command exceeded the runtime budget")
                finished = proc.poll() is not None
                chunk = read_ready(master)
                log += chunk
                cli.require(len(log) < 110000, "Excessive terminal output")
                if chunk:
                    write(chunk)
                if finished and not chunk:
                    break
                if int(expired) != previous:
                    previous = int(expired)
                    page.locator("#status").evaluate(
                        "(el,t)=>el.textContent=t", f"RUNNING   {previous:02d}s"
                    )
                    take.mark("running", seconds=previous)
                take.pause(0.25)
        finally:
            if proc.poll() is None:
                proc.kill()
    runtime = round(time.monotonic() - start, 2)
    take.mark("exit", status=proc.returncode, runtime=runtime)
    page.locator("#status").evaluate(
        "(el,t)=>el.textContent=t", f"EXIT {proc.returncode}   /   {runtime:.1f}s"
    )
    cli.require(
        proc.returncode == 0,
        "Example exited with error " + str(proc.returncode) + " " + clean(log[-250:]),
    )
    write("\r\n\x1b[32m$ \x1b[0m")
    return log, runtime


def run(browser, folder, modules, src, info, command):
    from functools import partial

    dest = folder / "export"
    dest.mkdir()
    folder = folder.resolve()
    chosen = info["commands"][command]
    argv = chosen["argv"]
    original = command
    if "--out" in info.get("flags", set()) and "--out" not in argv:
        argv = [*argv, "--out", "/export"]
        command += " --out /export"
    files = {}
    with session(browser, partial(serve_console, modules, files), folder) as page:
        video = page.video
        page.goto(ORIGIN + "/")
        page.wait_for_function("() => !!window.writeData")
        page.locator("#name").evaluate("(el,s)=>el.textContent=s", info["name"])
        take = Take(page)
        take.mark("ready")
        master, slave = pty.openpty()
        try:
            logs, elapsed = launch(page, take, src, dest, command, argv, master, slave)
        finally:
            os.close(slave)
            os.close(master)
        paths = outputs(dest)
        cli.require(paths or len(logs.strip()) >= 4, "No output to demonstrate")
        for i, path in enumerate(paths):
            files["/output/" + str(i) + path.suffix] = path
        page.evaluate("list=>window.showFiles(list)", available(files))
        take.mark("files", names=[p.name for p in paths])
        take.pause(4.5)
        extra = {}
        if paths:
            first = paths[0]
            text = next((f for f in paths if f.suffix == ".srt"), None)
            if text and text != first:
                take.click(page.get_by_role("button", name=text.name, exact=True))
                page.locator("pre").wait_for()
                take.mark("text", name=text.name)
                take.pause(5.4)
            take.click(page.get_by_role("button", name=first.name, exact=True))
            if first.suffix == ".mp4":
                player = page.locator("video")
                page.wait_for_function(
                    "() => document.querySelector('video').readyState>=2", timeout=17000
                )
                take.point(player)
                page.keyboard.press("Tab")
                player.focus()
                page.keyboard.press("Space")
                take.pause(0.3)
                if player.evaluate("v=>v.paused"):
                    player.evaluate("v=>v.play()")
                page.wait_for_function("()=>document.querySelector('video').currentTime>0.14")
                t = player.evaluate("v=>v.currentTime")
                take.mark("play", position=round(t, 3), width=player.evaluate("v=>v.videoWidth"))
                page.mouse.move(1410, 802, steps=12)
                take.pause(8.7)
                pos = player.evaluate("v=>v.currentTime")
                cli.require(pos - t > 0.45, "The movie did not play")
                take.mark("playback", position=round(pos, 3))
                extra["played_seconds"] = round(pos - t, 3)
            else:
                page.locator("#player img, #player pre").first.wait_for()
                if first.suffix in PICTURE:
                    page.wait_for_function(
                        "()=>document.querySelector('#player img').naturalWidth>0"
                    )
                take.mark("preview", name=first.name)
                take.pause(4.7)
            take.click(page.get_by_role("button", name="Terminal", exact=True))
            take.mark("return")
            take.pause(4.1)
        else:
            take.pause(4.5)
        take.mark("end")
    evidence = verify_files(paths)
    return (
        dict(
            kind="cli",
            command=command,
            discovered=original,
            source=chosen["source"],
            stdout=clean(logs, 1800),
            elapsed=elapsed,
            exit=0,
            files=[p.name for p in paths],
            **evidence,
            **extra,
        ),
        video.path(),
        take.marks,
        paths,
    )
