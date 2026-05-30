# 02 — Hearing: ReSpeaker Mic Array v2.0

**Part:** Seeed Studio ReSpeaker Mic Array v2.0 · 4 mics · XMOS XVF‑3000 DSP · ~US$70
**Adds:** far‑field voice capture, hardware beamforming, acoustic echo cancellation (AEC), noise suppression, and **direction‑of‑arrival (DOA)** — the robot can hear you across a room and know *where* your voice came from.

---

## What it is and why it

The base brain used a plain USB mic with a software echo‑gate ([base guide 05](../jetson-thor-robot-brain/05-stt-voice-input.md)). That works on a desk; it falls apart on a moving robot in a real room. The ReSpeaker fixes this in **hardware**.

At its core is the **XMOS XVF‑3000**, a dedicated voice DSP that runs, in real time, before audio ever reaches the Thor:

- **Beamforming** — combines the 4 mics to focus on the speaker and reject off‑axis noise.
- **Acoustic Echo Cancellation (AEC)** — subtracts the robot's own TTS output from the mic signal, so it doesn't transcribe itself. This is the big one: it lets the robot **listen while it talks** (barge‑in), which the software gate couldn't do well.
- **Noise suppression & de‑reverb** — cleaner audio = far better STT accuracy.
- **DOA** — reports the angle the voice came from (0–359°), so the brain can turn toward whoever's speaking.

Net effect: dramatically better wake‑word and STT reliability, plus a new sense (sound direction) the brain can act on.

---

## Connection & power

- **Interface:** USB. Appears as a standard **USB audio device** (UAC) — no kernel driver needed for audio. It also exposes a USB control interface for tuning DSP parameters and reading DOA.
- Plug into any Thor USB port. It's bus‑powered.
- For AEC to work, the **speaker output must be known to the array.** Two options:
  - Use the ReSpeaker's own 3.5 mm output for the speaker (cleanest AEC reference), or
  - Route the loopback per Seeed's AEC setup so the DSP has the playback reference signal.
- Mount the array flat and unobstructed (mics face up/out); don't bury it inside the chassis.

```bash
arecord -l                 # ReSpeaker shows as a capture device (note card #)
aplay -l                   # its output also appears if you use its jack
lsusb | grep -i xmos       # or "SEEED" / "ReSpeaker"
```

---

## Capturing audio

Because it's a UAC device, recording is standard ALSA. Use it as the input in `robot_ears.py` ([base guide 05](../jetson-thor-robot-brain/05-stt-voice-input.md)) — the DSP has *already* cleaned the audio, so you can often relax or remove the software echo‑gate.

```bash
# record the processed (beamformed, AEC'd) channel
arecord -D plughw:CARD=ArrayUAC10,DEV=0 -f S16_LE -r 16000 -c 1 /tmp/voice.wav
```

In `robot_ears.py`, point `sounddevice` at the ReSpeaker by device index/name; keep the 16 kHz mono pipeline Whisper expects. With hardware AEC working, you can let the robot keep listening during speech (true barge‑in) instead of muting the mic.

> The array exposes multiple channels (raw mics + processed). For STT you want the **processed/beamformed** channel. Check `arecord --dump-hw-params` and Seeed's firmware docs for the channel map.

---

## Reading direction‑of‑arrival (DOA) and tuning the DSP

Seeed provides a Python tool (`usb_4_mic_array` / the `tuning` module) to read DOA and set DSP parameters over the USB control interface.

```bash
git clone https://github.com/respeaker/usb_4_mic_array
pip3 install pyusb
```

`respeaker_doa.py`:

```python
"""Read direction-of-arrival and voice activity from the ReSpeaker DSP."""
import usb.core, usb.util
from tuning import Tuning            # from the usb_4_mic_array repo

dev = usb.core.find(idVendor=0x2886, idProduct=0x0018)   # ReSpeaker v2
mic = Tuning(dev)

def direction() -> int:
    """Angle (0-359°) the most recent voice came from."""
    return mic.direction

def voice_detected() -> bool:
    return bool(mic.is_voice())

# tweak DSP, e.g. AEC on, aggressive noise suppression:
# mic.write("AGCONOFF", 1); mic.write("STATNOISEONOFF", 1)
```

> USB control access may need a udev rule or `sudo`. Add a rule for vendor `2886` so the service can read it without root.

---

## Wiring it into the brain

**Better ears (drop‑in):** use the ReSpeaker as the STT input. Cleaner audio → higher transcription accuracy → the brain mishears less. No orchestrator change beyond the device selection.

**New sense — "turn toward the speaker":** expose DOA as a tool and/or prompt context so the brain can orient to whoever's talking. Combine with a pan servo ([03 — Limbs](03-limbs-servos.md)) or the mobile base to physically face the person.

```python
# robot_actions.py
from respeaker_doa import direction

def face_speaker():
    """Turn to face the person who last spoke."""
    angle = direction()                     # 0-359°, 0 = front
    rel = angle if angle <= 180 else angle - 360   # -> [-180, 180]
    return turn(rel)                        # reuse the turn() action

ACTIONS["face_speaker"] = face_speaker
TOOLS.append({"type": "function", "function": {
    "name": "face_speaker",
    "description": "Turn the robot to face whoever just spoke.",
    "parameters": {"type": "object", "properties": {}}}})
```

You can also inject `[audio] voice from {angle}°` into the prompt so the model knows the speaker's direction without being asked.

**Barge‑in (advanced):** with hardware AEC, keep STT running during TTS. If `voice_detected()` fires while speaking, stop the TTS queue so the user can interrupt — a big naturalness win.

---

## Wake word

Far‑field capture makes a wake word ("Hey robot") practical so the brain isn't transcribing every sound. Run a lightweight detector (`openWakeWord`, Picovoice Porcupine) on the ReSpeaker's clean channel; trigger `listen()` only after the wake word. The array's noise suppression makes wake‑word detection far more reliable than a bare mic.

---

## Gotchas

- **AEC needs the playback reference.** If you route the speaker through a totally separate path the DSP can't see, echo cancellation won't engage — wire the speaker per Seeed's AEC instructions.
- **Pick the right channel** (processed, not raw) for STT.
- **Firmware variants:** the array can be flashed with 1‑/6‑channel firmware. The default UAC firmware is what you want for plug‑and‑play.
- **USB control permissions:** DOA/tuning needs a udev rule for non‑root access.
- **Sample rate:** keep the STT path at 16 kHz mono to match Whisper and the DSP's voice band.

Next: [03 — Limbs (servos)](03-limbs-servos.md).
