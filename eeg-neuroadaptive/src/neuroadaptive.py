#!/usr/bin/env python3
"""Brain-state estimation + neuro-context for the robot brain.

Turns live EEG band powers into interpretable indices (focus, relaxation,
drowsiness, cognitive load), normalizes them against a per-user baseline, and
produces a short natural-language "[neuro]" line the LLM can use to adapt how
it talks. Optionally surfaces high-confidence decoded mental commands.

Fails safe: if signal quality is poor, context_line() returns "" so the robot
behaves normally instead of acting on noise.

Usage in robot_brain.py:
    from neuroadaptive import NeuroState
    neuro = NeuroState(board_id=0, port="/dev/ttyUSB0")
    neuro.calibrate_baseline()              # ~60s at session start
    ...
    history.append({"role": "system", "content": neuro.context_line()})

Run standalone to watch the live state + context line:
    python3 neuroadaptive.py --board 0 --port /dev/ttyUSB0
"""
import argparse
import time

import numpy as np

from eeg_stream import EEGStream


class NeuroState:
    def __init__(self, board_id=0, port="/dev/ttyUSB0", smoothing=0.3,
                 word_csv=None):
        self.eeg = EEGStream(board_id, port)
        self.eeg.start()
        self.smoothing = smoothing            # EMA factor (0..1), higher = snappier
        self._ema = None                      # smoothed index dict
        self._baseline = None                 # per-user reference indices
        self.decoder = None
        if word_csv:
            from eeg_to_words import EEGWordDecoder
            self.decoder = EEGWordDecoder(word_csv, mode="nearest")

    # ------------------------------------------------------------------ #
    def _raw_indices(self, bp):
        """Compute interpretable indices from band powers."""
        eps = 1e-9
        focus = bp["beta"] / (bp["alpha"] + bp["theta"] + eps)
        relax = bp["alpha"] / (bp["beta"] + eps)
        drowsy = (bp["theta"] + bp["delta"]) / (bp["beta"] + bp["alpha"] + eps)
        load = bp["theta"] / (bp["alpha"] + eps)   # frontal theta / alpha proxy
        return {"focus": focus, "relax": relax, "drowsy": drowsy, "load": load}

    def _update_ema(self, idx):
        if self._ema is None:
            self._ema = dict(idx)
        else:
            a = self.smoothing
            self._ema = {k: a * idx[k] + (1 - a) * self._ema[k] for k in idx}
        return self._ema

    def calibrate_baseline(self, seconds=60):
        """Capture a resting baseline so indices are relative to THIS user."""
        print(f"Calibrating baseline for {seconds}s -- relax, eyes open...")
        samples = []
        t_end = time.time() + seconds
        while time.time() < t_end:
            if self.eeg.signal_quality_ok():
                _, bp = self.eeg.feature_vector()
                samples.append(self._raw_indices(bp))
            time.sleep(0.5)
        if samples:
            self._baseline = {k: float(np.median([s[k] for s in samples]))
                              for k in samples[0]}
        print("Baseline:", self._baseline)
        return self._baseline

    def current(self):
        """Return smoothed, baseline-normalized indices, or None if bad signal."""
        if not self.eeg.signal_quality_ok():
            return None
        _, bp = self.eeg.feature_vector()
        idx = self._raw_indices(bp)
        idx = self._update_ema(idx)
        if self._baseline:
            idx = {k: idx[k] / (self._baseline[k] + 1e-9) for k in idx}  # ratios
        return idx

    # ------------------------------------------------------------------ #
    def _describe(self, idx):
        """Map normalized indices to words + an adaptation hint."""
        states, adapt = [], []
        if idx["load"] > 1.3:
            states.append("cognitively overloaded")
            adapt.append("slow down, one short idea at a time, offer to pause")
        if idx["drowsy"] > 1.3:
            states.append("drowsy")
            adapt.append("be concise, raise energy, suggest a break")
        if idx["focus"] > 1.2:
            states.append("focused")
            adapt.append("keep momentum, give a bit more detail")
        if idx["relax"] > 1.2:
            states.append("calm")
            adapt.append("conversational, gentle tone")
        if not states:
            states.append("neutral/engaged")
            adapt.append("normal pace")
        return states, adapt

    def context_line(self):
        """The "[neuro]" system line for the LLM. Empty string on poor signal
        (fail safe -> robot behaves normally)."""
        idx = self.current()
        if idx is None:
            return ""
        states, adapt = self._describe(idx)
        return (f"[neuro] user appears: {', '.join(states)}. "
                f"Adapt: {'; '.join(adapt)}.")

    def tts_params(self):
        """Suggested TTS delivery tweaks based on state (rate multiplier, gap_s)."""
        idx = self.current()
        if idx is None:
            return {"rate": 1.0, "gap_s": 0.0}
        if idx["load"] > 1.3 or idx["drowsy"] > 1.3:
            return {"rate": 0.9, "gap_s": 0.25}   # slower, more pauses
        if idx["focus"] > 1.2:
            return {"rate": 1.05, "gap_s": 0.0}
        return {"rate": 1.0, "gap_s": 0.1}

    def decode_word(self):
        """High-confidence mental command, if a decoder is configured."""
        if not self.decoder or not self.eeg.signal_quality_ok():
            return None, 0.0
        fv, _ = self.eeg.feature_vector()
        return self.decoder.decode(fv)

    def close(self):
        self.eeg.stop()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--port", default="/dev/ttyUSB0")
    ap.add_argument("--baseline", type=int, default=15)
    args = ap.parse_args()

    ns = NeuroState(args.board, args.port)
    ns.calibrate_baseline(args.baseline)
    print("Live neuro-context. Ctrl+C to quit.")
    try:
        while True:
            line = ns.context_line()
            print(line or "[neuro] (signal poor -> no adaptation)")
            time.sleep(1.0)
    except KeyboardInterrupt:
        ns.close()
        print("\nStopped.")
