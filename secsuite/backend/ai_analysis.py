"""KI-Auswertung der Scan-Ausgaben über den lokalen Router `ki` (OpenAI-Format).

Schickt die gesammelte Tool-Ausgabe an das gewählte Modell und bittet um eine
strukturierte Einschätzung (Befunde, Schweregrad, nächste Schritte). Alles bleibt
lokal — nichts verlässt den Rechner.
"""
from __future__ import annotations

from .ki_backend import KI_ENDPOINT

SYSTEM_PROMPT_DE = (
    "Du bist ein erfahrener Penetrationstester und wertest Ausgaben von "
    "Security-Werkzeugen für eine autorisierte Prüfung aus. Fasse die Befunde "
    "strukturiert zusammen: (1) bestätigte/wahrscheinliche Schwachstellen mit "
    "Schweregrad (kritisch/hoch/mittel/niedrig/info), (2) auffällige Dienste/Ports, "
    "(3) konkrete nächste Prüfschritte. Sei präzise, keine Spekulation ohne Beleg, "
    "nenne betroffene Hosts/URLs. "
    "Antworte AUSSCHLIESSLICH auf Deutsch und verwende KEINE chinesischen, "
    "japanischen oder koreanischen Schriftzeichen. Nutze korrekte deutsche Umlaute "
    "(ä, ö, ü, ß)."
)

# Stabileres Sampling gegen Ausreißer (CJK-Einsprengsel, Wiederholungen), die
# besonders abliterierte Modelle wie qwen4-unzensiert zeigen: etwas fokussierter
# (top_p) plus leichte Wiederholungs-Strafe. Gilt für ki und gufo (beide llama.cpp).
# Das ersetzt nicht die Empfehlung, für die Auswertung das saubere qwen4 zu nutzen —
# es dämpft nur die Symptome, wenn doch das unzensierte Modell läuft.
_SAMPLING = {"top_p": 0.9, "repeat_penalty": 1.1}


def _messages(tool_output: str, context: str) -> list[dict]:
    content = tool_output
    if len(content) > 120_000:          # große Ausgaben beschneiden
        content = content[:60_000] + "\n…[gekürzt]…\n" + content[-60_000:]
    user = (f"Kontext: {context}\n\n" if context else "") + \
           "Hier die Werkzeug-Ausgabe:\n\n```\n" + content + "\n```"
    return [
        {"role": "system", "content": SYSTEM_PROMPT_DE},
        {"role": "user", "content": user},
    ]


def analyze(tool_output: str, model_name: str, context: str = "",
            endpoint: str | None = None, *, timeout: int = 600) -> str:
    """`model_name` ist der beim Endpoint erwartete Modellname (ki-Profil oder
    gufo-Modell); `endpoint` die Basis-URL der aktiven Engine (Default: ki)."""
    import requests  # lokal importiert, damit das Modul ohne requests ladbar bleibt

    base = endpoint or KI_ENDPOINT
    payload = {
        "model": model_name,
        "messages": _messages(tool_output, context),
        "temperature": 0.3,
        "stream": False,
        **_SAMPLING,
    }
    resp = requests.post(f"{base}/chat/completions", json=payload, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]


def analyze_stream(tool_output: str, model_name: str, context: str = "",
                   endpoint: str | None = None, *, timeout: int = 900,
                   max_tokens: int = 16000):
    """Wie :func:`analyze`, aber als Generator für die Live-Anzeige.

    Liefert ``(kind, text)``-Paare im Stream: ``kind == "content"`` ist die
    eigentliche Antwort (ins Log), ``kind == "reason"`` sind Denk-Token (nur für
    eine Fortschrittsanzeige — Qwen4 „denkt" bei reasoning-effort=high erst lange,
    bevor Antworttext kommt; ohne Stream wirkt die GUI dann minutenlang eingefroren).
    ``max_tokens`` deckelt die Erzeugung (Denken + Antwort) als Durchgeh-Schutz.
    """
    import json
    import requests

    base = endpoint or KI_ENDPOINT
    payload = {
        "model": model_name,
        "messages": _messages(tool_output, context),
        "temperature": 0.3,
        "max_tokens": max_tokens,
        "stream": True,
        "timings_per_token": True,   # llama.cpp hängt je Chunk ein timings-Objekt an
        **_SAMPLING,
    }
    with requests.post(f"{base}/chat/completions", json=payload,
                       stream=True, timeout=timeout) as resp:
        resp.raise_for_status()
        for raw in resp.iter_lines(decode_unicode=True):
            if not raw or not raw.startswith("data:"):
                continue
            data = raw[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
                delta = obj["choices"][0].get("delta", {}) or {}
            except (ValueError, KeyError, IndexError):
                continue
            if delta.get("reasoning_content"):
                yield ("reason", delta["reasoning_content"])
            if delta.get("content"):
                yield ("content", delta["content"])
            tm = obj.get("timings")
            if tm:
                yield ("stat", tm)
