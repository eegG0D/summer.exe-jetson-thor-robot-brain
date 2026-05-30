#!/usr/bin/env python3
"""EEG -> English words via a CSV dictionary.

Implements the requested CSV-mapping translator, in BOTH modes:

  * "exact"   : exact-match a quantized feature key to a word. Honest note:
                this only matches if features quantize to an identical key,
                which is rare for distinct trials -- see guide 03. Useful only
                for very coarse, very distinct states.
  * "nearest" : nearest-neighbor (kNN) match of the feature vector to the
                closest dictionary entry, with a confidence threshold. This is
                the realistic way to get a small, per-user-trained vocabulary.

A confidence threshold + an "unsure" fallback are built in: the decoder returns
(None, conf) when it isn't sure, so the robot never acts on a guess.

CSV format (see eeg_word_map.csv):
    word,f0,f1,f2,f3,f4        # f* = normalized band-power features
    yes,0.81,0.12,0.40,0.22,0.55
    ...

Run standalone:
    python3 eeg_to_words.py --csv eeg_word_map.csv --demo
    python3 eeg_to_words.py --csv eeg_word_map.csv --board 0 --port /dev/ttyUSB0
    python3 eeg_to_words.py --csv out.csv --calibrate yes,no,stop --board 0 ...
"""
import argparse
import csv
import os

import numpy as np


class EEGWordDecoder:
    def __init__(self, csv_path, mode="nearest", quantize_bins=4,
                 confidence_threshold=0.6):
        self.csv_path = csv_path
        self.mode = mode
        self.quantize_bins = quantize_bins
        self.confidence_threshold = confidence_threshold
        self.words = []          # parallel arrays
        self.vectors = []        # list of np.ndarray
        self.exact_table = {}    # quantized-key -> word (exact mode)
        if os.path.exists(csv_path):
            self.load()

    # ------------------------------------------------------------------ #
    def load(self):
        self.words, self.vectors, self.exact_table = [], [], {}
        with open(self.csv_path, newline="") as f:
            reader = csv.reader(row for row in f if not row.startswith("#"))
            header = next(reader, None)  # word,f0,f1,...
            for row in reader:
                if not row:
                    continue
                word = row[0].strip()
                vec = np.array([float(x) for x in row[1:]], dtype=float)
                self.words.append(word)
                self.vectors.append(vec)
                self.exact_table[self._key(vec)] = word
        self.vectors = np.array(self.vectors) if self.vectors else np.empty((0, 0))

    def _key(self, vec):
        """Quantize a feature vector to a hashable coarse key (exact mode)."""
        binned = np.floor(np.clip(vec, 0, 1) * self.quantize_bins)
        return tuple(int(x) for x in binned)

    # ------------------------------------------------------------------ #
    def decode(self, feature_vector):
        """Return (word_or_None, confidence) for one feature vector."""
        vec = np.asarray(feature_vector, dtype=float)
        if len(self.words) == 0:
            return None, 0.0

        if self.mode == "exact":
            word = self.exact_table.get(self._key(vec))
            # "confidence" here is binary: matched or not.
            return (word, 1.0) if word else (None, 0.0)

        # nearest-neighbor (cosine similarity -> confidence in [0,1])
        sims = self._cosine_sims(vec)
        best = int(np.argmax(sims))
        conf = float(sims[best])
        # margin over the runner-up improves robustness
        if conf < self.confidence_threshold:
            return None, conf
        return self.words[best], conf

    def _cosine_sims(self, vec):
        v = vec / (np.linalg.norm(vec) + 1e-9)
        mat = self.vectors / (np.linalg.norm(self.vectors, axis=1, keepdims=True)
                              + 1e-9)
        return mat @ v  # in [-1,1]; close to 1 = similar

    # ------------------------------------------------------------------ #
    def add_example(self, word, feature_vector):
        """Append a labeled training example to the in-memory dictionary."""
        vec = np.asarray(feature_vector, dtype=float)
        self.words.append(word)
        self.vectors = (np.vstack([self.vectors, vec])
                        if self.vectors.size else vec[None, :])
        self.exact_table[self._key(vec)] = word

    def save(self):
        n = self.vectors.shape[1] if self.vectors.size else 0
        with open(self.csv_path, "w", newline="") as f:
            f.write(f"# mode: features ; match: {self.mode} ; "
                    f"quantize_bins: {self.quantize_bins}\n")
            w = csv.writer(f)
            w.writerow(["word"] + [f"f{i}" for i in range(n)])
            for word, vec in zip(self.words, self.vectors):
                w.writerow([word] + [f"{x:.4f}" for x in vec])


def record_calibration(words, eeg, decoder, reps=10, secs=2.0):
    """Guide the user through imagining each word; store feature examples.

    `eeg` is an EEGStream (eeg_stream.py). For each word, prompt, capture
    `reps` windows of `secs`, extract features, and add them to the decoder.
    """
    import time
    for word in words:
        input(f"\nGet ready to think '{word}'. Press Enter, then focus on it...")
        for r in range(reps):
            print(f"  '{word}' rep {r+1}/{reps} -- now")
            time.sleep(secs)
            if not eeg.signal_quality_ok():
                print("  (poor signal, skipping rep)")
                continue
            fv, _ = eeg.feature_vector(secs)
            decoder.add_example(word, fv)
    decoder.save()
    print(f"\nSaved {len(decoder.words)} examples to {decoder.csv_path}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="eeg_word_map.csv")
    ap.add_argument("--mode", choices=["exact", "nearest"], default="nearest")
    ap.add_argument("--demo", action="store_true",
                    help="decode synthetic vectors (no hardware)")
    ap.add_argument("--calibrate", default="",
                    help="comma-separated words to record (needs hardware)")
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--port", default="/dev/ttyUSB0")
    args = ap.parse_args()

    dec = EEGWordDecoder(args.csv, mode=args.mode)

    if args.demo:
        if not dec.words:
            raise SystemExit("CSV empty -- run with --calibrate or use the "
                             "shipped eeg_word_map.csv")
        print(f"Loaded {len(dec.words)} entries. Decoding noisy versions:")
        rng = np.random.default_rng(0)
        for word, vec in zip(dec.words, dec.vectors):
            noisy = np.clip(vec + rng.normal(0, 0.05, vec.shape), 0, 1)
            out, conf = dec.decode(noisy)
            print(f"  true='{word}' -> decoded='{out}' (conf {conf:.2f})")
        raise SystemExit(0)

    # hardware paths
    from eeg_stream import EEGStream
    eeg = EEGStream(args.board, args.port)
    eeg.start()
    try:
        if args.calibrate:
            record_calibration(args.calibrate.split(","), eeg, dec)
        else:
            import time
            print("Decoding live. Ctrl+C to quit.")
            while True:
                if eeg.signal_quality_ok():
                    fv, _ = eeg.feature_vector()
                    word, conf = dec.decode(fv)
                    print(f"  -> {word or '(unsure)'}  (conf {conf:.2f})")
                else:
                    print("  -> (signal poor; no decode)")
                time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        eeg.stop()
