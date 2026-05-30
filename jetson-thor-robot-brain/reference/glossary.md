# Glossary

Every acronym and term used across these guides, defined plainly.

### Hardware & platform
- **Jetson AGX Thor** — NVIDIA's robotics‑class edge computer (Blackwell GPU, large unified memory). The device this whole guide runs on.
- **JetPack** — NVIDIA's Ubuntu‑based Linux distribution for Jetson, bundling drivers, CUDA, TensorRT, cuDNN.
- **L4T (Linux for Tegra)** — the underlying board‑support Linux that JetPack is built on.
- **Tegra** — NVIDIA's SoC line used in Jetson modules.
- **Unified memory / LPDDR** — RAM shared between CPU and GPU on Jetson; the model, caches, and your apps all draw from the same pool.
- **MAXN** — the maximum power mode (`nvpmodel -m 0`); all cores and GPU unlocked.
- **`nvpmodel`** — tool to select a power/performance mode.
- **`jetson_clocks`** — pins clocks to max (disables dynamic scaling); doesn't persist across reboot.
- **`jtop`** — live system monitor (GPU%, memory, temp, power) from the `jetson-stats` package.

### GPU / inference stack
- **CUDA** — NVIDIA's GPU compute platform/API.
- **cuDNN** — CUDA deep‑neural‑network primitive library.
- **TensorRT** — NVIDIA's inference optimizer/runtime that compiles models into fast, hardware‑specific engines.
- **TensorRT‑LLM** — TensorRT specialized for large language models; you build an "engine" and serve it.
- **Engine** — a compiled, hardware‑specific model artifact (not portable across GPU generations).
- **vLLM** — a popular LLM inference server with an OpenAI‑compatible API and high throughput.
- **Ollama** — an easy local LLM runner; also exposes an OpenAI‑compatible endpoint.

### Models & math
- **LLM (Large Language Model)** — the neural network that turns text in → text out; the "thinking" part.
- **VLM (Vision‑Language Model)** — an LLM that also takes images, for visual perception.
- **Quantization** — storing weights in lower precision to save memory and run faster.
- **FP16 / FP8 / FP4 / INT4** — numeric precisions; lower = smaller/faster, slight quality cost. FP8 is the sweet spot on Thor.
- **Token** — the unit an LLM reads/produces (a word piece). Models stream tokens one at a time.
- **TTFT (Time‑To‑First‑Token)** — how long from sending a prompt to the first token coming back; the key latency metric.
- **Tokens/sec** — generation throughput after the first token.
- **KV cache** — memory holding attention keys/values for the context so each new token is cheap; grows with context length.
- **Context window / `max-model-len`** — how many tokens of history the model can attend to at once.
- **System prompt** — the instruction that sets the model's role/behavior (the robot's personality).
- **Temperature** — randomness of generation; higher = more varied, lower = more deterministic.

### Audio / speech
- **STT / ASR (Speech‑to‑Text / Automatic Speech Recognition)** — turns microphone audio into text. We use faster‑whisper.
- **Whisper / faster‑whisper** — OpenAI's STT model; faster‑whisper is a fast CTranslate2 build.
- **TTS (Text‑to‑Speech)** — turns text into spoken audio. We use Piper (or Riva).
- **Piper** — lightweight, fast, local TTS engine.
- **Riva** — NVIDIA's GPU‑accelerated, streaming speech AI (TTS + ASR).
- **VAD (Voice Activity Detection)** — detects whether a short audio frame contains speech; used to know when the user starts/stops talking.
- **AEC (Acoustic Echo Cancellation)** — removes the robot's own speaker output from the mic signal so it doesn't hear itself.
- **PCM** — raw uncompressed audio samples.
- **Sample rate (Hz)** — samples per second (e.g., 16000 for STT, 22050 for many Piper voices). Mismatches cause distorted/chipmunk audio.
- **ALSA / `aplay` / `arecord`** — Linux audio layer and its playback/record CLI tools.
- **PipeWire / PulseAudio** — higher‑level Linux audio servers (offer software AEC).
- **Barge‑in** — letting a user interrupt the robot while it's still talking.
- **Wake word** — a trigger phrase ("Hey robot") that starts listening.

### Agent / robotics
- **Tool calling / function calling** — the model emits structured JSON to request an action; your code executes it.
- **Tool schema** — the JSON description telling the model what tools exist and their parameters.
- **Agentic loop** — act → observe result → decide again, repeated with a cap.
- **Streaming** — receiving the response incrementally (token/delta by delta) instead of all at once.
- **Sentence chunking** — buffering streamed tokens until a sentence completes, then sending it to TTS so speech starts early.
- **ROS 2 (Robot Operating System 2)** — middleware for robots: nodes, topics, services, actions.
- **Node** — a ROS process doing one job.
- **Topic** — a named ROS message stream (publish/subscribe).
- **`/cmd_vel`** — conventional ROS topic for velocity commands (`geometry_msgs/Twist`).
- **Isaac ROS** — NVIDIA's GPU‑accelerated ROS 2 packages for Jetson.
- **E‑stop (emergency stop)** — a hardware/independent way to halt the robot, not dependent on the brain software.
- **Watchdog** — a timer that stops motion if fresh commands stop arriving (catches crashes/hangs).
- **Prompt injection** — malicious input text that tries to override the model's instructions; why physical limits must live in code.

### Ops / security
- **API key** — secret token that authorizes requests to your local model server.
- **systemd** — Linux service manager used to autostart and supervise the brain/LLM.
- **EnvironmentFile** — a systemd directive that loads env vars (like the API key) from a file.
- **Reverse proxy (nginx/caddy)** — fronts a service to add TLS/auth.
- **TLS** — encryption for network traffic.
