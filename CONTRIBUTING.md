# Contributing to SecSuite

Thanks for your interest. SecSuite is a tool for **authorized** security testing; please
keep that ethos in everything you contribute (see the warning in the README and in
[SECURITY.md](SECURITY.md)).

## Ways to help

- **Report a bug:** open an issue with steps to reproduce, your OS, Docker and Python
  versions, and the relevant log excerpt. Do **not** paste real targets, credentials or
  customer data.
- **Report a security issue:** privately, via the **Security** tab -> **Report a
  vulnerability** (see [SECURITY.md](SECURITY.md)). Please do not open a public issue for it.
- **Suggest a feature or a new catalog tool:** open an issue describing the tool, what it
  needs (network, a target URL, a file) and whether it is passive or intrusive.
- **Ask a question or share an idea:** use **Discussions**.

## Development setup

SecSuite ships the sources and the build path; there is no committed virtualenv.

```sh
git clone https://github.com/WolfTx/SecSuite.git && cd SecSuite
./install.sh          # guided: prerequisites, config.toml, .venv, EMBA, toolbox
./run.sh              # or: .venv/bin/python -m secsuite
```

Requirements: Docker, Python 3.11+ and git. The AI analysis needs an OpenAI-compatible
endpoint (see [MODELS.md](MODELS.md)); without one the scans still run and only the AI
summary stays empty.

Your machine- and person-specific settings live in `config.toml` (gitignored). Never commit
`config.toml`, the `branding/` folder, scan results or any secret.

## Running the tests

The GUI is tested in-process with a headless driver (no remote-control surface is built into
the tool). Use the system Python that has PySide6, so the suite does not touch your real
settings:

```sh
/usr/bin/python3 tests/gui_harness.py          # drives the real GUI offscreen, no Docker/LLM
/usr/bin/python3 tests/test_xalgorix_argv.py   # argv/env of the Xalgorix runner
/usr/bin/python3 tests/test_stream_encoding.py # AI streaming decode (UTF-8), no model
/usr/bin/python3 tests/realscan.py             # real toolbox scans vs. local targets (needs Docker)
```

`gui_harness.py` and the unit tests need no model and no network. `realscan.py` builds the
local test targets under `tests/targets/`, runs real tools against them and cleans up after
itself.

## Pull requests

- Branch off `main`, keep each PR focused, and describe what you changed and how you tested
  it.
- Match the surrounding style (PEP 8, type hints, small guarded slots; see `ui/safety.py`).
  Keep the GUI responsive: long work goes on a worker thread, never the UI thread.
- **Bilingual.** User-facing strings live in `secsuite/i18n.py` as `(de, en)` pairs, and the
  handbook exists as `docs/HELP.de.md` and `docs/HELP.en.md`. If you add or change a string
  or a help section, update **both** languages. The README likewise exists as `README.md`
  (EN) and `README.de.md` (DE).
- Before opening the PR, run `python -m compileall secsuite` and the tests above, and make
  sure `gui_harness.py` stays green.

## Scope

SecSuite orchestrates third-party tools; it does not fork them. A fix for nmap, nuclei,
OWASP ZAP, EMBA, ARTEX, strix or Xalgorix belongs upstream. What belongs here is the GUI,
the tool catalog (`tool_registry.py`), the command building (`cmdbuild.py`), the backends
and the docs.

## License

By contributing you agree that your contribution is licensed under the project's
[MIT license](LICENSE).
