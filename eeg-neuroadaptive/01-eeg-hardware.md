# 01 — EEG Hardware

EEG (electroencephalography) measures tiny voltage fluctuations on the scalp
produced by the synchronized firing of large populations of neurons. To monitor
a user, you need a headset that exposes the **raw signal** to your software.

---

## What EEG can and can't sense

**Can (reliably, today):**
- **Rhythmic activity in frequency bands** (delta/theta/alpha/beta/gamma) that
  correlate with states: relaxation, focus, drowsiness, cognitive workload.
- **Event-related potentials** (e.g., **P300** — a response ~300 ms after a
  meaningful stimulus) used in spellers and selection BCIs.
- **Motor imagery** (imagining moving left vs. right hand) — classifiable.
- **SSVEP** (steady-state response to a flickering light) — fast selection.

**Can't (with scalp EEG):**
- Read literal sentences/inner speech as text. Spatial resolution is low (cm,
  not neurons), the skull blurs everything, and signals are buried in noise.
  "Imagined speech" decoding exists in research but is small-vocabulary,
  per-user-trained, and far from a dictionary lookup ([03](03-eeg-to-words-csv.md)).

Set expectations accordingly: build the robot to adapt to **states**, not to
read minds verbatim.

---

## Headset options

| Device | Channels | Interface | Price | Good for | Notes |
|--------|----------|-----------|-------|----------|-------|
| **NeuroSky MindWave Mobile 2** | **1** (Fp1, dry) | Bluetooth | **lowest (~US$100)** | **Budget start, focus/relaxation** | **Recommended first choice on price.** Single dry forehead electrode; gives raw EEG + NeuroSky's "Attention"/"Meditation" eSense metrics; BrainFlow board id `NEUROSKY_BOARD` (2) |
| **OpenBCI** (Cyton/Ganglion + Ultracortex) | 4–16+ | BLE / USB dongle / WiFi shield | high | Research, full raw access | Open hardware; best raw-data control; works great with BrainFlow |
| **Muse 2 / Muse S** | 4–5 | BLE | mid | Easy, comfortable, mobile | Consumer; raw via BrainFlow/`muselsl`; fewer channels |
| **Emotiv EPOC X / Insight** | 5–14 | BLE / USB | mid–high | Mid-range research | SDK + Cortex API; some features behind licensing |
| **g.tec / ANT / Brain Products** | 32–256 | USB/proprietary | very high | Clinical/lab grade | Expensive; highest fidelity |

### Recommended first choice: NeuroSky MindWave Mobile 2 (lowest price)

If you're starting out and price matters most, **begin with the NeuroSky
MindWave Mobile 2**. It's the cheapest practical EEG headset, comfortable, and
quick to put on — a single **dry electrode on the forehead (Fp1)** with an ear-clip
reference, over Bluetooth.

What that buys (and its limits):
- **Great for the state-monitoring path** this module actually relies on:
  NeuroSky exposes a raw EEG stream plus its **eSense "Attention" and
  "Meditation"** metrics, which map directly onto the focus/relaxation
  adaptation in [04](04-neuroadaptive-robot.md). For "adapt to the user," one
  good frontal channel goes a long way.
- **Limited for word decoding:** a **single channel** has no spatial information,
  so the small-vocabulary decoder in [03](03-eeg-to-words-csv.md) will be weaker
  than with a multi-channel rig. Expect at most a couple of very distinct mental
  states/commands, with careful per-user calibration. (This is a limitation of
  the science, not just the price — see guide 03.)
- **Frontal placement** means it's especially exposed to **eye-blink/EMG
  artifacts** — the filtering and quality gate in [02](02-recording-raw-eeg.md)
  matter even more here.

**Upgrade path:** start on the MindWave to learn the pipeline cheaply, then move
to **OpenBCI** (full raw, many channels) or **Muse** (comfortable, 4–5 channels)
when you need better state separation or any real word-decoding. All four are
first-class in **BrainFlow**, the cross-device acquisition library we use in
code, so your software barely changes — mostly just the board id and port.

### Connecting the MindWave Mobile 2

```bash
pip3 install brainflow numpy

# Pair over Bluetooth and bind a serial port (Linux):
bluetoothctl                      # scan on; pair <MINDWAVE_MAC>; trust; quit
sudo rfcomm bind /dev/rfcomm0 <MINDWAVE_MAC>   # creates a serial device

# Then in code: board id 2 (NEUROSKY_BOARD), port = /dev/rfcomm0
python3 src/eeg_stream.py --board 2 --port /dev/rfcomm0
```

(BrainFlow's `BoardIds.NEUROSKY_BOARD` == 2. On some setups the dongle/port may
differ; `rfcomm` binding is the common Linux path for the classic-Bluetooth
NeuroSky.)

---

## Electrodes & signal quality (where success is won or lost)

EEG is microvolts; everything is noise until you get a clean contact.

- **Dry vs. wet electrodes:** dry (Muse, some OpenBCI) = convenient, noisier;
  wet/gel = better signal, messier. For words/imagery you want the best contact;
  for state monitoring, dry is often enough.
- **10–20 system:** the standard scalp positions (Fp1, Fz, Cz, Pz, O1, …). Pick
  locations for your goal: occipital (O1/O2) for SSVEP/visual, central (C3/C4)
  for motor imagery, frontal (Fp/F) for workload/emotion.
- **Reference & ground:** usually ear clips/mastoids. Bad reference = bad
  everything.
- **Impedance check:** aim for low, balanced impedance across channels before
  trusting data.

### Artifacts (non-brain signals that masquerade as EEG)
- **Eye blinks/movement (EOG):** large frontal spikes.
- **Muscle (EMG):** jaw/neck tension → high-frequency noise.
- **Heartbeat (ECG), 50/60 Hz mains hum, cable movement.**

You must filter/reject these ([02](02-recording-raw-eeg.md)) or your "brain"
signal is really your eyebrows.

---

## Connecting to the Jetson Thor

Most headsets connect over **Bluetooth LE** or a **USB dongle**:

```bash
# BrainFlow handles the device protocols for you
pip3 install brainflow numpy scipy

# OpenBCI Cyton example: confirm the USB serial dongle enumerates
ls /dev/ttyUSB*        # note the port, e.g. /dev/ttyUSB0

# Muse over BLE: ensure the Thor's Bluetooth is up
bluetoothctl scan on   # find the Muse, note its MAC
```

The acquisition code ([src/eeg_stream.py](src/eeg_stream.py)) takes a BrainFlow
board id + port/MAC and gives you a clean sample stream. EEG processing is light
compared to the LLM — it runs comfortably alongside the brain on the Thor.

---

## Comfort & practicalities

- A headset the user won't wear is useless. Prioritize comfort and quick setup
  for anything beyond a lab demo.
- Re-seating electrodes shifts signals; expect to **recalibrate** per session and
  per user.
- Hair, sweat, and movement all degrade contact — plan for it.

Next: [02 — Recording Raw EEG](02-recording-raw-eeg.md).
