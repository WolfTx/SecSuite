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

# Für den Skill-Advisor: ein strix-Skill-Playbook (ohne das strix-Framework) auf ein
# Ziel anwenden und einen konkreten Prüfplan erzeugen — nicht Werkzeug-Ausgaben
# zusammenfassen.
SYSTEM_PROMPT_SKILL_DE = (
    "Du bist ein erfahrener Penetrationstester. Dir wird ein Methodik- oder "
    "Technik-Playbook (ein „Skill“ aus dem strix-Projekt) und ein konkretes Ziel "
    "vorgelegt. Wende das Playbook auf das Ziel an und erstelle einen konkreten, "
    "priorisierten Prüfplan: welche Schritte in welcher Reihenfolge, welche "
    "Werkzeuge und Payloads, worauf zu achten ist und welche Belege zu sichern "
    "sind. Liegen Scan- oder Werkzeug-Ausgaben bei, beziehe sie ein — was bestätigt "
    "oder widerlegt das Playbook, was ist der nächste Schritt. Trenne Gesichertes "
    "von Vermutung und nenne betroffene Hosts, URLs oder Pfade. Weise dort auf "
    "Autorisierungs- und Rechtsgrenzen hin, wo aktive Tests nötig würden. "
    "Antworte AUSSCHLIESSLICH auf Deutsch und verwende KEINE chinesischen, "
    "japanischen oder koreanischen Schriftzeichen. Nutze korrekte deutsche Umlaute "
    "(ä, ö, ü, ß)."
)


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
    return _stream(_messages(tool_output, context), model_name, endpoint,
                   timeout, max_tokens)


def _stream(messages: list[dict], model_name: str, endpoint: str | None,
            timeout: int, max_tokens: int):
    """Gemeinsamer Streaming-Kern: schickt ``messages`` und liefert ``(kind, text)``-
    Paare (``"reason"`` / ``"content"`` / ``"stat"``)."""
    import json
    import requests

    base = endpoint or KI_ENDPOINT
    payload = {
        "model": model_name,
        "messages": messages,
        "temperature": 0.3,
        "max_tokens": max_tokens,
        "stream": True,
        "timings_per_token": True,   # llama.cpp hängt je Chunk ein timings-Objekt an
        **_SAMPLING,
    }
    with requests.post(f"{base}/chat/completions", json=payload,
                       stream=True, timeout=timeout) as resp:
        resp.raise_for_status()
        # llama.cpp sendet den SSE-Stream als `text/event-stream` OHNE charset.
        # requests nimmt für `text/*` ohne charset ISO-8859-1 an (HTTP-Default),
        # sodass `decode_unicode=True` die UTF-8-Bytes als Latin-1 liest und deutsche
        # Umlaute zu Mojibake macht (ü -> Ã¼, ä -> Ã¤, ß -> Ã). Darum UTF-8 erzwingen;
        # der inkrementelle Decoder fängt über Chunkgrenzen geteilte Mehrbyte-Zeichen ab.
        resp.encoding = "utf-8"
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


def _advisor_messages(skill_name: str, skill_body: str, task: str) -> list[dict]:
    body = skill_body
    if len(body) > 80_000:              # sehr lange Playbooks beschneiden
        body = body[:80_000] + "\n…[gekürzt]…"
    user = (f"# Skill(s): {skill_name}\n\n{body}\n\n"
            f"---\n\n# Ziel / Aufgabe\n\n{task}")
    return [
        {"role": "system", "content": SYSTEM_PROMPT_SKILL_DE},
        {"role": "user", "content": user},
    ]


def advise_stream(skill_name: str, skill_body: str, task: str, model_name: str,
                  endpoint: str | None = None, *, timeout: int = 900,
                  max_tokens: int = 16000):
    """Wendet ein strix-Skill-Playbook (ohne das strix-Framework) über die lokale
    Engine auf ein Ziel an und streamt wie :func:`analyze_stream`."""
    return _stream(_advisor_messages(skill_name, skill_body, task), model_name,
                   endpoint, timeout, max_tokens)


def advise(skill_name: str, skill_body: str, task: str, model_name: str,
           endpoint: str | None = None, *, timeout: int = 600) -> str:
    """Nicht-gestreamte Variante von :func:`advise_stream` (für Tests/Skripte)."""
    import requests

    base = endpoint or KI_ENDPOINT
    payload = {
        "model": model_name,
        "messages": _advisor_messages(skill_name, skill_body, task),
        "temperature": 0.3,
        "stream": False,
        **_SAMPLING,
    }
    resp = requests.post(f"{base}/chat/completions", json=payload, timeout=timeout)
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]
