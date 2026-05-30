# EEG Neuroadaptive Robot

Give the [Jetson Thor robot brain](../jetson-thor-robot-brain/README.md) a sense
of the user's **brain state**: record raw EEG, monitor brain waves, translate
EEG into English words via a CSV mapping, and let the robot **adapt to the user**
in real time — slowing down when you're overloaded, re-explaining when you're
confused, matching its tone to your mood.

---

## ⚠ Read this before anything else: what is and isn't real

This module does two different things, and it's important not to confuse them:

| Layer | Status | Reality |
|-------|--------|---------|
| **Brain-state monitoring** (focus, relaxation, cognitive load, drowsiness, emotional valence) | **Real and works today** | Consumer/research EEG + standard signal processing reliably estimate these. This is where the robot's adaptation should come from. |
| **EEG → exact English words via a CSV lookup** | **Illustrative / does NOT work as literal exact-match** | Raw EEG is a noisy, continuous, never-repeating analog signal. Two thoughts of the same word produce *completely different* raw samples. A dictionary keyed on raw EEG values will essentially never match. |

We build the CSV word-mapping pipeline you asked for **and** explain precisely
why naive exact-matching fails, then show the realistic version (feature
extraction + machine-learning classification over a small trained vocabulary,
which is the actual frontier of "imagined speech" BCI research).

So: use the **state-monitoring** path to actually adapt the robot today. Treat
the **word-decoding** path as a teaching scaffold for where the field is going
(see [05 — Futures](05-futures-and-advancements.md)).

> **Neural data is among the most sensitive data that exists.** Do not build any
> of this without reading [reference/ethics-safety.md](reference/ethics-safety.md):
> informed consent, on-device processing, encryption, and the right to stop.

---

## The guides

| # | Guide | Covers |
|---|-------|--------|
| 01 | [EEG Hardware](01-eeg-hardware.md) | Headsets (OpenBCI, Muse, Emotiv), electrodes, what each can/can't do |
| 02 | [Recording Raw EEG](02-recording-raw-eeg.md) | Streaming, filtering, bands, artifacts, storage |
| 03 | [EEG → English Words (CSV)](03-eeg-to-words-csv.md) | The CSV dictionary, exact-match, why it fails, the realistic fix |
| 04 | [The Neuroadaptive Robot](04-neuroadaptive-robot.md) | Feeding brain state to the brain so it adapts to the user |
| 05 | [Futuristic Uses & Advancements](05-futures-and-advancements.md) | Where this goes: speech neuroprosthetics, shared autonomy, more |

**Budget starting point:** the **NeuroSky MindWave Mobile 2** is the lowest-price
EEG headset and the recommended first device — great for the state-monitoring
path, limited (single channel) for word decoding. Details in
[01 — EEG Hardware](01-eeg-hardware.md).

Reference & code:
- [reference/ethics-safety.md](reference/ethics-safety.md) — consent, privacy, neurorights
- [reference/eeg-glossary.md](reference/eeg-glossary.md) — EEG/BCI terms defined
- [src/](src/README.md) — runnable Python: acquisition, CSV translator, brain integration

---

## How it fits the robot brain

```
   EEG headset ──▶ acquisition ──▶ filtering ──▶ ┌─ brain-state estimator ─┐
                                                  │ focus/load/calm/valence │
                                                  └──────────┬─────────────┘
                                                             │ "[neuro] user is
                                                             │  overloaded, calm"
                                                             ▼
   speech ◀── TTS ◀── orchestrator ◀── LLM ◀── prompt context (adapt behavior)
                                         ▲
                                         └── (experimental) decoded word tokens
```

The brain state becomes **context injected into the LLM prompt** each turn — the
same pattern used for vision/sensors in the base guides — so the robot's *thinking
and speaking* adapt to how the user's brain is actually doing.

Start at [01 — EEG Hardware](01-eeg-hardware.md).
