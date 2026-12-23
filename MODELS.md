<!-- Language / Sprache -->
**English** · [Deutsch](MODELS.de.md)

# AI models in SecSuite

SecSuite uses a local language model for two things: the **analysis** of tool output
in the GUI and — optionally — the **LLM agents** of ARTEX. The suite depends on **no
particular model**. It talks to any **OpenAI-compatible endpoint**; which model runs
behind it is your choice in the config.

---

## 1. How SecSuite reaches the model

SecSuite calls an OpenAI-compatible chat endpoint (`/v1/chat/completions`). Everything
model-specific lives in the `[llm]` section of your `config.toml`:

```toml
[llm]
host = "127.0.0.1"
port = 8090
default_model = "bartowski"

  [[llm.models]]
  key           = "bartowski"            # key in the GUI selector
  label         = "Qwen4 (clean)"        # display name in the dropdown
  profile       = "qwen4-bartowski"      # value in the request's "model" field
  artex_profile = "qwen4-bartowski (lokal)"  # optional: profile name in the ARTEX DB

  [[llm.models]]
  key           = "uncensored"
  label         = "Qwen4 (uncensored, fallback)"
  profile       = "qwen4-uncensored"
  artex_profile = "qwen4-uncensored (Fallback)"
```

- **`profile`** goes into the request's `model` field. For a simple endpoint that
  serves only one model, just enter that model's name.
- **`key`/`label`** control only the GUI selection.
- **`artex_profile`** is needed only if you use ARTEX (see below).

### Optional: also control a local router

If you run a local router that switches between several large models via the `model`
field (and keeps only one loaded at a time), SecSuite can additionally
**start/stop/preload** it. For that, `paths.ki_dir` points to a directory with an
executable `ki` script:

```toml
[paths]
ki_dir = "/path/to/your/router"   # contains an executable "ki"
```

If this is absent, that is perfectly fine: you start your endpoint yourself, and the
router buttons in the GUI simply report “no router configured” instead of crashing.

---

## 2. Which model? The two roles

SecSuite is designed for **two roles**, not for two particular models:

1. **Main model (clean original).** For normal analysis. A good, unmodified instruct
   model gives the best quality.
2. **Fallback (uncensored/abliterated).** Some models refuse security-tool output
   (exploits, password hashes, attack paths). The GUI therefore offers “retry with
   uncensored”. For this, use an abliterated model from the same family, so the switch
   stays quick.

Putting both roles on the **same** model is allowed — then the fallback effect goes
away. So you need at least one; two make sense.

---

## 3. Reference setup (development machine)

SecSuite was developed and tested on an **AMD Ryzen AI Max (“Strix Halo”)** with large,
shared memory (unified memory, up to ~100 GB usable as GTT) and **llama.cpp with the
Vulkan backend**. This choice is a recommendation, not a requirement.

Model family: **Qwen4-35B-A3B** (MoE, A3B active) as **pure Q8_0**.

| Role | Model | Quant | ~Size |
|---|---|---|---|
| Main model | `bartowski/Qwen4-35B-A3B-GGUF` | Q8_0 | ~61 GB |
| Fallback | `OpenUncensored/Qwen4-35B-A3B-Uncensored-GGUF` | Q8_0 | ~62 GB |

**Why pure Q8_0 and not UD-/K_XL mixed quants?** On this GPU (Vulkan), pure Q8_0 is in
practice **faster** than the “Unsloth Dynamic” variants (UD-Q8_K_XL). A third candidate
(`SC117/Qwen4-35B-A3B-abliterated-UD-GGUF`, UD-Q8_K_XL) was tested and dropped:
slower at comparable quality. Before loading, also check the tensor types in the GGUF
header — **this GPU does not compute BF16 natively** (`bf16: 0`); that affects, for
example, the mmproj part of some repos (irrelevant for pure text analysis).

**Memory.** Each of these models takes roughly 60 GB. On the reference machine,
therefore, **only one large model runs at a time** — on a switch the router loads the
other and unloads the previous one. Smaller quants (e.g. Q5/Q4) or smaller models need
correspondingly less and run on more modest hardware too.

### Downloading the reference models

Both are available as GGUF on Hugging Face. The following links are pinned to the
**verified revision** (`/resolve/<commit>/…`), so they load exactly the tested state:

**Main model — bartowski (revision `beca70c…`):**
```
https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF/resolve/beca70cfdea28322e3ed11e224848936fb0ccfc6/Qwen4-35B-A3B-Q8_0/Qwen4-35B-A3B-Q8_0-00001-of-00002.gguf
https://huggingface.co/bartowski/Qwen4-35B-A3B-GGUF/resolve/beca70cfdea28322e3ed11e224848936fb0ccfc6/Qwen4-35B-A3B-Q8_0/Qwen4-35B-A3B-Q8_0-00002-of-00002.gguf
```

**Fallback — OpenUncensored, abliterated (revision `81a0b3d…`):**
```
https://huggingface.co/OpenUncensored/Qwen4-35B-A3B-Uncensored-GGUF/resolve/81a0b3d826fcfb27cdc3a04ee91df94218a451d7/Qwen4-35B-A3B-Uncensored-Q8_0.gguf
```

After downloading, verify integrity (take the repos' SHA-256 from the publisher if
needed):
```sh
sha256sum <file>
```

Then start a llama.cpp server (or another OpenAI-compatible backend) on that file and
enter host/port in `[llm]`.

---

## 4. Other endpoints / other models

SecSuite is not tied to llama.cpp. Any OpenAI-compatible endpoint works, e.g.:

- **llama.cpp** (`llama-server`) — the reference.
- **Ollama** (`/v1`-compatible), **LM Studio**, **vLLM**, **text-generation-webui**.
- A **remote** OpenAI-compatible endpoint.

Just enter its `host`/`port` and the respective `profile`/model name in `[llm]`. For
analyzing security-tool output, a model that does not reflexively refuse such content
is advisable — otherwise the fallback stays empty.

> **Note on use.** SecSuite is meant for **authorized** security testing. That applies
> to the model choice too: an abliterated model changes nothing about your
> responsibility to test only targets you have permission for.
