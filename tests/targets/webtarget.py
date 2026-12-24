#!/usr/bin/env python3
"""Absichtlich verwundbare Mini-Webseite als LOKALES Testziel für SecSuite.

NUR zum Selbsttest der Suite. Bindet sich standardmäßig an die Docker-Bridge-
Gateway-IP (vom Host und von den Toolbox-Containern erreichbar, NICHT im LAN) —
Web-Scans laufen ohne `--network host`, darum nicht an 127.0.0.1 binden, sonst
sieht der Container nur sich selbst. Keine Fremd-Abhängigkeiten (nur stdlib).

Gepflanzte Funde (deterministisch): alter Server-Banner, fehlende Security-Header,
reflektiertes XSS (/search?q=), ungeschütztes /admin, Verzeichnislisting (/files/),
robots.txt mit Pfaden, exponiertes /.git/HEAD, Backup-Datei, Cookie ohne HttpOnly/
Secure. Mit --cert zusätzlich HTTPS mit (schwach konfiguriertem) TLS für testssl/
sslyze — Selbstsigniert plus alte Protokolle erlaubt.

Start/Stop: Prozess starten, nach dem Test mit SIGTERM beenden (wer startet, stoppt
auch). Beispiel siehe tests/targets/README.md.
"""
from __future__ import annotations

import argparse
import html
import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BANNER = "Apache/2.2.14 (Unix) mod_ssl/2.2.14 OpenSSL/0.9.8k"  # bewusst alt
# Fake-Testcredential (kein echtes Geheimnis) — als "Secret in Source"-Fund.
_LEAK = "<!-- TODO vor Release entfernen: admin:Sommer2024! -->"

_INDEX = f"""<!doctype html>
<html lang="de"><head><meta charset="utf-8"><title>Testziel Shop</title>{_LEAK}
</head><body>
<h1>Willkommen im Test-Shop</h1>
<p>Interne Links: <a href="/admin">Admin</a> · <a href="/files/">Dateien</a> ·
<a href="/search?q=test">Suche</a> · <a href="/backup/db.sql">Backup</a></p>
<form action="/search" method="get"><input name="q" placeholder="Suche"></form>
</body></html>"""

_ADMIN = """<!doctype html><title>Admin</title><h1>Administrationsbereich</h1>
<p>Angemeldet als <b>root</b> (keine Authentifizierung).</p>
<ul><li>Nutzer verwalten</li><li>Konfiguration</li><li>Datenbank-Dump</li></ul>"""

_FILES = """<!doctype html><title>Index of /files</title><h1>Index of /files/</h1>
<pre><a href="../">../</a>
<a href="config.php.bak">config.php.bak</a>      2024-01-02 11:20  2.1K
<a href="users.csv">users.csv</a>              2024-01-02 11:21  8.4K
<a href="id_rsa">id_rsa</a>                 2024-01-02 11:22  1.6K
</pre>"""

_ROBOTS = "User-agent: *\nDisallow: /admin\nDisallow: /backup\nDisallow: /.git/\n"
_GIT_HEAD = "ref: refs/heads/main\n"
_BACKUP = ("-- MySQL dump\n"
           "INSERT INTO users VALUES (1,'admin','21232f297a57a5a743894a0e4a801fc3');\n"
           "-- password hash above is MD5('admin')\n")


class Handler(BaseHTTPRequestHandler):
    server_version = BANNER          # alter Banner im Server-Header
    sys_version = ""

    def log_message(self, *a):       # still: kein Konsolen-Spam im Test
        pass

    def _send(self, code: int, body: str, ctype: str = "text/html; charset=utf-8"):
        data = body.encode("utf-8", "replace")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        # Absichtlich OHNE CSP, X-Frame-Options, X-Content-Type-Options, HSTS.
        # Cookie bewusst ohne HttpOnly/Secure.
        self.send_header("Set-Cookie", "session=1a2b3c4d; Path=/")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        p = urlparse(self.path)
        path = p.path
        if path == "/":
            return self._send(200, _INDEX)
        if path == "/search":
            q = parse_qs(p.query).get("q", [""])[0]
            # Reflektiertes XSS: q wird NICHT escaped eingebettet.
            return self._send(200, f"<!doctype html><title>Suche</title>"
                                   f"<h1>Ergebnisse für: {q}</h1><p>Nichts gefunden.</p>")
        if path == "/admin":
            return self._send(200, _ADMIN)
        if path == "/files/" or path == "/files":
            return self._send(200, _FILES)
        if path == "/robots.txt":
            return self._send(200, _ROBOTS, "text/plain; charset=utf-8")
        if path == "/.git/HEAD":
            return self._send(200, _GIT_HEAD, "text/plain; charset=utf-8")
        if path == "/backup/db.sql":
            return self._send(200, _BACKUP, "text/plain; charset=utf-8")
        if path == "/api/users":
            uid = parse_qs(p.query).get("id", ["1"])[0]
            # IDOR: jede id liefert einen Datensatz, keine Zugriffsprüfung.
            return self._send(200, f'{{"id":{uid!r},"user":"user{uid}","role":"admin"}}',
                              "application/json")
        return self._send(404, "<!doctype html><title>404</title><h1>Not Found</h1>"
                               f"<p>{html.escape(path)}</p>")


def _serve(host: str, port: int, ctx: ssl.SSLContext | None, label: str):
    srv = ThreadingHTTPServer((host, port), Handler)
    if ctx is not None:
        srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    print(f"[webtarget] {label} auf https://{host}:{port}" if ctx
          else f"[webtarget] {label} auf http://{host}:{port}", flush=True)
    srv.serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="172.17.0.1")
    ap.add_argument("--http-port", type=int, default=8099)
    ap.add_argument("--https-port", type=int, default=0, help="0 = kein HTTPS")
    ap.add_argument("--cert", default="")
    ap.add_argument("--key", default="")
    args = ap.parse_args()

    threads = []
    t = threading.Thread(target=_serve, args=(args.host, args.http_port, None, "HTTP"),
                         daemon=True)
    t.start()
    threads.append(t)

    if args.https_port and args.cert and args.key:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(args.cert, args.key)
        # Bewusst schwach: alte Protokolle zulassen (Fund für testssl/sslyze).
        try:
            ctx.minimum_version = ssl.TLSVersion.TLSv1
        except (ValueError, AttributeError):
            pass
        ctx.set_ciphers("ALL:@SECLEVEL=0")
        th = threading.Thread(target=_serve,
                              args=(args.host, args.https_port, ctx, "HTTPS"),
                              daemon=True)
        th.start()
        threads.append(th)

    for th in threads:
        th.join()


if __name__ == "__main__":
    main()
