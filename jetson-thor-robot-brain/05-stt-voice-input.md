# 05 — Voice Input (Speech‑to‑Text)

This gives the robot ears: microphone audio → text the brain can think about. We use **faster‑whisper** (a fast CTranslate2 build of OpenAI's Whisper) on the GPU, gated by **voice activity detection (VAD)** so we transcribe only actual speech and know when the speaker has finished.

---

## Why VAD matters

Without VAD, you either transcribe constant silence (wasteful, error‑prone) or guess when to start/stop recording. VAD detects "is there speech right now?" frame by frame, so we can:

1. Wait until the user starts talking.
2. Capture until they go quiet for a set duration (end‑of‑utterance).
3. Hand exactly that audio to Whisper.

This keeps latency low and transcripts clean.

---

## Install

```bash
pip3 install faster-whisper sounddevice webrtcvad numpy
```

- `faster-whisper` — the STT model (GPU via CUDA).
- `sounddevice` — captures mic audio.
- `webrtcvad` — Google's WebRTC VAD; classifies 10/20/30 ms frames as speech/non‑speech.
- `numpy` — audio array handling.

---

## `robot_ears.py`

```python
#!/usr/bin/env python3
"""Mic -> VAD-gated capture -> faster-whisper transcription."""
import os
import queue

import numpy as np
import sounddevice as sd
import webrtcvad
from faster_whisper import WhisperModel

SAMPLE_RATE = 16000          # whisper and webrtcvad both expect 16 kHz
FRAME_MS    = 30             # webrtcvad accepts 10/20/30 ms frames
FRAME_LEN   = int(SAMPLE_RATE * FRAME_MS / 1000)
SILENCE_MS  = 700            # stop after this much trailing silence

# "small.en"/"base.en" are fast; "distil-large-v3" balances speed/quality.
MODEL_SIZE = os.environ.get("ROBOT_STT_MODEL", "small.en")
_model = WhisperModel(MODEL_SIZE, device="cuda", compute_type="float16")
_vad   = webrtcvad.Vad(2)    # aggressiveness 0-3 (higher = filters more noise)

def _record_utterance() -> np.ndarray:
    """Block until speech starts, then capture until trailing silence."""
    audio_q: "queue.Queue[bytes]" = queue.Queue()

    def cb(indata, frames, time, status):
        audio_q.put(bytes(indata))

    collected = bytearray()
    voiced_started = False
    silence_run = 0
    silence_limit = SILENCE_MS // FRAME_MS

    with sd.RawInputStream(samplerate=SAMPLE_RATE, blocksize=FRAME_LEN,
                           dtype="int16", channels=1, callback=cb):
        while True:
            frame = audio_q.get()
            is_speech = _vad.is_speech(frame, SAMPLE_RATE)

            if is_speech:
                voiced_started = True
                silence_run = 0
                collected.extend(frame)
            elif voiced_started:
                silence_run += 1
                collected.extend(frame)        # keep trailing audio for context
                if silence_run >= silence_limit:
                    break

    pcm = np.frombuffer(bytes(collected), dtype=np.int16)
    return pcm.astype(np.float32) / 32768.0    # whisper wants float32 in [-1, 1]

def listen() -> str:
    """Return the transcript of one spoken utterance."""
    audio = _record_utterance()
    segments, _ = _model.transcribe(audio, language="en", beam_size=1)
    return " ".join(s.text for s in segments).strip()

if __name__ == "__main__":
    print("Listening... (Ctrl+C to quit)")
    while True:
        print("You said:", listen())
```

Run it standalone to test:

```bash
python3 robot_ears.py
# speak a sentence, pause, and watch the transcript appear
```

### Model size guidance

| Model | Speed | Accuracy | Use |
|-------|-------|----------|-----|
| `tiny.en` / `base.en` | fastest | ok | very low latency, quiet rooms |
| `small.en` | fast | good | **recommended default** |
| `distil-large-v3` | medium | great | noisy environments, accents |

`beam_size=1` is greedy decoding — fastest. Raise it for accuracy at a latency cost.

---

## The echo problem (robot hears itself)

The mic will pick up the robot's own TTS, which Whisper will then transcribe — a feedback loop. Two fixes:

### Fix 1 — Mute the mic while speaking (simplest, do this first)

Share a flag between the TTS worker and the recorder. While the robot is speaking, ignore captured frames.

```python
# in a shared module, e.g. robot_state.py
import threading
speaking = threading.Event()
```

In the TTS worker ([06](06-orchestrator.md)): `speaking.set()` before playback, `speaking.clear()` after. In `_record_utterance`, skip frames while speaking:

```python
from robot_state import speaking
...
while True:
    frame = audio_q.get()
    if speaking.is_set():
        voiced_started = False   # discard; don't transcribe our own voice
        collected.clear()
        continue
    ...
```

### Fix 2 — Acoustic echo cancellation (better, more setup)

- **Software:** enable PipeWire/PulseAudio's `echo-cancel` module so the mic stream has the speaker signal subtracted.
- **Hardware:** use a mic array with built‑in AEC (e.g., ReSpeaker). Best results, especially if the robot needs to be interruptible (barge‑in) while talking.

Start with Fix 1; add Fix 2 if you want the robot to listen *while* it talks.

---

## Optional: wake word

To avoid transcribing every sound, gate on a wake word ("Hey robot") before opening the full capture. Lightweight options: `openWakeWord` or Picovoice Porcupine. The flow becomes: wake‑word detector (always on, cheap) → on trigger → `listen()` → brain.

---

## Optional: Riva ASR instead

If you're already running Riva for TTS, its ASR offers streaming, GPU‑accelerated transcription with the same client library. Swap `listen()` to call Riva's streaming recognize. faster‑whisper is simpler and fine for most robots.

---

## Checklist

- [ ] `robot_ears.py` transcribes your speech accurately
- [ ] End‑of‑utterance detection feels responsive (tune `SILENCE_MS`)
- [ ] Echo handled (mic muted while speaking, at minimum)
- [ ] Model size chosen for your latency/accuracy needs

Next: [06 — The Orchestrator](06-orchestrator.md) ties ears, brain, and mouth together.
