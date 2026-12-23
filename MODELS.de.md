<!-- Language / Sprache -->
[English](MODELS.md) · **Deutsch**

# KI-Modelle in SecSuite

SecSuite nutzt ein lokales Sprachmodell für zwei Dinge: die **Auswertung** von
Tool-Ausgaben in der GUI und – optional – die **LLM-Agenten** von ARTEX. Die Suite
hängt dabei an **keinem bestimmten Modell**. Sie spricht jedes **OpenAI-kompatible
Endpoint** an; welches Modell dahinter läuft, entscheidest du in der Config.

---

## 1. Wie SecSuite an das Modell kommt

SecSuite ruft einen OpenAI-kompatiblen Chat-Endpoint auf (`/v1/chat/completions`).
Alles Modellspezifische steht im Abschnitt `[llm]` deiner `config.toml`:

```toml
[llm]
host = "127.0.0.1"
port = 8090
default_model = "bartowski"

  [[llm.models]]
  key           = "bartowski"            # Schlüssel in der GUI-Auswahl
  label         = "Qwen4 (sauber)"       # Anzeigename im Dropdown
  profile       = "qwen4-bartowski"      # Wert im "model"-Feld der Anfrage
  artex_profile = "qwen4-bartowski (lokal)"  # optional: Profilname in der ARTEX-DB

  [[llm.models]]
  key           = "uncensored"
  label         = "Qwen4 (unzensiert, Fallback)"
  profile       = "qwen4-uncensored"
  artex_profile = "qwen4-uncensored (Fallback)"
```

- **`profile`** landet im `model`-Feld der Anfrage. Bei einem einfachen Endpoint,
  das nur ein Modell bedient, trägst du einfach dessen Modellnamen ein.
- **`key`/`label`** steuern nur die GUI-Auswahl.
- **`artex_profile`** ist nur nötig, wenn du ARTEX nutzt (siehe unten).

### Optional: einen lokalen Router mitsteuern

Wenn du einen lokalen Router betreibst, der per `model`-Feld zwischen mehreren
großen Modellen umschaltet (und immer nur eines geladen hält), kann SecSuite ihn
zusätzlich **starten/stoppen/vorladen**. Dafür zeigt `paths.ki_dir` auf ein
Verzeichnis mit einem ausführbaren `ki`-Skript:

```toml
[paths]
ki_dir = "/pfad/zu/deinem/router"   # enthält ein ausführbares "ki"
```

Fehlt das, ist das völlig in Ordnung: Du startest dein Endpoint selbst, und die
Router-Knöpfe in der GUI melden nur „kein Router konfiguriert" statt zu stürzen.

---

## 2. Welches Modell? Die zwei Rollen

SecSuite ist auf **zwei Rollen** ausgelegt, nicht auf zwei bestimmte Modelle:

1. **Regelmodell (sauberes Original).** Für die normale Auswertung. Ein gutes,
   unverbogenes Instruct-Modell liefert die beste Qualität.
2. **Fallback (unzensiert/abliteriert).** Sicherheits-Tool-Ausgaben (Exploits,
   Passwort-Hashes, Angriffspfade) lehnen manche Modelle ab. Die GUI bietet darum
   „mit unzensiert wiederholen" an. Dafür ein abliteriertes Modell derselben
   Familie, damit die Umschaltung zügig bleibt.

Beide Rollen auf **dasselbe** Modell zu legen ist erlaubt — dann entfällt der
Fallback-Effekt. Du brauchst also mindestens eines, sinnvoll sind zwei.

---

## 3. Referenz-Setup (Entwicklungsrechner)

Entwickelt und getestet wurde SecSuite auf einem **AMD Ryzen AI Max („Strix Halo")**
mit großem, geteiltem Speicher (unified memory, bis ~100 GB als GTT nutzbar) und
**llama.cpp mit Vulkan-Backend**. Diese Wahl ist eine Empfehlung, keine Vorgabe.

Modellfamilie: **Qwen4-35B-A3B** (MoE, A3B aktiv) als **reines Q8_0**.

| Rolle | Modell | Quant | ~Größe |
|---|---|---|---|
| Regelmodell | `bartowski/Qwen4-35B-A3B-GGUF` | Q8_0 | ~61 GB |
| Fallback | `OpenUncensored/Qwen4-35B-A3B-Uncensored-GGUF` | Q8_0 | ~62 GB |

**Warum reines Q8_0 und nicht UD-/K_XL-Mischquants?** Auf dieser GPU (Vulkan) ist
reines Q8_0 in der Praxis **schneller** als die „Unsloth Dynamic"-Varianten
(UD-Q8_K_XL). Ein dritter Kandidat (`SC117/Qwen4-35B-A3B-abliterated-UD-GGUF`,
UD-Q8_K_XL) wurde getestet und wieder verworfen: langsamer bei vergleichbarer
Qualität. Prüfe vor dem Laden außerdem die Tensorarten im GGUF-Kopf — **BF16 rechnet
diese GPU nicht nativ** (`bf16: 0`); das betrifft z. B. den mmproj-Teil mancher
Repos (für reine Textauswertung unkritisch).

**Speicher.** Jedes dieser Modelle belegt grob 60 GB. Auf dem Referenzrechner läuft
darum **nur ein großes Modell gleichzeitig** — der Router lädt beim Umschalten das
andere nach und entlädt das vorige. Kleinere Quants (z. B. Q5/Q4) oder kleinere
Modelle brauchen entsprechend weniger und laufen auch auf bescheidenerer Hardware.

### Download der Referenzmodelle

Beide liegen als GGUF auf Hugging Face. Die folgenden Links sind auf die **geprüfte
Revision** festgenagelt (`/resolve/<commit>/…`), laden also genau den getesteten
Stand:

**Regelmodell — bartowski (Revision `beca70c…`):**
```
https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF/resolve/beca70cfdea28322e3ed11e224848936fb0ccfc6/Qwen4-35B-A3B-Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00002.gguf
https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF/resolve/beca70cfdea28322e3ed11e224848936fb0ccfc6/Qwen4-35B-A3B-Q8_0/Qwen4-35B-A3B-Q8_0-00002-of-00002.gguf
```

**Fallback — OpenUncensored, abliteriert (Revision `81a0b3d…`):**
```
https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored-GGUF/resolve/81a0b3d826fcfb27cdc3a04ee91df94218a451d7/Qwen4-35B-A3B-Uncensored-Q8_0.gguf
```

Nach dem Download die Integrität prüfen (SHA-256 der Repos bei Bedarf vom
Herausgeber übernehmen):
```sh
sha256sum <datei>
```

Starte dann einen llama.cpp-Server (oder ein anderes OpenAI-kompatibles Backend)
auf diese Datei und trage Host/Port in `[llm]` ein.

---

## 4. Andere Endpoints / andere Modelle

SecSuite ist nicht an llama.cpp gebunden. Jedes OpenAI-kompatible Endpoint geht,
z. B.:

- **llama.cpp** (`llama-server`) — die Referenz.
- **Ollama** (`/v1`-kompatibel), **LM Studio**, **vLLM**, **text-generation-webui**.
- Ein **entferntes** OpenAI-kompatibles Endpoint.

Trage einfach dessen `host`/`port` und den jeweiligen `profile`-/Modellnamen in
`[llm]` ein. Für Auswertung von Sicherheits-Tool-Ausgaben empfiehlt sich ein Modell,
das solche Inhalte nicht reflexhaft ablehnt — sonst bleibt der Fallback leer.

> **Hinweis zur Nutzung.** SecSuite ist für **autorisierte** Sicherheitsprüfungen
> gedacht. Das gilt auch für die Modellauswahl: Ein abliteriertes Modell ändert
> nichts an deiner Verantwortung, nur Ziele zu prüfen, für die du eine Erlaubnis hast.
