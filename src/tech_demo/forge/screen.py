"""Continuous Chromium screencasts. The raw viewport stream is always retained."""

import contextlib
import json
import os
import shutil
import subprocess as sp
import tempfile
import time
from pathlib import Path

from . import cli
from .director import BROWSER, HOME

SIZE = {"width": 1440, "height": 864}
FPS = 24

# Headless Chrome leaves out the OS cursor. This pointer is driven only by real pointer events.
POINTER = """(() => {
 if(window!==window.top)return;
 addEventListener('DOMContentLoaded',()=>{
  let host=document.createElement('span');
  host.style.cssText='all:initial;position:fixed;top:0;left:0;display:block;z-index:2147483647;pointer-events:none;transform:translate(-80px,-80px);';
  let root=host.attachShadow({mode:'closed'});
  root.innerHTML='<svg width="32" height="38" viewBox="0 0 32 38" style="filter:drop-shadow(0 2px 2px #17243366)"><path d="M2 2L5 29L12 22L19 35L25 32L18 19L29 19Z" fill="#121727" stroke="white" stroke-width="2.4" stroke-linejoin="round"/></svg>';
  document.documentElement.appendChild(host);
  addEventListener('pointermove',ev=>{host.style.transform='translate('+(ev.clientX-2)+'px,'+(ev.clientY-2)+'px)'},true);
  addEventListener('pointerdown',()=>root.firstChild.animate([{transform:'scale(.73)'},{transform:'scale(1)'}],{duration:225}),true)
 })
})()"""


@contextlib.contextmanager
def chromium(folder):
    from playwright.sync_api import sync_playwright

    cli.check_driver()
    # Use the host FFmpeg on PATH, in a private Playwright registry. No user cache mutation.
    from playwright import __file__ as pwfile

    versions = cli.read(Path(pwfile).parent / "driver/package/browsers.json")
    rev = next(x["revision"] for x in versions["browsers"] if x["name"] == "ffmpeg")
    with tempfile.TemporaryDirectory(dir=folder) as temp:
        dest = Path(temp) / ("ffmpeg-" + rev) / "ffmpeg-linux"
        dest.parent.mkdir()
        dest.symlink_to(Path(shutil.which("ffmpeg")).resolve())
        old = os.environ.get("PLAYWRIGHT_BROWSERS_PATH")
        os.environ["PLAYWRIGHT_BROWSERS_PATH"] = temp
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch(
                    executable_path=str(HOME / BROWSER / "chrome-headless-shell"),
                    headless=True,
                    chromium_sandbox=True,
                    timeout=30000,
                )
                try:
                    cli.require(browser.version == cli.CHROME, "Unexpected Chromium version")
                    yield browser
                finally:
                    browser.close()
        finally:
            if old is None:
                os.environ.pop("PLAYWRIGHT_BROWSERS_PATH", None)
            else:
                os.environ["PLAYWRIGHT_BROWSERS_PATH"] = old


@contextlib.contextmanager
def session(browser, route, recording=None):
    options = (
        {}
        if recording is None
        else {"record_video_dir": recording, "record_video_size": SIZE, "record_video_fps": FPS}
    )
    ctx = browser.new_context(
        viewport=SIZE, accept_downloads=False, service_workers="block", permissions=[], **options
    )
    ctx.set_default_timeout(9000)
    ctx.route("**/*", route)
    ctx.route_web_socket("**/*", lambda ws: ws.close())
    if recording:
        ctx.add_init_script(script=POINTER)
    try:
        page = ctx.new_page()
        page.on("dialog", lambda d: d.dismiss())
        yield page
    finally:
        ctx.close()


class Take:
    def __init__(self, page):
        self.page = page
        self.clock = time.monotonic()
        self.marks = []
        self.xy = (1000, 655)
        page.mouse.move(*self.xy)

    def now(self):
        return round(time.monotonic() - self.clock, 3)

    def mark(self, label, **details):
        self.marks.append(dict(at=self.now(), event=label, **details))

    def pause(self, t):
        self.page.wait_for_timeout(max(1, round(t * 1000)))

    def point(self, loc):
        loc.scroll_into_view_if_needed()
        box = loc.bounding_box()
        cli.require(box and box["width"] > 0 and box["height"] > 0, "Target disappeared")
        x = box["x"] + min(box["width"] * 0.53, 225)
        y = box["y"] + box["height"] * 0.51
        ax, ay = self.xy
        for i in range(1, 9):
            p = i / 8
            p = p * p * (3 - 2 * p)
            self.page.mouse.move(ax + (x - ax) * p, ay + (y - ay) * p)
            self.pause(0.015)
        self.xy = x, y
        self.pause(0.16)

    def click(self, loc):
        self.point(loc)
        loc.click(
            position={
                "x": self.xy[0] - loc.bounding_box()["x"],
                "y": self.xy[1] - loc.bounding_box()["y"],
            },
            timeout=8000,
        )


def inspect(path):
    meta = json.loads(
        sp.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
            timeout=45,
        )
    )
    stream = meta["streams"][0]
    cli.require(
        stream["width"] == SIZE["width"] and stream["height"] == SIZE["height"],
        "Unexpected recording dimensions",
    )
    return float(meta["format"]["duration"])
