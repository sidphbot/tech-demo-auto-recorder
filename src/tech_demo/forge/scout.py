"""Discover offline entry points in a Git snapshot and select bounded actions."""

import re
import shlex
from pathlib import Path

from . import cli
from .capture import clean, discover

DENY = re.compile(
    r"\b(?:remove|delete|purge|destroy|terminate|disconnect|checkout|install|publish|release|deploy|send|push|pay|buy|billing|subscribe|purchase|token|keychain|secret|password|credential|login|sign.?in|sign.?up|auth|oauth|share|invite|upload|connect|permission[s]?|external|profile|settings|reset|grant|admin|cloud|production|wipe|format|sudo|unlink|watch|serve|server|daemon|start|audit|setup|doctor|explore|eval|exec|shell|plugin|force)\b",
    re.IGNORECASE,
)
DATA = re.compile(r"^[A-Za-z0-9_.+@/-]+$")
RUNTIME = {
    "py": "python",
    "mjs": "node",
    "js": "node",
    "cjs": "node",
    "rb": "ruby",
    "php": "php",
    "lua": "lua",
}
AREA = {
    "examples",
    "example",
    "demos",
    "demo",
    "samples",
    "sample",
    "tutorials",
    "tutorial",
    "quickstart",
    "scripts",
}
MODULE = re.compile(r"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*:[a-zA-Z_]\w*")


def words(line):
    if len(line) > 290 or re.search(r"[;|&$<>~\x00-\x1f\\\x60*?]", line):
        return []
    try:
        terms = shlex.split(line)
    except ValueError:
        return []
    if (
        not terms
        or len(terms) > 18
        or any(
            len(t) > 93 or not DATA.fullmatch(t) or ".." in t or t.startswith("/") or "@" in t
            for t in terms
        )
    ):
        return []
    if DENY.search(" ".join(terms).replace("_", " ")) or any(
        t
        in (
            "-c",
            "-e",
            "-E",
            "-i",
            "-r",
            "--require",
            "--import",
            "--config",
            "--env",
            "--env-file",
            "--help",
            "-h",
            "--version",
            "-v",
        )
        for t in terms
    ):
        return []
    return terms


def entrypoint(src, info, args):
    """Only direct argv. The model has no authority to name files or programs."""
    if not args:
        return None
    if args[0] in info["entries"]:
        target = info["entries"][args[0]]
        if not isinstance(target, str) or not MODULE.fullmatch(target) or len(args) < 2:
            return None
        mod, method = target.split(":")
        boot = (
            "import importlib,sys,pathlib; m,f,name=sys.argv[1:4]; sys.argv=[name,*sys.argv[4:]]; "
            "module=importlib.import_module(m); pathlib.Path(module.__file__).resolve().relative_to('/repo'); "
            "sys.exit(getattr(module, f)())"
        )
        return ["python", "-c", boot, mod, method, *args]
    if args[0] in ("python", "python3") and len(args) >= 3 and args[1] == "-m":
        mod = args[2]
        if re.fullmatch(r"[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)*", mod):
            for base in (src, src / "src"):
                script = base.joinpath(*mod.split("."))
                if script.with_suffix(".py").is_file() or (script / "__main__.py").is_file():
                    return ["python", *args[1:]]
        return None
    if args[0] in info["bins"]:
        path = info["bins"][args[0]]
        if not isinstance(path, str) or not words("node " + path):
            return None
        args = ["node", path, *args[1:]]
    if args[0] == "python3":
        args = ["python", *args[1:]]
    if args[:2] == ["npm", "run"] and len(args) == 3:
        args = words(info["scripts"].get(args[2], ""))
        if not args:
            return None
    if len(args) < 2:
        return None
    f = Path(args[1])
    if f.is_absolute() or ".." in f.parts or not (src / f).is_file() or f.name.startswith("-"):
        return None
    if RUNTIME.get(f.suffix[1:]) == args[0]:
        return args
    return None


def inventory(src):
    info = discover(src)
    node = cli.read(src / "package.json") if (src / "package.json").is_file() else {}
    bins = node.get("bin", {})
    if isinstance(bins, str):
        bins = {node.get("name", "").split("/")[-1]: bins}
    info.update(bins=bins, scripts=node.get("scripts", {}))
    files = sorted(
        p
        for p in src.rglob("*")
        if p.is_file()
        and not any(
            x.startswith(".") or x in ("node_modules", "vendor", "__pycache__")
            for x in p.relative_to(src).parts
        )
    )
    docs = []
    for p in files:
        if (
            p.suffix.lower() not in (".md", ".mdx", ".rst", ".txt")
            or p.name.lower() == "readme.md"
            and p.parent == src
        ):
            continue
        if (
            p.stem.lower()
            in (
                "readme",
                "tutorial",
                "getting-started",
                "quickstart",
                "usage",
                "examples",
                "guide",
                "demo",
                "walkthrough",
            )
            or p.parent.name in AREA
        ):
            docs.append(p.read_text(errors="replace")[:8000])
    info["docs"] = (info["docs"] + "\n" + "\n".join(docs[:12]))[:96000]
    commands = {}

    def add(terms, source):
        if not terms:
            return
        run = entrypoint(src, info, terms)
        if run and len(commands) < 40:
            commands.setdefault(shlex.join(terms), {"argv": run, "source": source})

    for line in info["docs"].splitlines():
        terms = words(line.strip().strip(chr(96)).removeprefix("$ ").strip())
        if terms[:2] == ["uv", "run"]:
            terms = terms[2:]
        if not terms or any(
            t in ("--repo", "--pr", "--workflow", "--head", "--base", "--out", "--image", "--model")
            for t in terms
        ):
            continue
        if "--only" in terms and terms[terms.index("--only") + 1 :][:1] in (
            ["all"],
            ["samples"],
            ["portfolio"],
        ):
            continue
        add(terms, "documentation")
    for action in info["scripts"]:
        if re.search(r"demo|sample|example|preview|tutorial", action, re.IGNORECASE):
            add(words("npm run " + action), "manifest")
    for p in files:
        rel = p.relative_to(src)
        if (
            p.suffix[1:] in RUNTIME
            and not p.name.startswith("_")
            and (
                set(rel.parts[:-1]) & (AREA - {"scripts"})
                or (
                    len(rel.parts) <= 2
                    and p.stem.lower()
                    in ("demo", "example", "main", "sample", "hello", "quickstart")
                )
            )
        ):
            add(words(f"{RUNTIME[p.suffix[1:]]} {rel.as_posix()}"), "example file")
    info["commands"] = commands
    info["pages"] = [
        p for p in files if p.suffix.lower() in (".html", ".htm") and p.stat().st_size <= 500000
    ]
    return info


def shortlist(ai, goal, options, limit=5):
    if not options:
        return []
    candidates = [options[i] for i in ai.rank(goal, options)[:limit]]
    choice = ai.choose(goal, candidates)
    return [candidates[choice], *candidates[:choice], *candidates[choice + 1 :]]


def guides(text):
    """Recover sequences of tutorial steps without assuming a specific app or selectors."""
    result = []
    group = []
    for line in [*text.splitlines(), ""]:
        match = re.match(r"^\s*(?:\d+[.)]|[-*])\s+(.+)", line)
        if match:
            parts = re.findall(
                r"\*\*([^*\n]{1,88})\*\*|[“\"]([^”\"\n]{1,90})[”\"]|[\x60]([^\x60\n]{1,72})[\x60]",
                match[1],
            )
            group.append(
                {"step": clean(match[1], 260), "hints": [next(x for x in m if x) for m in parts]}
            )
        elif group:
            if len(group) >= 2 and any(s["hints"] for s in group):
                result.append(group[:10])
            group = []
    return result[:10]


def web_choices(ai, info, available):
    choices = guides(info["docs"])
    actual = {x.casefold() for x in available}
    use = [c for c in choices if any(h.casefold() in actual for h in c[0]["hints"])]
    if not use:
        return []
    labels = [" ".join(x["step"] for x in c)[:450] for c in use]
    order = shortlist(
        ai,
        "Find a useful tutorial with an action and a visible result. " + info["description"][:110],
        labels,
    )
    tutorial = use[labels.index(order[0])]
    other = [
        a for a in available if not DENY.search(a) and len(a) > 12 and a not in tutorial[0]["hints"]
    ]
    if other:
        goal = (
            "Select a practical journey demonstrating the main product, including creation, editing and checking a result. "
            + info["description"][:90]
        )
        options = [
            "Follow the product tutorial: " + order[0][:182],
            *[f"Explore {other[i]} from the interface" for i in ai.rank(goal, other)[:2]],
        ]
        choice = ai.choose(goal, options)
        if choice:
            return [
                {
                    "step": options[choice],
                    "hints": [
                        options[choice].removeprefix("Explore ").removesuffix(" from the interface")
                    ],
                }
            ]
    return tutorial


def pick_command(ai, info):
    choices = list(info["commands"])
    cli.require(
        choices, "No supported offline command or runnable web entry. No movie was created."
    )
    goal = (
        "Choose a short, concrete, individual offline example producing an observable result. "
        "Prefer a documented command with voice if available. " + info["description"][:120]
    )

    def scoped(c):
        return " --only " in c or " --example " in c or " --sample " in c

    choices = [
        c
        for c in choices
        if scoped(c) or not any(scoped(x) and x.split()[:2] == c.split()[:2] for x in choices)
    ]
    return shortlist(ai, goal, choices)
