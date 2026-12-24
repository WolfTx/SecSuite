#!/usr/bin/env python3
"""Regressionstest: der KI-Streaming-Pfad (ai_analysis._stream) muss UTF-8 korrekt
dekodieren — deutsche Umlaute dürfen NICHT zu Mojibake werden.

Hintergrund (im Live-Lauf 2026-12-24 gefunden): llama.cpp liefert den SSE-Stream als
`text/event-stream` OHNE charset. requests nimmt für `text/*` ohne charset ISO-8859-1
an (HTTP-Default), also las `iter_lines(decode_unicode=True)` die UTF-8-Bytes als
Latin-1 — jedes ü wurde zu „Ã¼", ä zu „Ã¤", ß zu „Ã". Fix: resp.encoding = "utf-8".

Dieser Test startet einen lokalen Fake-OpenAI-SSE-Endpoint, der GENAU diesen
Auslöser nachstellt (Content-Type ohne charset), und prüft, dass _stream den Text
unverstümmelt zurückgibt. Kein Modell, kein Docker — rein, schnell, deterministisch.

Start:  /usr/bin/python3 tests/test_stream_encoding.py
"""
from __future__ import annotations

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if not os.environ.get("SECSUITE_CONFIG") and not (ROOT / "config.toml").exists():
    os.environ["SECSUITE_CONFIG"] = str(ROOT / "config.example.toml")

from requests.utils import get_encoding_from_headers

from secsuite.backend import ai_analysis

_ok: list[bool] = []
def check(name, cond):
    _ok.append(bool(cond)); print(("PASS" if cond else "FAIL"), name)

# Text mit allen Umlauten, ß, typografischen Zeichen und einem CJK-freien Gedankenstrich.
REASON_TEXT = "Ich prüfe größere Lücken — Überlegung läuft."
CONTENT_PIECES = [
    "# Prüfplan für „Testziel Shop\"\n\n",
    "Schwachstellen: fehlende Härtung, ",
    "große Angriffsfläche, Übergänge — ",
    "Groß- und Kleinschreibung: ÄÖÜ äöü ß.",
]
EXPECTED = "".join(CONTENT_PIECES)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # still
        pass

    def do_POST(self):
        length = int(self.headers.get("content-length", 0) or 0)
        self.rfile.read(length)  # Payload lesen und verwerfen
        self.send_response(200)
        # DER AUSLÖSER: text/event-stream OHNE charset (wie llama.cpp).
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()

        def sse(obj: dict) -> bytes:
            return b"data: " + json.dumps(obj, ensure_ascii=False).encode("utf-8") + b"\n\n"

        # Ein Reasoning-Chunk ...
        self.wfile.write(sse({"choices": [{"delta": {"reasoning_content": REASON_TEXT}}]}))
        # ... dann die Content-Chunks (in Stücken, damit Mehrbyte-Zeichen über
        # Chunkgrenzen fallen können — das muss der inkrementelle Decoder abfangen).
        for piece in CONTENT_PIECES:
            self.wfile.write(sse({"choices": [{"delta": {"content": piece}}]}))
            self.wfile.flush()
        # Ein timings-Objekt (stat) und Abschluss.
        self.wfile.write(sse({"choices": [{"delta": {}}],
                              "timings": {"predicted_per_second": 42.0, "predicted_n": 7}}))
        self.wfile.write(b"data: [DONE]\n\n")
        self.wfile.flush()


def main() -> int:
    # 0) Der Server stellt den Bug-Auslöser wirklich her?
    check("Fake-Server-Header löst den Bug aus (text/event-stream -> ISO-8859-1)",
          get_encoding_from_headers({"content-type": "text/event-stream"}) == "ISO-8859-1")

    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        endpoint = f"http://127.0.0.1:{port}/v1"
        reason, content, stat = [], [], None
        for kind, payload in ai_analysis._stream(
                [{"role": "user", "content": "x"}], "fake-model", endpoint,
                timeout=10, max_tokens=50):
            if kind == "reason":
                reason.append(payload)
            elif kind == "content":
                content.append(payload)
            elif kind == "stat":
                stat = payload
        got_content = "".join(content)
        got_reason = "".join(reason)
    finally:
        srv.shutdown()

    check("Content exakt dekodiert (keine Verstümmelung)", got_content == EXPECTED)
    check("Reasoning exakt dekodiert", got_reason == REASON_TEXT)
    check("echte Umlaute vorhanden (ü/ä/ö/ß)",
          all(c in got_content for c in "üäößÄÖÜ"))
    check("kein Mojibake-Marker 'Ã' im Content", "Ã" not in got_content and "Ã" not in got_reason)
    check("kein Ersatzzeichen U+FFFD", "\ufffd" not in got_content and "\ufffd" not in got_reason)
    check("stat (timings) durchgereicht", bool(stat) and stat.get("predicted_n") == 7)

    print(f"\n{sum(_ok)}/{len(_ok)} Checks")
    sys.stdout.flush()
    return 0 if all(_ok) else 1


if __name__ == "__main__":
    sys.exit(main())
