# 04 — TTS Engine (Giving It a Voice)

Text‑to‑speech turns the model's words into audio out the speaker. Two strong local options on Jetson:

- **Piper** — lightweight, fast, CPU‑friendly, fully local. Best default to start.
- **NVIDIA Riva** — premium quality, GPU‑accelerated, true streaming synthesis. Heavier to deploy.

We wire up Piper here. The orchestrator's `speak()` function is the only thing that changes if you later switch to Riva.

---

## Option A — Piper (recommended start)

### Install

```bash
pip3 install piper-tts
```

### Get a voice

Voices are downloadable models. Browse names like `en_US-lessac-medium` (US English, medium quality). Higher quality = slightly slower.

```bash
python3 -m piper.download_voices en_US-lessac-medium
# other examples:
#   en_US-amy-medium      (different US voice)
#   en_GB-alan-medium     (British English)
```

### Test it

```bash
echo "Hello, I am your robot." | piper -m en_US-lessac-medium -f /tmp/out.wav
aplay /tmp/out.wav
```

### Stream straight to the speaker (low latency)

Instead of writing a WAV file, pipe raw audio directly into `aplay`. This is what the orchestrator does so playback starts the instant synthesis does:

```bash
echo "Streaming straight to the speaker." \
  | piper -m en_US-lessac-medium --output-raw \
  | aplay -r 22050 -f S16_LE -t raw -
```

- `--output-raw` makes Piper emit raw 16‑bit PCM on stdout.
- `aplay -r 22050 -f S16_LE` plays it at the voice's sample rate (most medium voices are 22050 Hz — check your voice's config JSON if audio sounds wrong/chipmunk).

### Choosing quality vs. speed

| Quality tier | Latency | Use when |
|--------------|---------|----------|
| `low` / `x-low` | fastest | you need minimal delay, voice quality secondary |
| `medium` | balanced | **default for a robot** |
| `high` | slowest | quality demos, when latency budget allows |

---

## Option B — NVIDIA Riva (premium, streaming)

Riva offers the most natural voices and **true streaming TTS** (audio is emitted as synthesis proceeds, so per‑sentence startup is smoother than Piper). It runs as its own GPU container and exposes a gRPC API.

### High‑level setup

1. Get the **Riva Quickstart** for embedded/Jetson from NVIDIA NGC.
2. Configure `config.sh` to enable TTS (and optionally ASR) and select voices.
3. Run `riva_init.sh` (downloads + optimizes models) then `riva_start.sh` (launches the server container).
4. Install the client: `pip3 install nvidia-riva-client`.

### Client sketch (streaming TTS)

```python
import riva.client

auth = riva.client.Auth(uri="localhost:50051")
tts  = riva.client.SpeechSynthesisService(auth)

responses = tts.synthesize_online(
    text="Hello, I am your robot.",
    voice_name="English-US.Female-1",
    sample_rate_hz=22050,
)
for resp in responses:          # audio arrives in chunks as it's synthesized
    play_raw(resp.audio)        # feed each chunk to your audio output
```

Use Riva when Piper's per‑sentence startup feels choppy or you want broadcast‑quality voice and have the VRAM budget. The integration point in the orchestrator is identical — only `speak()` changes.

---

## How TTS fits the live pipeline

The orchestrator never sends the whole LLM answer to TTS at once. Instead:

1. LLM streams tokens.
2. Orchestrator buffers them until a sentence completes (ends in `.`/`!`/`?`).
3. That sentence is queued to a **TTS worker thread**.
4. The worker synthesizes and plays it **in order**, while the LLM keeps generating.

This means the robot starts talking after the *first* sentence, not the last. The queue + worker design (so synthesis/playback never blocks token reception) is implemented in [06 — Orchestrator](06-orchestrator.md).

```
LLM tokens ──▶ [buffer] ──sentence──▶ [speech queue] ──▶ [TTS worker] ──▶ speaker
   (still streaming)                                   (plays in order)
```

---

## Audio output tips

- **Sample rate mismatch** is the #1 cause of distorted/chipmunk voice. Match `aplay -r` to the voice's actual rate (in the voice's `.onnx.json` config).
- **Underruns/crackle:** if audio stutters, the CPU may be starved — Piper is CPU‑bound. Confirm `nvpmodel -m 0`, or move to Riva (GPU).
- **Volume:** set with `amixer set Master 80%` or `alsamixer`.
- **Bluetooth speakers** add latency and can break the "live" feel — prefer a wired/USB speaker for robotics.

---

## Checklist

- [ ] Piper installed and a voice downloaded
- [ ] `echo ... | piper ... | aplay` plays clear, correctly‑pitched speech
- [ ] Sample rate confirmed (no chipmunk effect)
- [ ] (Optional) Riva running if you want premium streaming voice

Next: [05 — Voice Input (STT)](05-stt-voice-input.md).
