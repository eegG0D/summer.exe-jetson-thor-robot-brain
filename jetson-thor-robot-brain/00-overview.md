# 00 — Overview & Architecture

## What "robot brain" means here

A robot brain is the loop that lets a machine **perceive → think → speak/act** continuously and fast enough to feel alive. We build it from four cooperating parts, all running locally on one Jetson AGX Thor:

1. **Ears (STT):** microphone audio → text.
2. **Brain (LLM):** text → reasoning → spoken words + action commands.
3. **Mouth (TTS):** text → audio out the speaker.
4. **Body (tools/ROS):** action commands → motors, servos, sensors.

## Why Jetson Thor

Thor is NVIDIA's robotics‑class edge computer. The relevant properties for us:

- **Blackwell‑generation GPU** with fast **FP8 and FP4** math — lets a 7–8B language model run at conversational speed locally.
- **Large unified LPDDR memory** (e.g., 128 GB) shared between CPU and GPU — fits the model, its KV cache, the TTS/STT models, and your robot stack at once.
- Runs **JetPack** (NVIDIA's Ubuntu‑based Linux for Tegra) with the full CUDA / TensorRT / cuDNN stack.

Translation: you can do everything on‑device, with no cloud round‑trip. That's what makes "live thinking at high speed" achievable.

## The latency budget

"Live" means the human doesn't perceive an awkward gap. The thing that matters is **time‑to‑first‑word** (how long until the robot *starts* speaking), not total response time.

| Stage | Target | How we hit it |
|-------|--------|----------------|
| Speech end → transcript | ~100–300 ms | Small whisper model on GPU, VAD to detect end‑of‑speech |
| Transcript → first LLM token (TTFT) | ~100–250 ms | Small FP8 model, TensorRT‑LLM, warm engine |
| First sentence → first audio | ~50–150 ms | Stream tokens, chunk by sentence, speak immediately |
| **Total perceived gap** | **< ~700 ms** | Everything above, pipelined |

The single biggest lever is **streaming + sentence chunking**: never wait for the whole answer before talking. The second biggest is **model size/quantization**. The third is **TensorRT‑LLM** over a generic server.

See [11 — Latency Tuning](11-latency-tuning.md) for the full playbook.

## Data flow (detailed)

```
┌──────────┐   16kHz PCM   ┌───────────┐  text   ┌────────────┐
│   Mic    │ ────────────▶ │  VAD +    │ ──────▶ │  Orchestr- │
└──────────┘               │  Whisper  │         │  ator       │
                           └───────────┘         │             │
                                                 │  builds      │
                                                 │  messages    │
                                                 └─────┬───────┘
                                                       │ HTTP (stream=true)
                                                       │ Authorization: Bearer <API key>
                                                       ▼
                                              ┌──────────────────┐
                                              │  LLM server       │
                                              │  vLLM/TensorRT-LLM │
                                              └────────┬─────────┘
                                  token deltas │       │ tool_call deltas
                                               ▼       ▼
                                   ┌──────────────┐  ┌──────────────┐
                                   │ sentence     │  │ action       │
                                   │ chunker      │  │ dispatcher   │
                                   └──────┬──────┘  └──────┬───────┘
                                          ▼                ▼
                                   ┌──────────────┐  ┌──────────────┐
                                   │ TTS (Piper)  │  │ robot_actions│
                                   └──────┬──────┘  │ (clamped)    │
                                          ▼          └──────┬───────┘
                                      Speaker               ▼
                                                      Motors / ROS 2
```

## Design decisions (and the alternatives)

| Decision | We chose | Alternative | Why |
|----------|----------|-------------|-----|
| Inference location | Local on Thor | Cloud API | No network latency, offline, private |
| LLM server | vLLM → TensorRT‑LLM | Ollama, llama.cpp | OpenAI‑compatible API + easy auth; TRT‑LLM for min latency |
| Model size | 7–8B, FP8 | 70B / 3B | Sweet spot of quality vs. speed for live speech |
| TTS | Piper (start) → Riva | ElevenLabs (cloud) | Local, fast, free; Riva for premium streaming voice |
| STT | faster‑whisper | Riva ASR, Vosk | GPU‑fast, accurate, easy |
| API contract | OpenAI‑compatible | Custom | Swap servers without touching app code |

The OpenAI‑compatible contract is deliberate: **vLLM and TensorRT‑LLM both speak it**, so you can prototype on one and switch to the other for production speed without rewriting the orchestrator.

## What you need to understand before coding

- **Streaming responses** arrive as a sequence of small "delta" chunks, each with a bit of text (or part of a tool call). Your code reacts as they arrive.
- **A sentence is the unit of speech.** We buffer deltas until punctuation, then speak that sentence while more deltas keep coming.
- **Tool calls** are structured JSON the model emits to request an action (e.g., `turn(degrees=90)`). Your code validates and executes them — the model never touches a motor directly.
- **The API key is auth for your own server**, not a cloud subscription. You generate it; the server rejects requests without it.

Next: [01 — Hardware Setup](01-hardware-setup.md).
