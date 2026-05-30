# 03 — EEG → English Words via a CSV Dictionary

This is the feature you asked for: a **CSV mapping file** that translates EEG
into English words by **exact-matching** the EEG to a word. We'll build exactly
that, then be honest about why literal exact-matching can't work on raw EEG, and
finally show the realistic version that *does* work for a small trained vocabulary.

---

## The design you asked for

A dictionary file, `eeg_word_map.csv`, mapping an EEG "key" to an English word:

```csv
eeg_key,word
... ,yes
... ,no
... ,hello
... ,stop
```

At runtime: read the EEG, look it up in the dictionary, return the matched word.

```
EEG sample ──▶ make key ──▶ exact lookup in CSV ──▶ English word
```

That's the literal pipeline, implemented in
[src/eeg_to_words.py](src/eeg_to_words.py). But what goes in `eeg_key`, and will
it match? That's where it gets important.

---

## ⚠ Why exact-matching *raw* EEG fails

If `eeg_key` is the raw EEG samples (the voltages themselves), the lookup will
**essentially never match**, for fundamental reasons:

1. **Raw EEG is continuous floating-point** — values like `12.4471 μV`. The odds
   of two recordings producing bit-identical arrays are zero.
2. **It never repeats.** Think "yes" twice and the raw signals look totally
   different — different noise, electrode drift, time of day, caffeine.
3. **It's mostly noise.** The brain signal is buried under blinks, muscle, mains
   hum, and spontaneous activity unrelated to the word.
4. **No 1:1 word code exists in scalp EEG.** Words aren't stored as a fixed
   electrical pattern you can read off the scalp. Spatial resolution is
   centimeters over billions of neurons.

So a CSV keyed on raw samples is a **teaching scaffold**, not a working decoder.
A demo that "matches" is matching pre-recorded data to itself, not reading new
thoughts.

---

## Making the CSV approach actually do *something*

You can keep the CSV-dictionary architecture and make it functional by changing
**what the key is** and **how you match** — from "exact raw" to "nearest learned
pattern." Three escalating levels:

### Level 1 — Quantized feature key + exact match (still weak)
Instead of raw voltages, key on **coarsely quantized band-power features** so
similar brain states produce the same key.

```
raw EEG ─▶ band powers ─▶ round to coarse bins ─▶ "key" ─▶ exact CSV lookup
```

This *can* exact-match because you've collapsed infinite raw values into a few
buckets. But coarse enough to match = too coarse to distinguish many words. It
works for 2–4 very different states (e.g., relaxed vs. concentrating), not a
vocabulary.

### Level 2 — Feature key + nearest-neighbor match (realistic small vocab)
Keep a CSV of **feature vectors → word**, but match by **closest distance**, not
equality. This is a k-nearest-neighbor classifier with the CSV as its training
set.

```
new EEG features ─▶ compare to every CSV row ─▶ pick the closest ─▶ that word
                    (Euclidean / cosine distance, with a confidence threshold)
```

This is genuinely usable for a **small, per-user-trained set** of mental commands
(think "left"/"right"/"select", or imagined syllables). You record labeled
examples → they become the CSV → new thoughts match the nearest. Our code
supports both exact and nearest-neighbor modes for this reason.

### Level 3 — Trained ML model (the real frontier)
Replace the CSV/kNN with a learned classifier (CSP + LDA for motor imagery;
deep nets for imagined speech). The "dictionary" becomes model weights. This is
what research labs use; current **imagined-speech** decoding from EEG manages
only small vocabularies with heavy per-user training and modest accuracy. (Large
vocabularies are being achieved with *implanted* electrodes, not scalp EEG — see
[05 — Futures](05-futures-and-advancements.md).)

---

## Building the dictionary (the calibration session)

For Levels 1–2, the CSV is **built per user**, not downloaded:

1. **Prompt** the user to think/imagine a target word (or perform a mental task)
   for a few seconds, many repetitions.
2. **Record + feature-extract** each repetition ([02](02-recording-raw-eeg.md)).
3. **Label** each feature vector with the target word.
4. **Save** rows `feature_vector..., word` to `eeg_word_map.csv`.
5. **Repeat** per word, ideally balanced, with rest/baseline trials too.

EEG is **non-stationary** — the mapping drifts between sessions and especially
between people. Expect to recalibrate; a dictionary trained on user A won't work
on user B, and may not work on user A tomorrow without adaptation.

See [src/eeg_to_words.py](src/eeg_to_words.py) `record_calibration()` for a
working calibration recorder, and the sample
[src/eeg_word_map.csv](src/eeg_word_map.csv) for the format.

---

## The CSV format we use

```csv
# mode: features  (raw|features) ; match: nearest (exact|nearest)
word,f0,f1,f2,f3,f4,f5,f6,f7
yes,0.81,0.12,0.40,0.22,0.55,0.31,0.18,0.09
no,0.10,0.77,0.33,0.61,0.20,0.48,0.51,0.40
hello,0.44,0.39,0.71,0.30,0.66,0.12,0.28,0.59
stop,0.05,0.90,0.10,0.85,0.08,0.70,0.77,0.66
```

- `word` — the English output.
- `f0..fN` — the feature vector (band powers per channel, normalized). Replace
  with your channel/band layout.
- Header comments record the **mode** (raw vs. features) and **match** strategy.

---

## Honest accuracy expectations

| Setup | Realistic outcome |
|-------|-------------------|
| Exact-match on raw EEG | ~0% on new data (matches only re-played recordings) |
| Quantized features, exact-match, 2–3 distinct states | usable for coarse control |
| Feature + nearest-neighbor, small per-user vocab | works, modest accuracy, needs calibration + a confidence threshold + "unknown" fallback |
| Trained deep model, imagined speech, scalp EEG | research-grade, small vocab, not a dictionary |

**Always include a confidence threshold and an "unsure" outcome.** A
neuroadaptive robot must never confidently act on a hallucinated word. When
confidence is low, the robot should ask or fall back to its other inputs (voice,
vision) — never guess.

---

## Recommended use in the robot

Given the above, the productive pattern is:
- Use **state monitoring** ([04](04-neuroadaptive-robot.md)) — real and reliable —
  to drive most adaptation.
- Use the **CSV word decoder** for a **small set of trained mental commands** as
  an *additional* input channel (e.g., a hands-free "yes/no/stop"), always gated
  by confidence and confirmed via another modality for anything important.

Next: [04 — The Neuroadaptive Robot](04-neuroadaptive-robot.md).
