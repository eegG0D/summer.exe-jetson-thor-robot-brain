# 02 — LLM Server

This is the brain itself: a language model served locally with an OpenAI‑compatible HTTP API, protected by an API key. Your orchestrator (and nothing else) calls it.

---

## 1. Choosing a model

For real‑time robotics, favor a **small, fast, instruction‑tuned** model, quantized to **FP8** (or INT4). Smaller models reach their first token faster, which is what makes speech feel live.

| Model | Size | Notes |
|-------|------|-------|
| `meta-llama/Llama-3.1-8B-Instruct` | 8B | Strong general reasoning, good tool calling — recommended default |
| `Qwen/Qwen2.5-7B-Instruct` | 7B | Excellent instruction following, good multilingual |
| `meta-llama/Llama-3.2-3B-Instruct` | 3B | Very fast; use when latency beats depth |
| `microsoft/Phi-3.5-mini-instruct` | 3.8B | Compact, snappy, surprisingly capable |

**Rule of thumb:** start at 7–8B FP8. If time‑to‑first‑token isn't where you want it after tuning (see guide 11), drop to 3B. Save 70B‑class models for tasks where you can tolerate slower replies.

### Quantization quick primer

- **FP16** — full quality, largest memory, slowest. Baseline.
- **FP8** — ~half the memory, near‑FP16 quality, fast on Thor's Blackwell GPU. **Best default.**
- **INT4 / FP4** — smallest and fastest, slight quality loss. Use when you need every millisecond.

### Download the weights

```bash
pip3 install -U "huggingface_hub[cli]"
huggingface-cli login          # if the model is gated (Llama requires accepting a license)
huggingface-cli download meta-llama/Llama-3.1-8B-Instruct \
  --local-dir ~/models/Llama-3.1-8B-Instruct
```

---

## 2. Generate an API key

The server will reject any request that doesn't present this key. Generate a strong random one and keep it secret (see [10 — Security](10-security.md)).

```bash
python3 -c "import secrets; print('sk-robot-' + secrets.token_urlsafe(32))"
```

Store it where your services can read it (we use an `.env` file and systemd env in guide 09):

```bash
echo 'ROBOT_LLM_KEY=sk-robot-...' >> ~/.robot.env
chmod 600 ~/.robot.env
```

---

## 3. Option A — vLLM (recommended starting point)

vLLM gives you an OpenAI‑compatible server with built‑in API‑key auth and streaming. It's the easiest path to a clean, swappable setup.

```bash
docker run -d --name robot-brain \
  --restart unless-stopped \
  --runtime nvidia --gpus all \
  --ipc=host \
  -p 127.0.0.1:8000:8000 \
  -v ~/models:/models \
  vllm/vllm-openai:latest \
    --model /models/Llama-3.1-8B-Instruct \
    --served-model-name robot-llm \
    --quantization fp8 \
    --max-model-len 8192 \
    --gpu-memory-utilization 0.6 \
    --api-key "sk-robot-..."
```

Flag notes:
- `-p 127.0.0.1:8000:8000` — binds to localhost only (not exposed to the network). See [10 — Security](10-security.md) before changing this.
- `--served-model-name robot-llm` — a stable name your code uses regardless of the underlying checkpoint.
- `--gpu-memory-utilization 0.6` — leave headroom for TTS/STT and your robot stack; raise if you have room, lower if you hit OOM.
- `--max-model-len 8192` — context window; smaller uses less KV‑cache memory and is faster.

Watch it come up:

```bash
docker logs -f robot-brain      # wait for "Application startup complete"
```

---

## 4. Option B — Ollama (fastest to get running)

If you want the absolute simplest start and easy model swapping, Ollama works well on Jetson. It also exposes an OpenAI‑compatible endpoint at `/v1`.

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama pull llama3.1:8b
ollama serve &                  # serves on http://localhost:11434
```

Ollama doesn't enforce an API key by itself. To keep the same secured, swappable contract, put it behind a tiny auth proxy (see [10 — Security](10-security.md)) or stick with vLLM/TensorRT‑LLM, which have native `--api-key`. For a benchtop prototype on a trusted network, Ollama alone is fine.

OpenAI‑compatible base URL for Ollama: `http://localhost:11434/v1` (use any string as the key).

---

## 5. Option C — TensorRT‑LLM (lowest latency)

The fastest option on Thor, but it requires compiling an engine. The serving API is still OpenAI‑compatible, so **your orchestrator code doesn't change** — you just point it at a different URL. Full recipe in [03 — TensorRT‑LLM](03-tensorrt-llm.md). Start with vLLM, switch here when you need to shave milliseconds.

---

## 6. Verify the server (and the auth)

Unauthenticated calls must fail:

```bash
curl -s http://localhost:8000/v1/models
# expect HTTP 401 Unauthorized
```

Authenticated calls succeed:

```bash
curl -s http://localhost:8000/v1/models \
  -H "Authorization: Bearer sk-robot-..."
# expect JSON listing "robot-llm"
```

Streaming chat (this is the mode the robot uses — note `"stream": true`):

```bash
curl -N http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer sk-robot-..." \
  -H "Content-Type: application/json" \
  -d '{
    "model": "robot-llm",
    "stream": true,
    "messages": [
      {"role":"system","content":"You are a friendly robot. Answer briefly and conversationally."},
      {"role":"user","content":"What do you see ahead of you?"}
    ]
  }'
```

You'll see a series of `data: {...}` lines, each carrying a token or two. That incremental delivery is exactly what the orchestrator turns into live speech.

---

## 7. The system prompt (robot personality)

The system prompt shapes how the robot talks. For live speech, keep replies **short and spoken‑style** — long paragraphs feel robotic and slow to synthesize.

```
You are the brain of a small mobile robot.
Speak naturally and briefly, like talking out loud — a few short sentences at most.
Never use bullet points, markdown, or emoji; everything you say is spoken aloud.
If you need to move, call the provided tools rather than describing the motion.
```

We reuse this prompt in [06 — Orchestrator](06-orchestrator.md).

---

## Checklist

- [ ] Model weights downloaded to `~/models`
- [ ] API key generated and stored in `~/.robot.env` (chmod 600)
- [ ] Server running (vLLM container or TensorRT‑LLM)
- [ ] Unauthenticated request → 401
- [ ] Authenticated streaming request → token stream
- [ ] System prompt drafted for spoken‑style brevity

Next: [03 — TensorRT‑LLM](03-tensorrt-llm.md) for max speed, or skip to [04 — TTS Engine](04-tts-engine.md) to give it a voice.
