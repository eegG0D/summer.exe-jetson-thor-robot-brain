# 02 — Recording Raw EEG

This is the foundation: get a clean, continuous stream of raw EEG, filter it,
and turn it into the **frequency-band features** that everything downstream
(state monitoring and any word decoding) depends on.

---

## The signal

Raw EEG is a time series of voltages per channel, sampled at a fixed rate
(commonly 250 Hz for OpenBCI Cyton, 256 Hz for Muse). One second of 8-channel
data at 250 Hz is an 8×250 array of microvolt values.

```
channel 1: ─v─v──v─v─v────v──v─  (μV vs. time)
channel 2: ──v────v─v──v─v───v─
   ...
```

Crucially: **these values are continuous floats, dominated by noise, and never
repeat.** Remember this when we get to the CSV mapping in [03](03-eeg-to-words-csv.md)
— it's why exact-matching raw samples to words can't work, and why we extract
*features* instead.

---

## Acquisition with BrainFlow

BrainFlow gives one API across OpenBCI, Muse, Emotiv, etc. See
[src/eeg_stream.py](src/eeg_stream.py) for the full module; the essence:

```python
from brainflow.board_shim import BoardShim, BrainFlowInputParams, BoardIds

params = BrainFlowInputParams()
params.serial_port = "/dev/ttyUSB0"          # OpenBCI dongle (or MAC for Muse)
board = BoardShim(BoardIds.CYTON_BOARD, params)

board.prepare_session()
board.start_stream()
# ... later, pull the latest samples:
data = board.get_current_board_data(250)     # last ~1 s at 250 Hz
```

`data` is a 2D array: EEG channel rows + auxiliary rows (timestamps, etc.).
`BoardShim.get_eeg_channels(board_id)` tells you which rows are EEG.

---

## Filtering (turning noise into signal)

Raw EEG must be cleaned before use. Standard chain:

1. **Notch filter** at mains frequency (50 or 60 Hz) — kills power-line hum.
2. **Band-pass** ~1–45 Hz — removes slow drift and high-frequency muscle noise.
3. **Artifact handling** — reject or correct eye-blink/EMG epochs (amplitude
   threshold, ICA in more advanced setups).

BrainFlow ships DSP for this:

```python
from brainflow.data_filter import DataFilter, FilterTypes, NoiseTypes

for ch in eeg_channels:
    DataFilter.remove_environmental_noise(data[ch], fs, NoiseTypes.FIFTY.value)
    DataFilter.perform_bandpass(data[ch], fs, 1.0, 45.0, 4,
                                FilterTypes.BUTTERWORTH.value, 0)
```

---

## Frequency bands (the meaningful features)

Brain rhythms cluster into bands, each loosely tied to states:

| Band | Hz | Associated with |
|------|-----|-----------------|
| **Delta** | 0.5–4 | Deep sleep |
| **Theta** | 4–8 | Drowsiness, memory, meditation |
| **Alpha** | 8–13 | Relaxed wakefulness, eyes closed |
| **Beta** | 13–30 | Active thinking, focus, alertness |
| **Gamma** | 30–45+ | High-level processing, attention |

Compute **band power** (energy in each band) per channel via the power spectral
density:

```python
from brainflow.data_filter import DataFilter, WindowOperations

psd = DataFilter.get_psd_welch(data[ch], nfft, nfft//2, fs,
                               WindowOperations.HANNING.value)
alpha = DataFilter.get_band_power(psd, 8.0, 13.0)
beta  = DataFilter.get_band_power(psd, 13.0, 30.0)
```

From band powers you derive interpretable indices:
- **Engagement / focus** ≈ beta / (alpha + theta)
- **Relaxation** ≈ alpha power (esp. eyes-closed, occipital)
- **Drowsiness** ≈ theta/alpha rise, beta drop
- **Cognitive load** ≈ frontal theta rise, alpha suppression

These indices are the **honest, working signal** the robot adapts to ([04](04-neuroadaptive-robot.md)).

---

## Windowing

Process in overlapping windows (e.g., 1–2 s windows, sliding every 0.25–0.5 s)
so state updates are smooth and responsive without being jumpy. Smooth the
output (moving average / exponential) so the robot doesn't twitch on every blink.

---

## Storage & recording

For training classifiers, replay, or research you'll want to log raw data:

- **Formats:** CSV (simple, large), EDF/BDF (standard EEG format), or BrainFlow's
  built-in writer. Include a **timestamp** and, for supervised learning, an
  **event/label channel** (what the user was doing/thinking).
- **Volume:** 8 ch × 250 Hz ≈ 2000 samples/s — manageable, but hours add up;
  store on the NVMe.
- **Privacy:** raw neural recordings are sensitive personal data. Encrypt at
  rest, restrict access, and get consent — see
  [reference/ethics-safety.md](reference/ethics-safety.md).

```python
# BrainFlow file writer (append mode)
DataFilter.write_file(data, "session_eeg.csv", "a")
```

---

## Sanity-check your signal before trusting it

- **Eyes-closed alpha test:** alpha power (8–13 Hz) at occipital sites should
  *rise* when the user closes their eyes. If it does, your pipeline works. If
  not, fix electrodes/reference before going further.
- **Blink test:** deliberate blinks should show as big frontal deflections —
  confirms you're seeing physiology, and shows you what artifacts look like.

If these don't behave, no amount of downstream cleverness will help.

Next: [03 — EEG → English Words (CSV)](03-eeg-to-words-csv.md).
