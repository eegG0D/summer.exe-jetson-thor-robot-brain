# 11 — Latency Tuning

"Live thinking at very high speed" is an engineering target, not a vibe. This guide is the playbook for hitting it and the tools to measure whether you did.

---

## What to optimize: time‑to‑first‑word

The human notices the gap **before the robot starts talking**, not the total length of the reply. So optimize **time‑to‑first‑word**, broken into:

```
speech-end ──▶ transcript ──▶ first LLM token ──▶ first sentence ──▶ first audio
   (STT)          (TTFT)            (chunking)         (TTS start)
```

Total perceived gap target: **< ~700 ms**. Everything below chips away at one of these stages.

---

## The levers, in order of impact

### 1. Model size & quantization (biggest)
- Drop 8B → 3B if quality allows; first‑token time falls sharply.
- Use **FP8** (great on Thor) or **FP4/INT4** for max speed.
- Smaller model = less to compute per token = faster TTFT *and* higher tokens/sec.

### 2. Stream + chunk by sentence (free, mandatory)
- Never wait for the full answer. Speak sentence 1 while sentences 2+ generate.
- This alone turns a 3‑second reply into a ~0.5‑second perceived start. Already built into the orchestrator ([06](06-orchestrator.md)).

### 3. TensorRT‑LLM over vLLM
- Compiled, hardware‑specific engine → lower TTFT and higher throughput at equal quality. See [03](03-tensorrt-llm.md). Do this after the pipeline works.

### 4. Keep replies short
- `max_tokens=300` and a system prompt that says "a few short sentences." Short replies finish faster and feel more natural spoken. Long monologues are the enemy of "live."

### 5. Power & thermals
- `nvpmodel -m 0` + `jetson_clocks` (locked on boot, [09](09-deployment.md)).
- Watch `jtop` for thermal throttling — if clocks drop under load, fix cooling. A throttled Thor is a slow Thor.

### 6. Warm the model
- First inference after load is slowest. Send a 1‑token warm‑up request at startup ([09](09-deployment.md)) so the first *real* query is fast.

### 7. STT model size
- `tiny.en`/`base.en` transcribe fastest; `small.en` is the balanced default. `beam_size=1` (greedy) is fastest decoding. Tune end‑of‑utterance `SILENCE_MS` down (e.g., 500 ms) so the robot reacts sooner — too low and it cuts you off.

### 8. TTS choice & quality tier
- Piper `medium` is the balance; `low` is faster. Riva streaming smooths per‑sentence startup. Match `aplay` sample rate to the voice to avoid resampling.

### 9. KV cache & context
- Shorter `--max-model-len` and trimmed conversation history mean less attention work per token → faster. Trim history (see [06](06-orchestrator.md)).

---

## Measuring

### Time‑to‑first‑token (LLM)

```bash
python3 - <<'PY'
import time, os
from openai import OpenAI
c = OpenAI(base_url=os.environ["ROBOT_LLM_URL"], api_key=os.environ["ROBOT_LLM_KEY"])
t0 = time.perf_counter()
for ch in c.chat.completions.create(model="robot-llm", stream=True,
        messages=[{"role":"user","content":"Say hello in one short sentence."}]):
    if ch.choices[0].delta.content:
        print(f"TTFT: {(time.perf_counter()-t0)*1000:.0f} ms"); break
PY
```

### End‑to‑end perceived gap
Instrument the orchestrator: timestamp when the transcript is ready and when the first `speak()` actually starts audio. Log the delta.

```python
import time
t_input = time.perf_counter()
# ... after first speak() call enqueues and worker sets speaking ...
print(f"input->first-audio: {(time.perf_counter()-t_input)*1000:.0f} ms")
```

### Throughput & GPU
- Watch tokens/sec in the server logs.
- `jtop` for GPU%, memory, temperature, power during a live session.

---

## Reference targets (7–8B FP8, Thor at MAXN)

| Metric | Good | Great |
|--------|------|-------|
| LLM TTFT | < 300 ms | < 150 ms |
| Tokens/sec | > 40 | > 80 |
| STT (utterance) | < 300 ms | < 150 ms |
| First sentence → audio | < 150 ms | < 80 ms |
| **Perceived gap** | **< 700 ms** | **< 400 ms** |

If you're above "good," walk the levers top‑down: model size → streaming (verify it's actually streaming) → engine → power/thermals → prompt length.

---

## Common latency mistakes

- **Not streaming** (waiting for the whole completion) — by far the most common. Verify `stream=True` and that you speak per sentence.
- **Huge `max_tokens`** letting the model ramble.
- **Cold model** — no warm‑up; first query feels broken.
- **Thermal throttling** — looks like random slowdowns; check `jtop`.
- **Dynamic power mode** — forgot `nvpmodel -m 0` / `jetson_clocks`.
- **Sample‑rate resampling** in the audio path adding delay/artifacts.
- **Oversized STT model** for a quiet room (`large` where `small.en` would do).

Next: [12 — Troubleshooting](12-troubleshooting.md).
