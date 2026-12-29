# Security Policy

SecSuite is a tool for **authorized** security testing. This policy covers vulnerabilities
in **SecSuite's own code** (the GUI, backends and build scripts in this repository), not
issues in the third-party tools it orchestrates (nmap, nuclei, OWASP ZAP, EMBA, ARTEX,
strix, Xalgorix, …) — please report those upstream.

## Supported versions

SecSuite is young and moves fast. Only the latest released version (and `main`) receives
security fixes.

| Version | Supported |
|---|---|
| latest `0.4.x` / `main` | ✅ |
| older | ❌ |

## Reporting a vulnerability

Please report privately — do **not** open a public issue for a security problem.

1. Go to the repository's **Security** tab → **Report a vulnerability** (GitHub private
   vulnerability reporting). This opens a private advisory that only the maintainer sees.
2. Include: the affected file/area, the version or commit, a description, and steps to
   reproduce (a minimal proof of concept helps).

You can expect an acknowledgement within a few days. As a small project there is no formal
SLA, but valid reports are taken seriously and fixed as fast as is practical. Please allow a
reasonable disclosure window before publishing details.

## Scope notes (threat model)

SecSuite deliberately does powerful things; the following are **by design**, not
vulnerabilities:

- It runs tool containers with elevated privileges (`--network host`,
  `NET_RAW`/`NET_ADMIN`, and for some sidecars `--privileged`) so real interfaces and raw
  sockets work.
- It executes active security tools against targets **you** provide, after an explicit
  authorization dialog. Using it against systems you are not authorized to test is misuse,
  not a vulnerability.
- `config.toml`, the `branding/` folder and scan results stay local and are gitignored.

In scope, for example: command injection through unsanitized input reaching a built command
line, a path traversal in result handling, secrets written to disk or logs unexpectedly, or
a privilege escalation beyond what a run requires.

Thank you for helping keep SecSuite and its users safe.
