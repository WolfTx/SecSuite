# SecSuite — Handbook

This handbook explains the interface options in more depth than the small help
bubbles. In the GUI, the circled question mark (ⓘ) next to an option opens the short
explanation; the **“more …”** link inside it jumps here to the matching section.

> ⚠️ **Authorized use only.** SecSuite performs active security checks. Only test
> systems for which you have explicit, preferably written permission. Every run is
> gated by a confirmation dialog; strongly interfering tools are off out of the box.

---

## Authorization

Before every run a dialog asks you to confirm that you are allowed to test the listed
targets — your own systems, or written permission from the owner. The dialog lists the
detected targets and the highest selected level of interference. If the selection
contains strongly interfering (brute-force / exploitation-style) checks, it warns in
addition. The run starts only once you confirm. This gate is deliberately not
switchable off: it is the legal and practical core of the suite.

## Intensity

Every check carries a mark for how strongly it interferes with the target:

- **passive** — reads only, sends nothing active to the target;
- **safe** — very restrained, ordinary requests;
- **active** — sends probes/requests (e.g. light directory brute force, scanners);
- **aggressive** — loud and resource-hungry, clearly noticeable at the target;
- **intrusive** — brute force / exploitation; **off** out of the box and usable only
  after a deliberate selection and confirmation.

The mark drives the warnings and the confirmation gate. Start low and raise it only
when the target and your permission allow.

## Selecting checks

Each area offers a catalog of individual checks that you switch on and off.
**Recommended selection** sets a sensible default: the most important, not strongly
interfering checks of the area on, the rest off. It is a good starting point you then
adjust. Some checks have extra options (word lists, time budgets, …); the question
mark beside them explains those.

## Interfaces

For network checks you pick the network adapters (multi-select). Plugged-in USB
adapters (`enx…`) appear **live** in the list — so you can test a device through its
own adapter without touching the home network. Adapters marked **protected** in the
configuration (e.g. your home-network cable `eno1`) are only read and **never**
reconfigured for scanning; they are labeled accordingly in the list.

## Local network

Checks on the local network: find hosts and services, detect ports and versions,
probe for known weaknesses. Input is the chosen adapters and/or target addresses
(single IPs, ranges, CIDR). Typical tools: nmap (discovery, ports, services, vuln
scripts), arp-scan, masscan, enum4linux-ng, SNMP queries, ike-scan, testssl. These
runs go through the Kali container in host-network mode, so the real adapters
(including USB) are visible.

## Website

Checks against one or more **URLs**: detect server and technologies, look for known
gaps and misconfigurations, inspect TLS. Add target addresses with Enter; several can
be pasted at once. Typical tools: nuclei, nikto, OWASP ZAP baseline, whatweb, httpx,
directory discovery (gobuster/ffuf/feroxbuster), wpscan, testssl/sslyze, dalfox;
sqlmap is strongly interfering and stays off until deliberately chosen. If ARTEX is
running, the web area can additionally hand an agentic task to ARTEX.

## Firmware

Analysis of a **firmware image** (file). Unpack and inspect the file system, look for
embedded secrets and vulnerable components, match known CVEs. Typical tools: binwalk
(incl. extraction/entropy), unblob, checksec, cve-bin-tool, trufflehog, strings, a
file-system audit, and **EMBA** as a whole-image analysis. EMBA runs from its own
image at a pinned state with a SecSuite overlay; without the (large) CVE/EPSS feeds
the static analysis runs in full, only without the CVE match.

## Engine (ki / gufo)

Where the AI gets its language model for the analysis. **ki** is the router (port 8090): it
splits one large model into several slots and is the prerequisite for ARTEX and for
strix. **gufo** is a ROCm container (port 8091): it loads a model directly, often
faster, but offers no router features. Only **one** large engine runs at a time (the
GPU memory holds no more). Start, stop and the memory reading are in the sidebar on the
lower left; starting gufo loads the model directly and can take a while, while starting
ki first only brings the router up.

## Model & fallback

The **model/profile** used to analyze the output is chosen in the header at the top.
The choices and their names come from your `config.toml` (`[[llm.models]]` or the gufo
models). **Fallback** switches quickly to the second model in the ki list — e.g. an
uncensored one — in case the main model refuses a legitimate task. There is no
automatic switch on refusal, hence this button.

## LLM parameters

Fine-tuning the engine. Empty fields mean: profile/model default. The values apply
from the **next start** of the engine.

- **Context size** — how many tokens of input + output fit in the window. Larger = more
  log fits, but uses more memory.
- **Reasoning effort** — how long the model thinks before answering. Higher = more
  thorough but slower until the first word.
- **Temperature** — randomness of the answer. Low (e.g. 0.2) = sober and reproducible,
  high = more creative. For analysis prefer low.
- **Seed** — fixed seed for the random generator; same seed + same input gives a
  reproducible answer. Empty = random each time.
- **Top-p / Top-k / Min-p** — limit the choice to the most likely tokens (by sum p, by
  count k, or by a fraction of the top probability). Lower = more focused.
- **Max tokens** — upper limit of generated tokens per answer.
- **Thinking mode (gufo)** — turns the gufo engine's thinking on, off or auto; when off,
  the reasoning effort has no effect.
- **Speculative decoding (MTP)** — a small helper model proposes tokens that the large
  one confirms; often faster. Turn it off if it causes trouble.

## AI analysis

**Analyze with AI** sends the collected output to the chosen model and summarizes the
findings in a structured way. For firmware it is not the huge raw log but a condensed
summary that goes to the model (otherwise it blows the context window). The answer
appears live in the log, the thinking progress in the status bar; below the results a
telemetry line shows speed, context fill and duration. An engine must be running.

## strix (agentic pentest)

**strix** (usestrix/strix) is an LLM agent that explores a target on its own and
attacks it actively. It uses the **ki** router as its language model and needs Docker.
Authorized targets only — the GUI asks for permission first. The options in the dialog:

- **Target** — a URL, a code repository (path or URL) or an IP.
- **strix profile (ki)** — which ki profile strix uses as its language model. strix
  loads a very large system prompt and drives the router serially; it needs a profile
  with a large **single** context, not the ARTEX profiles that are split across many
  slots.
- **Mode** — `quick` (a single agent, fast), `standard` (a root agent plus specialists
  for recon, exploitation, reporting) or `deep` (most thorough, slowest).
- **Turn limit** — maximum number of agent steps. Keep it low for a first run with a
  local model (e.g. 40) so it does not run away. 0 = strix default (500).

## Xalgorix (AI web pentest)

**Xalgorix** (xalgord/xalgorix) is an LLM agent that tests a web app or API on its own
across a 22-phase methodology and attacks it actively; a **separate verifier** (phase 20)
re-exploits every finding before it is reported, so the report carries proof. It uses the
**ki** router as its language model and runs in its own **privileged** container with host
networking, so no second model runtime starts. Authorized targets only — the GUI asks for
permission first. The image is large and pinned; pull it in **Toolbox** or with
`setup/update.sh apply xalgorix`, and the sidebar button appears once it is present. The
options in the dialog:

- **Target** — a web URL or an API.
- **Xalgorix profile (ki)** — which ki profile Xalgorix uses as its language model. Like
  strix it needs a profile with a large **single** context, not the ARTEX profiles that
  are split across many slots.
- **Allow local/private targets** — Xalgorix refuses private and LAN addresses by default;
  switch this on for your own test containers, and reach them by their container or LAN IP,
  not `127.0.0.1`/`localhost` (which Xalgorix always blocks as its own machine under host
  networking). Leave it off for internet targets.
- **Blind-vuln check (OOB)** — out-of-band verification via the public Interactsh server
  (reveals SSRF and blind injection). On by default; turn it off for sensitive targets so
  that no target-specific callbacks reach a third-party server.

A full scan always runs the verifier (there is no separate switch). Output lands under
`~/SecSuite-Ergebnisse/<timestamp>-xalgorix/`.

## Toolbox

Manages the Docker image with the actual tools (nmap, nuclei, …). Here you check the
status, build/update/refresh the image, and roll it back to an earlier, **dated** state
when needed. Every build is created under a dated tag; `:latest` is moved only after a
passed smoke test, and the rollback is a `docker tag`. The sidecar images (OWASP ZAP,
EMBA) are pulled here too.

## Updates

Compares the bundled frameworks (SecSuite itself, EMBA, ARTEX, the toolbox, the sidecar
images and the Python packages) with the latest state and rebuilds them on request.
**Checking** is always available; **applying** an update is always a deliberate click.
The **Automatic check** switch lets SecSuite look for new states in the background,
rarely, and only **report** — it never applies anything by itself. ki, gufo and strix
appear for display only: they are managed elsewhere (in the local-AI project) and
deliberately not updated here. The same is available on the command line:
`setup/update.sh`.

## View

Three display settings, in the sidebar at the bottom:

- **Interface size** — scales the whole GUI. “System default” uses the desktop setting;
  a factor (e.g. 150 %) helps on a 4K monitor the desktop does not scale itself. Takes
  effect after a restart.
- **Language** — switches between German and English. The header and sidebar follow
  immediately, the input pages after a restart.
- **Light / dark** — switches between the light and dark color scheme.
