# DemoForge

Generate a narrated demo from a Git change, a checked workflow or one of the bundled stories. DemoForge runs headlessly on a CPU. The original `tech-demo` desktop recorder still runs trusted YAML workflows.

## Rebuild all 13 demos

Use Linux or WSL2 with Python 3.12, Git, uv, Node 24, npm, FFmpeg with libx264 and AAC, and ffprobe. From the repository root, run

```bash
uv sync --locked --extra forge
source .venv/bin/activate
demoforge setup
demoforge reproduce --offline
```

Setup installs the locked Canvas renderer and fonts, then checks the two Kokoro files against pinned SHA-256 values. Allow about 354 MB for the voice assets alone. The default cache is `~/.cache/demoforge`. Set `DEMOFORGE_CACHE` to choose another private location. Keep this directory trusted. It stores executable dependencies and cached speech that can contain project details.

Subsequent runs need only the activated environment and `demoforge reproduce --offline`. No API key, account, subscription, browser, GPU, external voice service or prior media files are required. The first run needs downloads. A prepared cache and virtual environment can be reused without network access.

Outputs appear in `demoforge-output/`. Use `--out another-folder` for a separate build. A successful rerun replaces matching names. A failed check exits nonzero and can leave an older successful build in place. Check the exit code and JSON receipt before using an output.

| Output | Length | Basis |
| --- | --- | --- |
| DemoForge-Reel.mp4 | 75 s | Three narrated 1080p examples with selectable English captions |
| hotcb.mp4 | 25 s | Archived before and after CLI logs from two revisions, checked again during rendering |
| fastapi.mp4 | 25 s | In-memory HTTP validation and order count checks, with an illustrated checkout |
| uv.mp4 | 25 s | Real offline commands in a temporary project, including the expected stale lockfile failure |
| DemoForge-Samples.mp4 | 150 s | Ten independent 720p concepts with sample data, silent like the originals |

Individual clips include SRT captions, a JSON record of cues, evidence and output hash, plus Markdown drafts. The three portfolio clips and generated reviews also include looping GIFs. Nothing gets published or sent. The concepts illustrate ideas and make no claim of customer endorsement or live integration.

```bash
demoforge doctor
demoforge reproduce --only hotcb --voice warm --offline
demoforge reproduce --only portfolio --voice am_michael --offline
demoforge reproduce --only samples --offline
demoforge reproduce --only resend --offline
```

Kokoro generates each cue locally. The default `professional` is `am_michael`, and `warm` is `af_heart`. The English voice differs from the original studio narration. The script, fonts, scene order and timing are preserved. FFmpeg fits each cue, normalizes the mix and embeds captions. Overlong text fails the build to avoid clipping speech. Use `--tts none` for silent review or `--tts flite` for a smaller synthetic voice if your FFmpeg includes the flite filter. Pass that flag to setup too to skip the model download. Exact media bytes can vary with platform, model and encoder.

## Generate from a new change

```bash
demoforge generate --repo . --offline --duration 30 --verify
demoforge generate --repo https://github.com/sidphbot/hotcb --duration 60 --voice professional --style cinematic --verify
demoforge generate --repo https://github.com/OWNER/REPO --pr 123
demoforge watch --repo /path/to/checkout --interval 300 --offline
```

The default comparison is the latest commit against its first parent. Set `--base` and `--head` for a range. Local comparisons use the specified endpoints. The public GitHub API uses the merge base for comparisons and PRs. GitHub can rate-limit anonymous requests or omit some large patches. Use a local full clone for private repositories. Run from a trusted directory and point `--repo` at the target. Uncommitted changes are excluded. Large comparisons fail with a request for a smaller range.

Source reviews show counts, selected paths and declarations inferred from added or removed lines. A declaration change can be a move or a signature edit. This mode does not execute repository code or establish that a feature works. Use a checked workflow for evidence of behavior. The optional `--model NAME` asks an already running local Ollama server to rank the observations on port 11434. Use an installed local model with cloud features disabled. Invalid replies get one retry then deterministic ranking. Model output can only select indices. The default needs no language model. Omit `--model` for offline mode.

The watcher polls committed local changes while running. It never fetches or pushes. Use `--once` for a local timer. A valid matching receipt and movie hash skip a duplicate build. A failure is retried at the next poll. Stop with Ctrl+C. Use separate output folders for different projects. Review all drafts for sensitive paths and accuracy before sharing.

## Check behavior

Use trusted JSON files with small, explicit assertions. The examples below document both schemas. Customize headings and optional narration to explain your own result. Each successful assertion becomes a scene. A failed assertion stops the render. Media checks always run, including without `--verify`.

**Browser** — install the optional extra and its matching Chromium as a non-root user on a system supporting Chromium sandboxing.

```bash
uv sync --locked --extra forge --extra browser
demoforge setup --browser
demoforge doctor --browser
demoforge generate --workflow src/tech_demo/forge/assets/counter.json --duration 12 --offline
```

The browser path checks Playwright Python, its bundled driver, the browser manifest and the launched Chromium version. It uses a fresh context and a self-contained HTML fixture served from memory. It blocks other HTTP requests, WebSockets, downloads and service workers. It checks visible text after each step and uses actual screenshots. Use trusted standalone fixtures with inline logic and no secrets. This is not a general-purpose sandbox for hostile pages or live accounts. No browser is needed for either reel.

**CLI** — use a local Git checkout plus an already available, trusted, digest-pinned Python 3.12 image in rootless Podman. Set `IMAGE` to its repository and digest, such as `docker.io/library/python@sha256:…` with the full 64-digit hash. Each step runs in a fresh container with a read-only snapshot of regular committed files, a writable temporary directory, limited resources and no network. No implicit pulls. The demonstration checks this branch's two command registrations.

```bash
demoforge generate --repo . --workflow src/tech_demo/forge/assets/commands.json --image "$IMAGE" --duration 15 --offline
```

Keep sensitive data out of fixtures and tracked files. Use commands that print only the intended test data. The separate legacy `tech-demo run` accepts shell actions and should only be used with trusted YAML.

## Tests and dependency maintenance

```bash
uv sync --locked --all-extras
python -m pytest -q
DEMOFORGE_RENDER_TEST=1 python -m pytest -q tests/test_forge.py
DEMOFORGE_BROWSER_TEST=1 python -m pytest -q tests/test_forge.py
demoforge audit
```

Run the integration tests after the corresponding setup. The audit needs network access and uses uvx to run pip-audit in isolation. It checks the current platform's runtime dependencies and the npm lock. Review [Playwright releases](https://github.com/microsoft/playwright/releases), [security advisories](https://github.com/microsoft/playwright/security/advisories) and browser security updates regularly. Update the Python pin and both constants in the forge CLI together, regenerate the lock with `uv lock`, install the matching browser and rerun checks. Do not disable sandboxing or TLS checks. Dependency audits do not cover OS libraries, FFmpeg or the Chromium binary.

The renderer and templates live in `src/tech_demo/forge/assets`. The pinned [Kokoro ONNX assets](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) are cached separately. The renderer uses Space Grotesk, DM Mono and Inter from Expo Google Fonts under OFL. Each concept's source link is stored in `ideas.json`. The archived hotcb traces include a local patch and an optimizer stand-in. The two source revisions are recorded in `read_logs.py`. Use a new behavior check before applying the result to a later version.
