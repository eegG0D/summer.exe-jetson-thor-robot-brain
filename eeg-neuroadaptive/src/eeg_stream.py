#!/usr/bin/env python3
"""EEG acquisition + feature extraction via BrainFlow.

Streams raw EEG from an OpenBCI / Muse / Emotiv board, filters it, and computes
per-channel band-power features. Those features feed both the state estimator
(neuroadaptive.py) and the word decoder (eeg_to_words.py).

Setup:
    pip3 install brainflow numpy
    OpenBCI Cyton:  serial dongle -> note /dev/ttyUSB*  (board id 0)
    Muse (BLE):     pass the MAC address as the port    (board id 22, MUSE_2)

Run standalone to print live band powers + an eyes-closed alpha check:
    python3 eeg_stream.py --board 0 --port /dev/ttyUSB0
"""
import argparse
import time

import numpy as np

try:
    from brainflow.board_shim import BoardShim, BrainFlowInputParams
    from brainflow.data_filter import (
        DataFilter, FilterTypes, NoiseTypes, WindowOperations,
    )
except ImportError as e:  # pragma: no cover - hardware/dep dependent
    raise SystemExit("Missing dep. `pip3 install brainflow numpy`.") from e

BANDS = {
    "delta": (0.5, 4.0),
    "theta": (4.0, 8.0),
    "alpha": (8.0, 13.0),
    "beta": (13.0, 30.0),
    "gamma": (30.0, 45.0),
}


class EEGStream:
    def __init__(self, board_id=0, serial_port="/dev/ttyUSB0",
                 mains_hz=NoiseTypes.SIXTY.value):
        self.board_id = board_id
        params = BrainFlowInputParams()
        params.serial_port = serial_port  # for BLE boards, put the MAC here
        self.board = BoardShim(board_id, params)
        self.fs = BoardShim.get_sampling_rate(board_id)
        self.eeg_channels = BoardShim.get_eeg_channels(board_id)
        self.mains_hz = mains_hz
        self._started = False

    def start(self):
        self.board.prepare_session()
        self.board.start_stream()
        self._started = True
        time.sleep(2.0)  # let the buffer fill

    def stop(self):
        if self._started:
            self.board.stop_stream()
            self.board.release_session()
            self._started = False

    # ------------------------------------------------------------------ #
    def _filter(self, sig):
        DataFilter.remove_environmental_noise(sig, self.fs, self.mains_hz)
        DataFilter.perform_bandpass(
            sig, self.fs, 1.0, 45.0, 4, FilterTypes.BUTTERWORTH.value, 0)
        return sig

    def get_window(self, seconds=1.0):
        """Return filtered EEG as (n_channels, n_samples)."""
        n = int(self.fs * seconds)
        data = self.board.get_current_board_data(n)
        out = []
        for ch in self.eeg_channels:
            sig = np.ascontiguousarray(data[ch], dtype=np.float64)
            if len(sig) >= n:
                out.append(self._filter(sig.copy()))
        return np.array(out) if out else np.empty((0, n))

    def band_powers(self, seconds=1.0):
        """Mean band power per band, averaged across channels.

        Returns dict {band: power}. Also usable per-channel if you adapt it.
        """
        win = self.get_window(seconds)
        if win.size == 0:
            return {b: 0.0 for b in BANDS}
        nfft = DataFilter.get_nearest_power_of_two(self.fs)
        acc = {b: [] for b in BANDS}
        for ch_sig in win:
            if len(ch_sig) < nfft:
                continue
            psd = DataFilter.get_psd_welch(
                ch_sig, nfft, nfft // 2, self.fs,
                WindowOperations.HANNING.value)
            for b, (lo, hi) in BANDS.items():
                acc[b].append(DataFilter.get_band_power(psd, lo, hi))
        return {b: float(np.mean(v)) if v else 0.0 for b, v in acc.items()}

    def feature_vector(self, seconds=1.0):
        """Normalized band-power feature vector (sums to 1). The CSV/word
        decoder and the state estimator both consume this."""
        bp = self.band_powers(seconds)
        vals = np.array([bp[b] for b in BANDS], dtype=float)
        total = vals.sum()
        if total <= 0:
            return np.zeros_like(vals), bp
        return vals / total, bp

    def signal_quality_ok(self, seconds=1.0, max_amp_uv=150.0):
        """Crude quality gate: reject windows dominated by large artifacts
        (electrodes off / blinks / motion). Returns True if usable."""
        win = self.get_window(seconds)
        if win.size == 0:
            return False
        # If most channels are railing or flat, signal is bad.
        amps = np.percentile(np.abs(win), 95, axis=1)
        if np.median(amps) > max_amp_uv:   # too big -> artifact
            return False
        if np.median(amps) < 0.1:          # too flat -> disconnected
            return False
        return True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, default=0, help="BrainFlow board id")
    ap.add_argument("--port", default="/dev/ttyUSB0", help="serial port or MAC")
    args = ap.parse_args()

    eeg = EEGStream(args.board, args.port)
    eeg.start()
    print("Streaming. Try closing your eyes for ~10 s and watch alpha rise.")
    try:
        while True:
            ok = eeg.signal_quality_ok()
            bp = eeg.band_powers()
            tag = "OK " if ok else "BAD"
            print(f"[{tag}] " + "  ".join(f"{b}={bp[b]:.2f}" for b in BANDS))
            time.sleep(0.5)
    except KeyboardInterrupt:
        eeg.stop()
        print("\nStopped.")
