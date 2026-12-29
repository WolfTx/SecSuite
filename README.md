<!-- Language / Sprache -->
**English** · [Deutsch](README.de.md)

# SecSuite

<p align="center">
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-3fb950"></a>
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white">
  <img alt="GUI: PySide6" src="https://img.shields.io/badge/GUI-PySide6-41CD52?logo=qt&logoColor=white">
  <img alt="Platform: Linux" src="https://img.shields.io/badge/Platform-Linux-6E7681?logo=linux&logoColor=white">
  <img alt="Use: authorized only" src="https://img.shields.io/badge/Use-authorized%20only-d29922">
</p>

![SecSuite — the Website area: enter an address, pick the checks, run them, and analyze the output with a local AI](docs/img/secsuite-web.png)

Graphical **control desk** for **authorized** security testing. Under one PySide6
interface, SecSuite bundles three task types (local network, website, firmware), a
Docker pentest toolbox, two sidecar images (OWASP ZAP, EMBA) and a local AI analysis
over an OpenAI-compatible endpoint. Optionally it can start **ARTEX** (LLM-driven
pentest agents), **strix** (an agentic pentest) and **Xalgorix** (an AI-driven web
pentest in its own image, with a built-in verifier) as a bridge.

> ⚠️ **Authorized use only.** This tool performs active security testing. Only test
> systems for which you have **explicit, written permission**. Every run is preceded
> by an authorization dialog; intrusive tools (brute force / exploitation) are off by
> default. Responsibility for lawful use is yours.

This repository holds the **sources and the build path**, not the finished, built
system. After cloning you build a runnable state with one script (see
[Quick start](#quick-start)).

---

## What it can do

| Area | Input | Examples from the catalog |
|---|---|---|
| **Local network** | interface multi-select (incl. USB `enx…`, live) + target addresses | nmap (discovery/ports/services/vuln), arp-scan, masscan, enum4linux-ng, snmp, ike-scan, testssl |
| **Website** | URL(s) | nuclei, nikto, ZAP baseline, whatweb, httpx, gobuster/ffuf/feroxbuster, wpscan, testssl/sslyze, dalfox, (sqlmap\*) |
| **Firmware** | file | binwalk (+extraction/entropy), unblob, checksec, cve-bin-tool, trufflehog, strings, file-system audit, **EMBA** (own image) |

`*` intrusive tools are **off by default** and require explicit confirmation in the
authorization dialog.

## Architecture

```
 PySide6 GUI (secsuite/ui)
   ├─ Sidebar      → areas, ARTEX/strix/Xalgorix/toolbox/updates, engine card (start/stop, memory)
   ├─ ModelBar     → header: AI model, fallback, LLM parameters
   ├─ ScanPanel ×3 → tool_registry (declarative catalog)
   │                   └─ runner (QThread) → docker_backend → toolbox container
   └─ Results/log  → ai_analysis → OpenAI-compatible endpoint (local)
```

- **Everything stays local.** The AI analysis goes to the endpoint named in the config
  (reference: a local server on `127.0.0.1`).
- **Network scans** run in the toolbox container with `--network host` and
  `NET_RAW/NET_ADMIN`, so the real interfaces (USB adapters included) are visible.
- **Web/firmware** run in the default bridge network (internet for templates/CVE DB).

## Prerequisites

- **Docker** (for the toolbox and sidecar images),
- **Python 3.11+** (the config uses `tomllib`),
- **git**,
- an **OpenAI-compatible LLM endpoint** for the AI analysis — see [MODELS.md](MODELS.md).
  Without an endpoint all scans still run; only “Analyze with AI” stays empty.

## Quick start

```sh
git clone <this-repo> SecSuite && cd SecSuite
./install.sh                   # guided installer with a menu (asks for everything it needs)
./run.sh                       # or: .venv/bin/python -m secsuite
```

`install.sh` is the recommended path for a person: it checks the prerequisites, asks
for the data it needs, **writes** `config.toml` from your answers, creates the Python
environment and builds the frameworks. It is re-runnable — a second run detects what is
already there. For an unattended install (CI, scripts) use `bootstrap.sh` instead (see
below), which uses fixed defaults and asks nothing.

## Guided installer (`install.sh`)

Run without arguments for the menu; the language follows your locale and can be forced:

```sh
./install.sh            # menu (language auto; --de / --en forces it)
./install.sh --all      # full guided install without the menu
./install.sh --help
```

The menu offers each step on its own, so you can repeat or repair a single part:

1. **Full guided install** — prerequisites → configuration → `.venv` → EMBA → toolbox → sidecars
2. **Configuration only** (`config.toml`)
3. **Python environment** (`.venv` + dependencies)
4. **EMBA** (clone at the pinned commit + overlay)
5. **EMBA + CVE/EPSS feeds** (several GB)
6. **Toolbox image**
7. **Sidecar images** (ZAP, EMBA)
8. **ARTEX** (optional)
9. **Show status**

The **configuration wizard** asks for your branding (name, organization, optional
logo), the LLM endpoint (host, port, model key/label and the profile name your endpoint
expects), an optional second engine *gufo* (port + model), the paths to external
services (`ki_dir`, `gufo_dir`, `strix_dir`, `artex_dir` — empty = off), the protected
network interfaces and the UI scale. It writes `config.toml`, backs up an existing one
to `config.toml.bak`, and validates that the result is valid TOML.

### Unattended install (`bootstrap.sh`)

```sh
./bootstrap.sh                 # Python venv, config from the template, EMBA (pinned), toolbox, sidecars
./bootstrap.sh --with-feeds    # additionally EMBA's CVE/EPSS feeds (several GB)
./bootstrap.sh --no-toolbox    # do NOT build the toolbox image
./bootstrap.sh --no-sidecars   # do NOT pull ZAP/EMBA images
./bootstrap.sh --no-emba       # skip EMBA
```

`bootstrap.sh` copies `config.toml` from [`config.example.toml`](config.example.toml)
on the first run; adjust it afterwards.

## Configuration

All machine- and person-specific data lives in **`config.toml`** (local, not checked
in). Template and documentation: [`config.example.toml`](config.example.toml).

```toml
[branding]
app_name = "SecSuite"      # window title / display name
org      = "SecSuite"
logo     = ""              # optional path to a logo (e.g. branding/logo.png)

[paths]
ki_dir    = ""             # optional: directory with a router script "ki"
gufo_dir  = ""             # optional: directory of a second LLM starter "gufo"
strix_dir = ""             # optional: clone of usestrix/strix (with wrapper strix-ki)
artex_dir = ""             # optional: ARTEX project directory

[llm]
host = "127.0.0.1"
port = 8090
# ... models: see config.example.toml and MODELS.md

[network]
protected_interfaces = []  # e.g. ["eno1"] — never reconfigured for scanning
```

### Interface size

`[ui] scale` scales the whole GUI, e.g. `1.5` on a 4K monitor the desktop does not scale
itself. `0` uses the system setting. In the GUI you can switch the size at the bottom of
the sidebar; that choice takes precedence over the config.

### Branding

The public repo is neutral (“SecSuite”). For your own build, put your name, organization
and optionally a **logo** in `[branding]`; the GUI shows the title and (if present) the
logo. `config.toml` and the `branding/` folder are gitignored — your branding stays
local.

### Models

Which AI model SecSuite uses is set in `[llm]`. The suite talks to any OpenAI-compatible
endpoint (llama.cpp, Ollama, vLLM, LM Studio, …). Recommendations, reference hardware
and download links for the tested models: **[MODELS.md](MODELS.md)**.

## Toolbox & sidecars

The **Kali toolbox** is built from [`toolbox/Dockerfile`](toolbox/Dockerfile)
(`toolbox/build.sh`, called by the installer). Every build is created under a **dated
tag**; `:latest` is moved only after a passed smoke test — the rollback is a
`docker tag`. The same is available in the GUI under **“Toolbox”** (status, check tools,
build/update/refresh, roll back to an earlier state).

Two tools deliberately run in **their own images**:

- **OWASP ZAP** (`ghcr.io/zaproxy/zaproxy:stable`) — web DAST (spider + passive rules),
  report as JSON+HTML.
- **EMBA** (`embeddedanalyzer/emba`) — whole-firmware analysis. The image carries only
  the toolchain; the EMBA code comes from a **cloned repo** (`toolbox/emba-src`), at a
  **fixed commit** and with a SecSuite overlay (see below).

A third own image, **Xalgorix** (AI-driven web pentest), is **optional** and large, so it
is **not** pulled by the default sidecar step. Fetch it on demand in **“Toolbox”** or via
`setup/update.sh apply xalgorix`; details in [Xalgorix](#xalgorix-optional) below.

### EMBA overlay (important)

EMBA is cloned at the pinned commit and gets a small overlay from the repo:

- two scan profiles (`secsuite-static.emba`, `secsuite-static-crack.emba`) — static
  analysis **without** the hang-prone user-mode emulation;
- a patch for the John-the-Ripper module (S109) that makes its runtime bounded via
  `JTR_TIMEOUT` (GUI option “John time budget”).

These live under [`toolbox/emba-overlay/`](toolbox/emba-overlay/) and are applied by
`setup/emba.sh` after cloning (the clone itself is gitignored).

```sh
setup/emba.sh                 # clone + pin + overlay + patch
setup/emba.sh --with-feeds    # additionally CVE/EPSS feeds (NVD + EPSS, several GB)
```

Without the feeds the static analysis runs in full, only without the CVE match. Logs of
an **aborted** EMBA run are briefly root-owned; the suite returns the permissions after
each run automatically (`emba_backend.restore_ownership`).

## Updates & keeping frameworks current

SecSuite can check every bundled framework against its latest state and rebuild it on
request — from the GUI or the command line. **Checking** is always available; **applying**
an update is always a deliberate click.

In the GUI, **“Updates”** in the sidebar opens a dialog that lists each component with
its installed vs. available version and a state (current / behind / unknown / missing),
an **Apply** button per component, and an **Automatic check** switch. Automatic check is
**notify-only**: it looks for new states in the background, rarely, and only reports a
count — it never applies anything by itself.

On the command line:

```sh
setup/update.sh                 # menu (check + apply selectively)
setup/update.sh check           # status of all components (with a network query)
setup/update.sh check --local   # status, local only (no network)
setup/update.sh apply <key>     # update/rebuild one component
#   keys: secsuite emba toolbox zap emba-image xalgorix pydeps artex
```

`ki`, `gufo` and `strix` are shown for information only: they are managed outside, in
the local-AI project, and are deliberately **not** updated here.

## In-app help

Every non-obvious option has a small **circled question mark (ⓘ)** next to it. Clicking
it opens a short explanation in the currently set language; the **“more …”** link inside
opens the full handbook and jumps to the matching section. The handbook lives under
[`docs/HELP.en.md`](docs/HELP.en.md) and [`docs/HELP.de.md`](docs/HELP.de.md) and is
rendered inside the app, so it follows the language switch.

## Xalgorix (optional)

[Xalgorix](https://github.com/xalgorix/xalgorix) is a standalone, AI-driven web pentest
(Go, Apache-2.0). An LLM agent runs a 22-phase methodology against a web app or API; a
**separate verifier** (phase 20) re-exploits every finding before it is reported, so the
report carries proof, not guesses. It ships as its own pinned Docker image
(`xalgord/xalgorix`) and is driven from the **sidebar** like strix.

- **LLM stays local.** Xalgorix reads `XALGORIX_API_BASE`; SecSuite points it at the local
  OpenAI-compatible endpoint (the `ki` router), so no second model runtime is started. The
  chosen `[llm].xalgorix_profiles` profile is preloaded; with none set, the dialog offers
  only “(default)”.
- **Own image, pulled on demand.** The image is large, so it is **not** fetched by the
  default sidecar step. Pull it in **“Toolbox”** or with `setup/update.sh apply xalgorix`.
  The tag is **pinned** — a version jump is a deliberate edit (see the Updates section).
  Once the image is present, the **Xalgorix** button appears in the sidebar.
- **How it runs.** Ephemeral (`docker run --rm`), `--privileged` and `--network host` (to
  reach the host `ki` router and send real traffic), self-update hard-off. A full scan
  always includes the verifier; there is no separate switch. Output lands under
  `~/SecSuite-Ergebnisse/<timestamp>-xalgorix/`.
- **Targets & OOB.** The authorization gate runs first — Xalgorix attacks for real. Local or
  private targets need the **“allow local targets”** checkbox. Blind-vuln (out-of-band)
  checks are **on by default** via the public Interactsh server, so target-specific
  callbacks reach a third-party host; a checkbox in the dialog turns them off for
  sensitive targets.

> ⚠️ Only against systems you own or are **explicitly authorized** to test.

## ARTEX (optional)

[ARTEX](https://github.com/BaaRai/ARTEX) is a standalone project for LLM-driven pentest
agents (AGPL-3.0). SecSuite can start/stop it as a bridge and switch the active LLM
profile — but does not require it. Provision it:

```sh
setup/artex.sh [TARGET_DIRECTORY]   # clones ARTEX, names the config.toml entries needed
```

Then set `paths.artex_dir` in the config. Without ARTEX only the ARTEX buttons stay
inactive.

## Operation

1. Start the **engine** at the lower left and pick the **model** at the top. “Fallback”
   switches quickly to the fallback model in case the main model refuses a task (an
   automatic fallback on refusal is technically not possible).
2. Start/open **ARTEX**, **strix** or **Xalgorix** from the sidebar if needed.
3. Pick an area, enter targets/interfaces/file, switch on the checks (“Recommended” sets
   a sensible default), **Start selected**. Confirm target addresses with Enter; several
   can be pasted at once.
4. Confirm authorization → live log under **Results** → **Analyze with AI** summarizes
   the output in a structured way.

Results land under `~/SecSuite-Ergebnisse/<timestamp>-<type>/`.

![The Results view: a scan's output with the local AI's structured summary, live token-rate telemetry and the model's reasoning (example)](docs/img/secsuite-ai.png)

## Security & good practice

- **Protected interfaces** (`[network].protected_interfaces`) are only read and never
  reconfigured for scanning; they are marked as *protected* in the list.
- **Authorization gate** before every run; intrusive tools off until deliberately chosen.
- Only test your own targets or targets released to you in writing.
- Respect rate limits / bans of the target site and your provider (passive runs, request
  budgets).

## Project structure

```
secsuite/
  __main__.py  __init__.py  config.py  deps.py  settings.py  theme.py  i18n.py
  models.py  tool_registry.py
  backend/  net_interfaces.py  docker_backend.py  ki_backend.py  gufo_backend.py
            artex_backend.py  strix_backend.py  xalgorix_backend.py  system_info.py  authz.py
            ai_analysis.py  cmdbuild.py  runner.py  parsers.py  emba_backend.py  updates.py
  ui/       main_window.py  sidebar.py  model_bar.py  scan_panel.py  dialogs.py
            toolbox_dialog.py  updates_dialog.py  help_view.py  widgets.py  safety.py
scripts/    artex_ctl.sh  nginx-ki-proxy.conf
setup/      emba.sh  pull-sidecars.sh  artex.sh  update.sh
toolbox/    Dockerfile  build.sh  emba-overlay/ (profiles + patch)  emba-src/ (clone, not checked in)
docs/       HELP.en.md  HELP.de.md   (in-app handbook)
install.sh  bootstrap.sh  run.sh  config.example.toml  requirements.txt  MODELS.md  MODELS.de.md  LICENSE
```

## License

MIT — see [LICENSE](LICENSE). EMBA, ARTEX, Xalgorix and the Docker images are under their
own licenses (EMBA: GPLv3, ARTEX: AGPL-3.0, Xalgorix: Apache-2.0); they are only
integrated here or cloned/pulled at runtime, not shipped.
