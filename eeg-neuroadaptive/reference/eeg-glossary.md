# Reference — EEG / BCI Glossary

- **EEG (electroencephalography)** — measuring scalp voltages produced by
  synchronized neuron activity. Non-invasive, cheap, poor spatial resolution.
- **BCI (brain-computer interface)** — a system that translates brain activity
  into commands/communication.
- **Channel** — one electrode's signal. More channels = more spatial coverage.
- **10–20 system** — standard naming/placement of scalp electrodes (Fp1, Cz, O2…).
- **Reference / ground** — electrodes the EEG is measured against; bad reference
  ruins everything.
- **Sampling rate** — samples per second (e.g., 250 Hz). Higher captures faster
  activity.
- **Microvolts (μV)** — EEG's tiny amplitude scale.

### Frequency bands
- **Delta (0.5–4 Hz)** — deep sleep.
- **Theta (4–8 Hz)** — drowsiness, memory, meditation; frontal theta rises with load.
- **Alpha (8–13 Hz)** — relaxed wakefulness; rises with eyes closed.
- **Beta (13–30 Hz)** — active focus/alertness.
- **Gamma (30–45+ Hz)** — high-level processing/attention.
- **Band power** — energy within a band; the core feature for state monitoring.
- **PSD (power spectral density)** — power vs. frequency; band power is computed from it.

### Signal processing
- **Notch filter** — removes a narrow band (50/60 Hz mains hum).
- **Band-pass filter** — keeps a frequency range (e.g., 1–45 Hz).
- **Artifact** — non-brain signal: blink/eye (EOG), muscle (EMG), heart (ECG),
  mains, motion.
- **ICA (independent component analysis)** — separates sources; used to remove
  artifacts.
- **Epoch / window** — a short segment of EEG processed as a unit.
- **Non-stationarity** — EEG statistics drift over time/sessions; why
  recalibration is needed.

### BCI paradigms
- **ERP / P300** — an event-related potential ~300 ms after a meaningful/rare
  stimulus; used in spellers.
- **Motor imagery** — imagining movement (e.g., left vs. right hand); classifiable
  for control.
- **SSVEP** — steady-state visual evoked potential; response to a flickering
  stimulus; fast selection.
- **Imagined / covert speech** — attempting to decode intended words from neural
  activity; small-vocabulary and hard with scalp EEG.
- **Passive BCI** — uses brain state (load, attention) to adapt a system without
  explicit commands. The basis of this module's adaptation.

### Methods / terms used here
- **Feature vector** — the numbers (e.g., per-channel band powers) summarizing a
  window of EEG, fed to a classifier or matcher.
- **Quantization / binning** — collapsing continuous features into coarse buckets
  so they can exact-match.
- **k-Nearest-Neighbor (kNN)** — classify by the closest labeled example(s);
  how our "nearest-match" CSV mode works.
- **Confidence threshold** — minimum certainty required to act; below it, output
  "unsure."
- **Baseline / normalization** — per-user reference levels that make relative
  indices meaningful.

### Hardware/software
- **BrainFlow** — cross-device library to acquire and process EEG (OpenBCI, Muse,
  Emotiv…).
- **LSL (Lab Streaming Layer)** — common protocol for streaming/syncing biosignals.
- **NeuroSky MindWave Mobile 2** — lowest-cost EEG headset; single dry forehead
  electrode (Fp1) over Bluetooth; the recommended budget starting point
  ([01](../01-eeg-hardware.md)). BrainFlow board id `NEUROSKY_BOARD` (2).
- **eSense (Attention / Meditation)** — NeuroSky's proprietary 0–100 metrics for
  focus and relaxation derived from the raw signal; map onto this module's
  focus/relaxation adaptation.
- **OpenBCI / Muse / Emotiv** — accessible EEG headsets ([01](../01-eeg-hardware.md)).
- **fNIRS** — optical blood-oxygen sensing; complements EEG.
- **MEG / OPM-MEG** — magnetoencephalography; OPM variants aim to be wearable with
  better resolution than EEG.
- **ECoG / intracortical arrays** — invasive electrodes (on/in cortex);
  high-bandwidth, used in speech neuroprosthetics.
