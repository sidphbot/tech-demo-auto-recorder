"""Explore the visible surface of a local app. Replay successful paths in a fresh context."""

import hashlib
import json
import re
from functools import partial

from playwright.sync_api import Error

from . import cli
from .capture import ORIGIN, build_web, clean, serve
from .scout import DENY, shortlist, web_choices
from .screen import Take, session

CONTROLS = "button,a[href],input,textarea,select,summary,[role=button],[role=tab],[role=checkbox]"
POSITIVE = re.compile(
    r"^(apply|suggest|confirm|preview|add|submit|show|create|run|save|next|update|continue|calculate|search|filter|sort|convert|generate|build|done|view|try)\b",
    re.IGNORECASE,
)
BAD = re.compile(
    r"\b(?:error|failed|invalid|exception|denied|blocked|unavailable)\b", re.IGNORECASE
)


def view(page):
    """No executable selectors from the README or model. Only visible controls by index."""
    cli.require(
        page.url.startswith(ORIGIN + "/") and len(page.context.pages) == 1, "Unexpected navigation"
    )
    return page.evaluate(
        r"""selector=>{
      const norm=(s,n=96)=>(s||'').trim().replace(/\s+/g,' ').slice(0,n);
      const visible=e=>e&&e.getClientRects().length&&getComputedStyle(e).visibility==='visible';
      const modal=[...document.querySelectorAll('dialog[open],[role=dialog],[aria-modal=true]')].find(visible);
      const root=modal||document.body;
      const all=[...document.querySelectorAll(selector)];
      const controls=all.map((el,i)=>{
       if(!root.contains(el)||!visible(el)||el.disabled||el.readOnly||el.getAttribute('aria-disabled')==='true')return;
       const t=el.tagName.toLowerCase(),type=t==='input'?el.type:t;
       if(['hidden','file','password','email','tel','url','image','reset'].includes(type))return;
       if(t==='a'&&(el.origin!==location.origin||el.target||el.download))return;
       let label=norm(el.getAttribute("aria-label")||el.labels?.[0]?.innerText||el.querySelector("h3,h2,strong")?.innerText||el.innerText||el.title||el.placeholder||el.name||(type==='submit'?el.value:''));
       if(!label||el.autocomplete?.match(/password|credit|cc-|one-time|username/))return;
       const choices=t==='select'?[...el.options].filter(o=>!o.disabled).slice(0,40).map(o=>norm(o.label)):undefined;
       return {i,type,label,choices,value:norm(el.value,90),hint:norm(el.placeholder,70),checked:!!el.checked};
      }).filter(Boolean).slice(0,110);
      const text=norm(root.innerText,6000);
      const title=norm(root.querySelector("h1,h2,h3")?.innerText,72);
      const table=[...root.querySelectorAll('table')].find(visible);
      const columns=table?[...table.querySelectorAll('thead th')].map(e=>norm(e.innerText,32)):[];
      const rows=table?[...table.querySelectorAll('tbody tr')].filter(visible).slice(0,40).map(tr=>[...tr.querySelectorAll('td')].map(td=>norm(td.innerText,65))):[];
      const items=[...root.querySelectorAll('li,[role=listitem],article')].filter(e=>visible(e)&&!e.closest('nav,header,footer')).slice(0,40).map(el=>norm(el.innerText,64));
      const code=!![...root.querySelectorAll("textarea,pre,code")].find(visible);
      const graph=!![...root.querySelectorAll("canvas,[role=tree],.graph,svg[viewBox]")].find(e=>visible(e)&&e.getBoundingClientRect().width>170);
      return {modal:!!modal,controls,title,text,columns,rows,items,code,graph};
    }""",
        CONTROLS,
    )


def fingerprint(state):
    s = {k: state[k] for k in ("modal", "title", "text", "rows", "items", "code", "graph")}
    s["fields"] = fields(state)
    return hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()


def fields(state):
    return [
        [c["label"], c["value"], c["checked"]]
        for c in state["controls"]
        if c["type"] in ("text", "number", "checkbox", "select", "radio", "search", "textarea")
    ]


def summary(s):
    return {k: s[k] for k in ("title", "modal", "columns", "rows", "items", "code", "graph")} | {
        "digest": fingerprint(s),
        "fields": fields(s),
        "excerpt": clean(s["text"], 360),
    }


def safe(control):
    return not DENY.search(control["label"]) and not re.search(
        r"\b(?:credit card|sign out|log out|register|import|download|discard|cancel|close|private|api key|code execution)\b",
        control["label"],
        re.IGNORECASE,
    )


def candidates(state, step=None, used=()):
    actions = []
    controls = [c for c in state["controls"] if safe(c)]
    hints = (step or {}).get("hints", [])
    for c in controls:
        name = c["label"]
        if c["type"] == "textarea" and c["value"]:
            continue
        if c["type"] == "select":
            choices = [x for x in c["choices"] if not DENY.search(x) and x != c["value"]]
            for x in choices:
                if x.casefold() in [h.casefold() for h in hints] or not hints and len(actions) < 6:
                    actions.append(("select", c, x))
        elif c["type"] in ("text", "search", "number", "textarea"):
            vals = [x for x in hints[1:] if not DENY.search(x) and len(x) <= 78]
            if c["type"] == "number":
                vals = [x for x in vals if re.fullmatch(r"\d{1,6}", x)]
                if not vals and not hints:
                    old = int(float(c["value"] or "0"))
                    vals = [str(max(1, old // 2) if old > 1 else old + 3)]
            elif not hints:
                if c["type"] == "search" and state["items"]:
                    vals = [state["items"][0].split()[0]]
                elif re.search(
                    "name|title|todo|task|item|note|message|label|add", name, re.IGNORECASE
                ):
                    vals = ["Plan a weekend hike"]
                elif c["hint"] and len(c["hint"]) < 50 and not DENY.search(c["hint"]):
                    vals = [c["hint"]]
            for v in vals:
                if not v or v == c["value"] or not re.fullmatch(r"[\w .,'?!+-]+", v):
                    continue
                if (
                    hints
                    and len(vals) > 1
                    and c["type"] != "number"
                    and v.casefold() != c["hint"].casefold()
                ):
                    continue
                actions.append(("type", c, v))
        else:
            actions.append(("click", c, ""))
    result = []
    for op, c, v in actions:
        identity = (op, c["label"], v)
        if identity in used:
            continue
        result.append({"op": op, "label": c["label"], "type": c["type"], "i": c["i"], "value": v})
    return result


def perform(page, a, take=None):
    state = view(page)
    controls = [
        c
        for c in state["controls"]
        if c["type"] == a["type"] and c["label"] == a["label"] and safe(c)
    ]
    match = next((x for x in controls if x["i"] == a["i"]), None)
    if not match and len(controls) == 1:
        match = controls[0]
    cli.require(match, "Control no longer available")
    loc = page.locator(CONTROLS).nth(match["i"])
    if take:
        take.mark(a["op"], label_text=a["label"], value=a["value"])
    if a["op"] == "click":
        if take:
            take.click(loc)
        else:
            loc.click(timeout=1900)
    elif a["op"] == "select":
        if take:
            take.point(loc)
        loc.select_option(label=a["value"], timeout=8000)
    else:
        if take:
            take.click(loc)
            loc.press("Control+a")
            loc.press_sequentially(a["value"], delay=55, timeout=25000)
        else:
            loc.fill(a["value"])
        if a["type"] == "number":
            loc.press("Tab")
    page.wait_for_timeout(350)
    result = view(page)
    if a["op"] == "type":
        cli.require(
            any(c["label"] == a["label"] and c["value"] == a["value"] for c in result["controls"]),
            "Input rejected",
        )
    return result


def guided_choice(options, step, first):
    for h in step["hints"][:1] if first else step["hints"][1:]:
        for a in options:
            text = a["label"] if a["op"] == "click" else a["value"]
            if text.casefold() == h.casefold():
                return a
    if not first:
        return next((a for a in options if a["op"] == "click" and POSITIVE.match(a["label"])), None)
    return None


def evidence(before, after):
    if after["modal"] or BAD.search(after["title"]):
        return False
    if before["rows"] != after["rows"] or before["items"] != after["items"]:
        return True
    if (before["code"], before["graph"]) != (after["code"], after["graph"]):
        return True
    if after["text"] != before["text"] and after["text"]:
        return True
    return any(
        a["checked"] != b["checked"]
        for a, b in zip(before["controls"], after["controls"])
        if a["label"] == b["label"]
    )


def explore(page, info, ai, limit):
    start = view(page)
    guide = web_choices(ai, info, [c["label"] for c in start["controls"]])
    visited = {fingerprint(start)}
    groups = []
    attempts = []
    seen = set()
    current = start
    count = 0
    while count < limit and len(groups) < 6:
        step = guide[len(groups)] if len(groups) < len(guide) else None
        before = current
        if step:
            seen.clear()
        actions = []
        while count < limit and len(actions) < 7:
            choices = candidates(current, step, seen)
            action = guided_choice(choices, step, not actions) if step else None
            if action is None and not step and choices:

                def priority(a):
                    return (
                        4 * (a["op"] != "click")
                        + 2 * bool(POSITIVE.search(a["label"]))
                        - 2
                        * bool(
                            re.search("help|about|home|back|undo|menu", a["label"], re.IGNORECASE)
                        )
                    )

                choices.sort(key=priority, reverse=True)
                named = {
                    clean(a["op"] + " " + a["label"] + " " + a["value"], 145): a for a in choices
                }
                intent = (
                    "Choose a useful interaction to demonstrate a feature, create something or change the current result. "
                    + info["description"][:90]
                )
                if actions and actions[-1]["op"] == "type":
                    action = next(
                        (a for a in choices if a["op"] == "click" and POSITIVE.search(a["label"])),
                        None,
                    )
                if action is None:
                    top = shortlist(ai, intent, list(named)[:45], 4)
                    action = named[top[0]]
            if not action:
                break
            seen.add((action["op"], action["label"], action["value"]))
            count += 1
            prev = current
            try:
                current = perform(page, action)
            except (ValueError, Error) as exc:
                attempts.append({"control": action["label"], "rejected": clean(exc, 90)})
                return groups, attempts
            changed = fingerprint(current)
            if changed in visited and not current["modal"]:
                attempts.append({"control": action["label"], "rejected": "Repeated state"})
                if changed == fingerprint(prev) and not step:
                    continue
                return groups, attempts
            visited.add(changed)
            actions.append(action)
            if not current["modal"] and evidence(before, current):
                break
            if not current["modal"] and not step and action["op"] == "click":
                break
        if actions and evidence(before, current):
            groups.append(
                {
                    "actions": actions,
                    "before": summary(before),
                    "after": summary(current),
                    "tutorial": step["step"] if step else None,
                }
            )
            print(
                "Observed",
                [(a["op"], a["label"]) for a in actions],
                current["title"],
                len(current["rows"]),
                flush=True,
            )
        else:
            break
        if (
            guide
            and len(guide) > 1
            and (len(groups) >= len(guide) or current["code"] and current["graph"])
        ):
            break
        if len(guide) <= 1 and len(groups) >= 3:
            break
    return groups, attempts


def confirm(expected, actual):
    # Transient notices can expire between actions. Verify the persisted result,
    # including form state, independently of incidental body text when data is visible.
    for k in ("title", "rows", "columns", "items", "modal", "code", "graph"):
        cli.require(expected[k] == actual[k], "Replay mismatch in " + k)
    cli.require(expected["fields"] == fields(actual), "Replay mismatch in form fields")
    if not actual["rows"] and not actual["items"]:
        cli.require(expected["digest"] == fingerprint(actual), "Visible result diverged")


def analyze(browser, src, folder, info, ai, limit):
    if re.fullmatch(r"node\s+[\w./-]+\.(?:js|mjs|cjs)", info["build"]):
        root, start, log = build_web(src, folder, info)
    else:
        root = src
        log = ""
        pages = sorted(
            info["pages"],
            key=lambda p: (p.name != "index.html", len(p.parts), "demo" not in p.parts),
        )
        cli.require(pages, "No local HTML entry")
        start = pages[0].relative_to(root).as_posix()
    route = partial(serve, root)
    origin = ORIGIN + "/" + start
    with session(browser, route) as page:
        page.goto(origin)
        page.wait_for_timeout(420)
        groups, attempts = explore(page, info, ai, limit)
    cli.require(groups, "No verifiable workflow in the local web application")
    return {
        "kind": "web",
        "entry": start,
        "build": log,
        "steps": groups,
        "attempts": attempts,
    }, route


def record(browser, folder, e, route, spans):
    with session(browser, route, folder) as page:
        video = page.video
        page.goto(ORIGIN + "/" + e["entry"])
        page.wait_for_timeout(450)
        take = Take(page)
        take.mark("opening")
        take.pause(spans[0] + 0.25)
        for group, span in zip(e["steps"], spans[1:], strict=True):
            start = take.now()
            for a in group["actions"]:
                result = perform(page, a, take)
                if len(group["actions"]) > 1:
                    take.pause(0.46)
            confirm(group["after"], result)
            take.mark("confirmed", title=result["title"], rows=len(result["rows"]))
            take.pause(max(1.9, span - (take.now() - start) + 0.25))
        take.pause(1.1)
        take.mark("end")
    return video.path(), take.marks
