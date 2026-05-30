# Jetson Thor Robot Brain — Full Project

A real-time "robot brain" on an **NVIDIA Jetson AGX Thor**: a local LLM that
listens, thinks, and talks live through a TTS engine, then perceives and acts
through real hardware — stereo vision, a far-field mic array, articulated
limbs, and either a flying or self-balancing body.

Everything runs **locally on the Thor**. No cloud, no network latency, works
offline. The "API key" secures your own local inference server.

---

## The two parts of this project

| Repo | What it is | Start here |
|------|------------|------------|
| **[jetson-thor-robot-brain/](jetson-thor-robot-brain/README.md)** | The core brain: LLM server, TTS, STT, the streaming orchestrator, tool calling, deployment, security, tuning | Build this first |
| **[robot-brain-upgrades/](robot-brain-upgrades/README.md)** | Hardware upgrades: ZED 2i vision, ReSpeaker mic array, servos, PX4 drone, self-balancing base — with runnable code + firmware | Add after the brain works |

---

## How it all fits together

```
                       NVIDIA Jetson AGX Thor
┌──────────────────────────────────────────────────────────────────┐
│  SENSE                         THINK                        ACT     │
│                                                                    │
│  ReSpeaker ─USB─▶ STT ─┐                          ┌─tool─▶ servos  │
│  (mic array)            │                          │       (limbs) │
│                         ▼      ┌──────────────┐    │               │
│  ZED 2i ───USB3─▶ depth/──────▶│  LLM server   │────┼─tool─▶ PX4    │
│  (stereo cam)     objects      │ vLLM/TRT-LLM  │    │      (flight) │
│                         ▲      │ (API-key)     │    │               │
│                         │      └──────┬───────┘    └─tool─▶ balance │
│                    speech◀── TTS ◀────┘                    base MCU │
│                    (Piper)                                          │
└──────────────────────────────────────────────────────────────────┘
   ▲ everything streams: first spoken word in well under a second
```

- **Brain repo** builds the perceive→think→speak loop and the tool-calling
  framework with code-level safety clamps.
- **Upgrades repo** plugs real sensors into the perception path and real
  actuators into the tool calls — each behind clamps, watchdogs, and a
  hardware e-stop.

---

## Recommended build order

1. **Brain, text mode** — [brain/02 LLM server](jetson-thor-robot-brain/02-llm-server.md) + [04 TTS](jetson-thor-robot-brain/04-tts-engine.md) + [06 orchestrator](jetson-thor-robot-brain/06-orchestrator.md). It talks.
2. **Brain, voice mode** — [05 STT](jetson-thor-robot-brain/05-stt-voice-input.md). It listens.
3. **ReSpeaker** — [upgrades/02](robot-brain-upgrades/02-audio-respeaker.md). Far-field voice + echo cancellation.
4. **ZED 2i** — [upgrades/01](robot-brain-upgrades/01-vision-zed-2i.md). Spatial awareness, safety gating.
5. **Servos** — [upgrades/03](robot-brain-upgrades/03-limbs-servos.md). A neck to look around / face the speaker.
6. **Speed** — [brain/03 TensorRT-LLM](jetson-thor-robot-brain/03-tensorrt-llm.md). Shave latency.
7. **Mobility (last, highest risk)** — [upgrades/04 drone](robot-brain-upgrades/04-mobility-px4-x500.md) or [05 balancing base](robot-brain-upgrades/05-self-balancing-base.md).

Get sensing and safety solid before anything moves under its own power.

---

## Safety first

Every actuator upgrade adds a way for the robot to exert force, and an LLM can
hallucinate an action. Three independent layers must each be able to stop
motion: **code clamps → real-time controllers/watchdogs → a hardware e-stop**.
Read **[robot-brain-upgrades/reference/safety.md](robot-brain-upgrades/reference/safety.md)**
before powering any motor, servo, or propeller.

---

## Repository map

```
.
├── README.md                     <- you are here
├── CHANGELOG.md                  project history
├── jetson-thor-robot-brain/      the core brain (13 guides + reference)
│   ├── README.md
│   ├── 00..12-*.md
│   └── reference/                glossary, repo layout, quick reference
└── robot-brain-upgrades/         hardware upgrades
    ├── README.md
    ├── 01..05-*.md               one guide per upgrade
    ├── reference/                planning/BOM, safety, power-tree wiring
    ├── src/                      runnable Python modules + requirements
    ├── deploy/                   systemd unit
    └── firmware/                 balance-MCU firmware
```

---

## Status & honest caveats

- Guides and code target documented SDK/firmware APIs (pyzed, MAVSDK, vLLM,
  ServoKit, ReSpeaker `tuning.py`). **Exact flags and symbols drift between
  versions** — verify against your installed versions; the standalone
  `python3 <file>.py` tests are the real check on your hardware.
- The balance-MCU `.ino` is a reference skeleton with hardware stubs you must
  implement and gains you must tune.
- Drone flight is the highest-risk part: props-off testing, RC override, a
  physical arm interlock, and local regulations are all mandatory.
