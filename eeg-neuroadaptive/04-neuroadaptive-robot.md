# 04 — The Neuroadaptive Robot

This is the payoff: the robot **adapts to the user** based on their brain state.
We feed the EEG-derived state (and optionally decoded mental commands) into the
LLM as context each turn — the same prompt-injection pattern used for vision and
sensors in the base guides — so the robot's reasoning, pace, and tone respond to
how the user's brain is actually doing.

---

## What "adapt to the user" concretely means

| Detected state | Robot adaptation |
|----------------|------------------|
| **High cognitive load / overwhelmed** | Slow down, shorten sentences, one idea at a time, pause |
| **Confusion** (mismatch between expected and observed engagement) | Re-explain, give an example, check understanding |
| **Drowsiness** | Be more concise, suggest a break, raise energy/prosody |
| **Relaxed / calm** | Conversational, can go deeper, gentler tone |
| **Focused / engaged** | Keep momentum, don't interrupt, provide more detail |
| **Frustration / negative valence** | Acknowledge, simplify, offer help, change approach |

This is **affective / neuroadaptive computing**: the robot closes a loop on the
user's internal state, not just their words.

---

## The adaptive loop

```
EEG ─▶ features ─▶ state estimator ─┐
                                    │  state summary text
                                    ▼
                    ┌──────────────────────────────┐
   user speech ─────▶  prompt = system + [neuro] +  │──▶ LLM ──▶ adapted reply
                    │  conversation + user message  │      │
                    └──────────────────────────────┘      ▼
                                                      TTS (tone/pace tuned)
```

Each turn, a short natural-language **neuro-context line** is prepended so the
model can factor it in:

```
[neuro] user appears: cognitively overloaded, calm-leaning, attention dropping.
Adapt: slow down, keep it to one short idea, offer to pause.
```

---

## Integration with the brain

`neuroadaptive.py` ([src/neuroadaptive.py](src/neuroadaptive.py)) produces that
context string from the live EEG state and exposes it to the orchestrator.

In the base `robot_brain.py` ([brain guide 06](../jetson-thor-robot-brain/06-orchestrator.md)),
inject it before each LLM call:

```python
from neuroadaptive import NeuroState
neuro = NeuroState()        # starts EEG acquisition + state estimation

def think_and_talk(user_text, history=None):
    history = history or [{"role": "system", "content": SYSTEM_PROMPT}]
    # fresh brain-state context each turn:
    history.append({"role": "system", "content": neuro.context_line()})
    history.append({"role": "user", "content": user_text})
    ...                      # unchanged streaming + TTS
```

And strengthen the system prompt so the model knows how to use it:

```
You also receive [neuro] hints about the user's brain state from an EEG monitor.
Treat them as soft guidance about how to communicate — pace, length, tone — not
as commands or facts about the world. If a hint says the user is overloaded,
simplify and slow down. Never mention the EEG unless asked.
```

---

## Adapting the *voice*, not just the words

The brain state should also tune **TTS delivery**:
- Overloaded/drowsy → slower rate, clearer enunciation, more pauses.
- Calm → softer, slower.
- Engaged → normal/brisk.

Map state → Piper/Riva parameters (rate, pitch, volume) so *how* it speaks
matches the user, not only *what* it says. With Riva you have finer prosody
control; with Piper, adjust rate and insert pauses between sentences.

---

## Optional: decoded mental commands as an input

If you trained the small-vocabulary decoder ([03](03-eeg-to-words-csv.md)), feed
**high-confidence** decoded words in as an additional, clearly-labeled input —
never silently merged with speech:

```python
word, conf = neuro.decode_word()
if word and conf > THRESHOLD:
    history.append({"role": "system",
                    "content": f"[neuro-command] user may have mentally "
                               f"signaled: '{word}' (confidence {conf:.2f}). "
                               f"Confirm before acting on anything important."})
```

For any consequential action, the robot should **confirm via another modality**
(ask aloud, or require a voice/vision confirmation) — see the safety note below.

---

## Calibration & baselines (don't skip)

Brain-state indices are **relative**. "High beta" only means something against
*this user's* baseline.

1. **Baseline capture** at session start: ~60 s of rest (eyes open, then closed)
   to set per-user reference levels.
2. **Normalize** live indices against that baseline.
3. **Smooth** outputs (exponential moving average) so the robot adapts to trends,
   not momentary blips.
4. **Recalibrate** per session and if the headset shifts.

`NeuroState` handles baseline + smoothing; call `calibrate_baseline()` once at
startup.

---

## Safety, honesty, and failure modes

- **State estimates are probabilistic and noisy.** The robot should adapt
  *gently* and degrade gracefully — never make hard decisions ("you're confused,
  stopping") on a single noisy reading.
- **Never act consequentially on decoded words alone.** Confidence + confirmation,
  always ([03](03-eeg-to-words-csv.md)).
- **Be transparent.** The user should know EEG is being used, what for, and be
  able to turn it off instantly. The robot adapting to your brain without consent
  is a serious ethical breach — see [reference/ethics-safety.md](reference/ethics-safety.md).
- **Fail to "no adaptation," not to garbage.** If the signal is bad (electrodes
  off, high artifact), drop the `[neuro]` context entirely and behave normally
  rather than acting on noise. `context_line()` returns empty when signal quality
  is poor.

Next: [05 — Futuristic Uses & Advancements](05-futures-and-advancements.md).
