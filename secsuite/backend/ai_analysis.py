"""KI-Auswertung der Scan-Ausgaben über den lokalen Router `ki` (OpenAI-Format).

Schickt die gesammelte Tool-Ausgabe an das gewählte Modell und bittet um eine
strukturierte Einschätzung (Befunde, Schweregrad, nächste Schritte). Alles bleibt
lokal — nichts verlässt den Rechner.
"""
from __future__ import annotations

from .ki_backend import KI_ENDPOINT, profile_for

SYSTEM_PROMPT_DE = (
    "Du bist ein erfahrener Penetrationstester und wertest Ausgaben von "
    "Security-Werkzeugen für eine autorisierte Prüfung aus. Fasse die Befunde "
    "strukturiert zusammen: (1) bestätigte/wahrscheinliche Schwachstellen mit "
    "Schweregrad (kritisch/hoch/mittel/niedrig/info), (2) auffällige Dienste/Ports, "
    "(3) konkrete nächste Prüfschritte. Sei präzise, keine Spekulation ohne Beleg, "
    "nenne betroffene Hosts/URLs. Antworte auf Deutsch."
)


def analyze(tool_output: str, model_key: str, context: str = "", *, timeout: int = 600) -> str:
    import requests  # lokal importiert, damit das Modul ohne requests ladbar bleibt

    content = tool_output
    if len(content) > 120_000:          # große Ausgaben beschneiden
        content = content[:60_000] + "\n…[gekürzt]…\n" + content[-60_000:]
    user = (f"Kontext: {context}\n\n" if context else "") + \
           "Hier die Werkzeug-Ausgabe:\n\n```\n" + content + "\n```"

    payload = {
        "model": profile_for(model_key),
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT_DE},
            {"role": "user", "content": user},
        ],
        "temperature": 0.3,
        "stream": False,
    }
    resp = requests.post(f"{KI_ENDPOINT}/chat/completions", json=payload, timeout=timeout)
    resp.raise_for_status()
    data = resp.json()
    return data["choices"][0]["message"]["content"]
