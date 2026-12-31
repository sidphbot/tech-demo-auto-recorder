# DemoForge

Generate a narrated demo from a Git change, a checked workflow or one of the bundled stories. DemoForge runs headlessly on a CPU. The original `tech-demo` desktop recorder still runs trusted YAML workflows.

## Record a product automatically

Run `explore` on a trusted local Git repository. The command looks for a useful interaction and records an actual Chromium viewport at 1440 × 864 and 24 fps. For a CLI it opens an xterm.js session connected to a local PTY, runs an example and inspects the outputs. There is no per-project workflow file.

Use the Linux prerequisites below. From the DemoForge checkout run

```bash
uv sync --locked --extra forge --extra browser
source .venv/bin/activate
demoforge setup --explore
demoforge doctor --explore --offline
demoforge explore --repo ../example-app --offline --out demos/app
demoforge explore --repo . --offline --out demos/self
demoforge watch --explore --repo ../example-app --offline --out demos/app --interval 300
```

Setup downloads the local models, browser and terminal dependencies once. Re-run setup when upgrading. After setup, the entire run operates in a network namespace. The same models, sandbox requirements and Git snapshot limits described below apply. Use `--voice warm` for the alternative Kokoro voice. Each video follows the observed task length. Use `--head` to select a commit. Watch mode skips matching verified outputs and never fetches or publishes.

- **Web discovery** looks for a static page or a local Node build writing to `dist`. MiniLM ranks candidates and Qwen selects a tutorial or a visible control. Numbered or bulleted steps in the repo can guide the run. Without a guide it tries bounded form inputs, buttons, tabs, checkboxes and selectors. It inspects actual DOM changes after each action and records a fresh replay, checking each result. A cursor follows the real pointer events.
- **CLI discovery** checks documentation, console scripts, package scripts and example files. It ranks local commands, tries up to three and requires a successful exit with visible output. The terminal accepts only the chosen command. The program runs via a validated argument list, with no shell or installation hooks. It can use the installed Python and Node runtimes. Supported outputs include text, images and short H.264 MP4s. The file viewer opens the actual export. It checks playback progress and validates associated DemoForge receipts when present.
- **Outputs** include the uncut silent `*-Live-Raw.webm`, paced `*-Live.mp4`, SRT, GIF, Markdown and JSON. The video editor uses recorded intervals, speeds up or slows down actions, and can skip long processing waits. Qwen chooses narration from alternatives grounded in observed state. Kokoro synthesizes speech. A verified preview may use its own audio. The JSON includes the commit, model choices, state changes or process output, clock markers, cuts and file hashes. Raw footage and logs can contain what the app displays. Keep them private until reviewed.
- **Limits** include 16 browser actions and six verified steps. This targets self-contained web apps and documented offline commands. It cannot drive a native desktop, install missing dependencies, sign in, call a live backend or guarantee an interesting path. It can stop after a partially successful journey. Review the JSON to see what was demonstrated. If discovery finds no usable result it fails. Use separate output folders and check exit status, since earlier files may remain. Only use trusted repos and clean test data in a disposable environment. These restrictions do not make arbitrary downloaded code safe.

The existing `product` mode below remains available for directed camera moves and illustrated edits.

## Film a working product

Product mode chooses a runnable example from a **trusted local Git commit**. It checks the result, directs the camera, speaks the script with Kokoro and exports a 1080p film. No external API or paid inference is involved. It will stop if it cannot prove the interaction. Use `generate` for a source review or a manually specified workflow.

Use a non-root Linux x86-64 environment with AVX2, Python 3.12, Git, uv, Node 24, npm, FFmpeg with libx264 and AAC, ffprobe, bubblewrap, util-linux and Chromium runtime libraries. User and network namespaces and Chromium sandboxing must be allowed. Use a disposable Linux VM if your host restricts these features. From this checkout run

```bash
uv sync --locked --extra forge --extra browser
source .venv/bin/activate
demoforge setup --product
demoforge doctor --product --offline

# Use a sibling checkout, or point the same command at this repository.
demoforge product --repo ../example-app --offline --out demos/app
demoforge product --repo . --offline --out demos/self

# Poll committed changes. Use --once to check once and exit.
demoforge watch --product --repo ../example-app --offline --out demos/app --interval 300
```

Setup downloads about 1.9 GB for the full cache. Keep several GB of temporary space available. It verifies model files and the extracted llama.cpp and Chromium packages by SHA-256. Product mode uses its own Chromium cache with Playwright 1.66.1 and Chromium 161.0.8219.4. The separate JSON browser workflow still uses `setup --browser`. No GPU is required.

- **Discovery** reads committed files from `--head` (default `HEAD`). It skips symlinks, Python bytecode and common environment and key files. Use clean demo data. The snapshot is limited to 2,000 files and 50 MB. Uncommitted edits are ignored.
- **Planning** uses quantized [MiniLM](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) to rank candidates. Local [Qwen2.5 1.5B Instruct](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF) via [llama.cpp](https://github.com/ggml-org/llama.cpp) picks the example and chooses lines from narration options filled with measured facts. Its output is restricted to indices and letters. The adapters supply the actions and shot types.
- **Capture** supports the two interfaces below. The entire product run uses a network namespace. The build or command runs in bubblewrap with a read-only source tree, temporary storage and an export directory. The web adapter uses an ephemeral Chromium context, local request routing and a blocked external network. These precautions are for repositories you trust. Do not run untrusted code or include private data in the app, documentation, installed environment or tracked files.
- **Editing** uses the actual browser captures or frames from the exported movie. Zooms, pointer movement, terminal text and annotations are rendered from the observations. Timing follows speech. Omit `--duration` for automatic fitting. Use `--voice warm` to change the narrator. The embedded example retains its own audio.
- **Verification** decodes the final MP4, checks duration, frames, an audible track and subtitles, and records the output digest. The output folder also contains a GIF, SRT, Markdown draft, JSON receipt with commit, choices, timings and measurements, and an evidence directory with captures or the original export. Matching names are replaced on success. Use a separate directory for each repo. A failed run may leave an older output in place, so always check the exit code and revision. Nothing is published.

### Supported products

**Local web apps** need static HTML or a dependency-free `node path/to/build.mjs` style build writing to `dist`. The app must expose a labeled numeric input, a visible list that gets shorter at a smaller value and a reversible result. Example cards can be hash links with headings. Of up to 60 cards, the planner tries up to five. If an editor shows a unique numeric assignment matching the label, the adapter edits it in the source and checks that the original input, list and totals return. Otherwise it restores the input. The original source checkout stays unchanged.

**Python video exporters** need a console script in `pyproject.toml` and a documented command of the form `tool subcommand --only example [--voice name] --offline`. The example must accept `--out` and produce one H.264 MP4 with sound, subtitles, a GIF, SRT, Markdown and a matching DemoForge JSON receipt. The process uses the snapshot's entry point and the already installed dependencies. The self-demo runs a bundled example afresh. If the example uses archived evidence, the newly rendered movie retains that provenance. This interface takes precedence when both types are present.

Sign-ins, live services, arbitrary terminal tasks and other app structures require another adapter or a checked workflow. The watcher polls locally while it runs, without fetching or publishing. Rerun `product` after updating the engine or assets to force a fresh edit.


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
DEMOFORGE_PRODUCT_TEST=1 python -m pytest -q tests/test_product.py
demoforge audit
```

Run the integration tests after the corresponding setup. The audit needs network access and uses uvx to run pip-audit in isolation. It checks the current platform's runtime dependencies and the npm lock. Review [Playwright releases](https://github.com/microsoft/playwright/releases), [security advisories](https://github.com/microsoft/playwright/security/advisories) and browser security updates regularly. Update the Python pin and both constants in the forge CLI together, regenerate the lock with `uv lock`, install the matching browser and rerun checks. Do not disable sandboxing or TLS checks. Dependency audits do not cover OS libraries, FFmpeg or the Chromium binary.

The renderer and templates live in `src/tech_demo/forge/assets`. The pinned [Kokoro ONNX assets](https://github.com/thewh1teagle/kokoro-onnx/releases/tag/model-files-v1.1) are cached separately. The renderer uses Space Grotesk, DM Mono and Inter from Expo Google Fonts under OFL. Each concept's source link is stored in `ideas.json`. The archived hotcb traces include a local patch and an optimizer stand-in. The two source revisions are recorded in `read_logs.py`. Use a new behavior check before applying the result to a later version.
