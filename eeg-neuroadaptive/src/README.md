# EEG Neuroadaptive — Source

Runnable modules for recording EEG, translating it to words via the CSV
dictionary, and feeding brain state to the robot brain.

| File | Purpose | Run standalone |
|------|---------|----------------|
| `eeg_stream.py` | Acquire + filter EEG, compute band-power features | live band powers + alpha check |
| `eeg_to_words.py` | CSV EEG→word decoder (exact + nearest modes) + calibration | `--demo` or live/calibrate |
| `neuroadaptive.py` | Brain-state indices → `[neuro]` context + TTS tweaks | live neuro-context |
| `eeg_word_map.csv` | Sample feature→word dictionary (replace with your own) | — |

Guides: [01](../01-eeg-hardware.md) · [02](../02-recording-raw-eeg.md) · [03](../03-eeg-to-words-csv.md) · [04](../04-neuroadaptive-robot.md) · [05](../05-futures-and-advancements.md). Ethics: [../reference/ethics-safety.md](../reference/ethics-safety.md).

---

## Install

```bash
pip3 install brainflow numpy scipy
```

`brainflow` covers NeuroSky MindWave, OpenBCI, Muse, Emotiv, etc. — pick the
right **board id** and **port/MAC** for your headset (see guide 01).

---

## Try it without hardware

```bash
python3 eeg_to_words.py --csv eeg_word_map.csv --demo
# loads the sample dictionary and decodes noisy copies via nearest-neighbor
```

## With a headset

```bash
# 1) confirm acquisition + signal quality (close your eyes -> alpha should rise)
python3 eeg_stream.py --board <ID> --port <PORT_OR_MAC>

# 2) record your own word dictionary (per user!)
python3 eeg_to_words.py --csv my_words.csv --calibrate yes,no,stop --board <ID> --port <PORT>

# 3) decode live
python3 eeg_to_words.py --csv my_words.csv --board <ID> --port <PORT>

# 4) watch brain-state context the robot will use
python3 neuroadaptive.py --board <ID> --port <PORT>
```

Board ids: NeuroSky MindWave = `BoardIds.NEUROSKY_BOARD` (2), OpenBCI Cyton =
`0`, Muse 2 = `22`. See `BrainFlow`'s board-id list.

---

## Integrate into the robot brain

In the base `robot_brain.py` ([brain guide 06](../../jetson-thor-robot-brain/06-orchestrator.md)):

```python
from neuroadaptive import NeuroState
neuro = NeuroState(board_id=2, port="/dev/rfcomm0", word_csv=None)  # MindWave
neuro.calibrate_baseline()            # ~60s rest at session start

def think_and_talk(user_text, history=None):
    history = history or [{"role": "system", "content": SYSTEM_PROMPT}]
    line = neuro.context_line()       # "" when signal is poor (fail safe)
    if line:
        history.append({"role": "system", "content": line})
    history.append({"role": "user", "content": user_text})
    ...                                # unchanged streaming + TTS
```

Optionally use `neuro.tts_params()` to slow/space speech when the user is
overloaded, and `neuro.decode_word()` for high-confidence mental commands
(always confirm via another modality — see guide 04).

---

## Honesty & safety reminders (baked into the code)

- **Exact-match on raw EEG ≈ 0% on new data.** `eeg_to_words.py` defaults to
  **nearest-neighbor** with a **confidence threshold** and an **"unsure"**
  return; `exact` mode is included only to demonstrate why it's too brittle.
- **Per-user, per-session calibration** is required (`record_calibration`,
  `calibrate_baseline`) — EEG is non-stationary.
- **Fail safe:** poor signal → empty context / no decode, so the robot behaves
  normally instead of acting on noise.
- **Consent, privacy, off-switch, no medical claims** — see
  [../reference/ethics-safety.md](../reference/ethics-safety.md). Neural data is
  extremely sensitive; process on-device and encrypt recordings.
