# Jetson Thor Robot Brain

A complete guide to turning an **NVIDIA Jetson AGX Thor** into a real‑time "robot brain": a local LLM served behind an API key, listening through a microphone, thinking and talking live through a TTS engine, and controlling a robot body through tool calls.

Everything runs **locally on the Thor** — no cloud dependency, no network latency, works offline. The "API key" secures your own local inference server so only your robot code can use it.

---

## What you'll build

```
                       NVIDIA Jetson AGX Thor
┌─────────────────────────────────────────────────────────────┐
│                                                               │
│  Mic ─▶ STT (faster-whisper, VAD-gated)                       │
│           │ text                                              │
│           ▼                                                   │
│   ┌────────────────────┐    token stream                     │
│   │  LLM Server         │ ──────────────┐                     │
│   │  vLLM / TensorRT-LLM │               ▼                     │
│   │  (API-key secured)   │       Sentence chunker             │
│   └────────────────────┘               │                     │
│           ▲          │ tool calls       ▼                     │
│           │          ▼          ┌────────────────┐            │
│   ┌────────────────────┐        │  TTS Engine     │            │
│   │  Robot orchestrator │        │  Piper / Riva   │            │
│   │  + safety limits     │        └────────────────┘            │
│   └────────────────────┘               │ audio                │
│           │ motor commands              ▼                     │
│           ▼                          Speaker                  │
│   Actuators / ROS 2                                           │
└─────────────────────────────────────────────────────────────┘
```

The core trick for "live thinking speed" is **end‑to‑end streaming**: the LLM emits tokens → the orchestrator buffers them into sentences → each finished sentence goes to TTS immediately → audio plays while the model is still generating. The robot starts speaking its first sentence in well under a second.

---

## Read in this order

| # | Guide | What it covers |
|---|-------|----------------|
| 00 | [Overview & Architecture](00-overview.md) | The big picture, latency budget, design decisions |
| 01 | [Hardware Setup](01-hardware-setup.md) | Flashing JetPack, power modes, containers, audio |
| 02 | [LLM Server](02-llm-server.md) | Picking a model, serving with vLLM/Ollama, API‑key auth |
| 03 | [TensorRT‑LLM (max speed)](03-tensorrt-llm.md) | Compiling an optimized engine for Thor |
| 04 | [TTS Engine](04-tts-engine.md) | Piper and Riva, streaming synthesis, audio output |
| 05 | [Voice Input (STT)](05-stt-voice-input.md) | faster-whisper, VAD, echo handling |
| 06 | [The Orchestrator](06-orchestrator.md) | The streaming brain that ties it all together |
| 07 | [Tool Calling & Motion](07-tool-calling-motion.md) | Function calling, robot actions, hard safety limits |
| 08 | [ROS 2 Integration](08-ros2-integration.md) | Bridging the brain to a real robot stack |
| 09 | [Deployment & Autostart](09-deployment.md) | systemd, boot reliability, env management |
| 10 | [Security](10-security.md) | API keys, network exposure, secrets |
| 11 | [Latency Tuning](11-latency-tuning.md) | Hitting conversational speed, measuring TTFT |
| 12 | [Troubleshooting](12-troubleshooting.md) | Common failures and fixes |

Reference material:
- [Glossary](reference/glossary.md) — every acronym defined
- [Full repo layout](reference/repo-layout.md) — final file/folder structure
- [Quick reference card](reference/quick-reference.md) — all key commands on one page

---

## Prerequisites

- **NVIDIA Jetson AGX Thor** developer kit (or production module on a carrier board)
- A host PC (Ubuntu) for flashing via NVIDIA SDK Manager
- USB microphone (or mic array) and a speaker
- Basic Linux command‑line comfort
- ~1–2 hours for first light, more for the full robot loop

> **New to the hardware terms?** Skim the [Glossary](reference/glossary.md) first — JetPack, CUDA, TensorRT, FP8, KV cache, TTFT, VAD, and the rest are all defined there.

---

## The fastest path to "hello"

If you just want to hear it talk today:

1. [01 — Hardware Setup](01-hardware-setup.md) → power mode + Docker
2. [02 — LLM Server](02-llm-server.md) → run vLLM with an API key
3. [04 — TTS Engine](04-tts-engine.md) → install Piper
4. [06 — Orchestrator](06-orchestrator.md) → run `robot_brain.py`

Then add ears (05), a body (07), and speed (03) when you're ready.
