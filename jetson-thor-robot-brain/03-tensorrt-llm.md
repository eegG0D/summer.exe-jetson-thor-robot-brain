# 03 — TensorRT‑LLM (Maximum Speed)

When you've outgrown vLLM's latency, compile the model into a **TensorRT engine** tuned for Thor's exact GPU. This is the biggest single latency win after choosing a small model. The served API stays OpenAI‑compatible, so **nothing in your orchestrator changes** — you only repoint `ROBOT_LLM_URL`.

> Do this *after* you have the full pipeline working on vLLM. Don't optimize a system you haven't validated.

---

## Why it's faster

vLLM is a flexible Python server. TensorRT‑LLM **ahead‑of‑time compiles** the model into a hardware‑specific engine: fused kernels, optimized attention, FP8/FP4 paths matched to Thor's Blackwell GPU, and a tight C++ runtime. The result is lower time‑to‑first‑token and higher tokens/sec at the same quality.

Trade‑off: a build step, and the engine is **not portable** — it's compiled for this GPU generation. Build it on the Thor it will run on.

---

## 1. Get the right container

Use NVIDIA's TensorRT‑LLM build that matches your JetPack. The `jetson-containers` project resolves the correct tag automatically:

```bash
git clone https://github.com/dusty-nv/jetson-containers
bash jetson-containers/install.sh

# launch a shell inside the matching TensorRT-LLM container,
# mounting your models and an output dir for engines
jetson-containers run \
  -v ~/models:/models \
  -v ~/engines:/engines \
  $(autotag tensorrt_llm)
```

All commands below run **inside** that container.

---

## 2. Convert the checkpoint

Convert the HuggingFace weights into a TensorRT‑LLM checkpoint, quantizing to FP8 in the process:

```bash
python convert_checkpoint.py \
  --model_dir /models/Llama-3.1-8B-Instruct \
  --output_dir /engines/llama3-ckpt \
  --dtype float16 \
  --use_fp8
```

(The exact script path/name lives in the TensorRT‑LLM `examples/` tree for your model family — e.g., `examples/llama/convert_checkpoint.py`. The container places these on the path.)

---

## 3. Build the engine

```bash
trtllm-build \
  --checkpoint_dir /engines/llama3-ckpt \
  --output_dir /engines/llama3-engine \
  --gemm_plugin auto \
  --max_batch_size 4 \
  --max_input_len 4096 \
  --max_seq_len 8192 \
  --max_num_tokens 8192
```

Flags that matter for a single‑robot brain:

| Flag | Set to | Why |
|------|--------|-----|
| `--use_fp8` (at convert) | on | Thor has fast FP8; best speed/quality/memory balance |
| `--max_batch_size` | 1–4 | One robot = small batch = lowest latency |
| `--max_seq_len` | your real budget | Smaller = less KV cache, faster |
| `--gemm_plugin auto` | auto | Lets TRT pick optimal matmul kernels |
| `--max_num_tokens` | ≈ max_seq_len | Controls in‑flight batching scheduler memory |

For even more speed at a small quality cost, quantize to **FP4/INT4** during conversion instead of FP8.

---

## 4. Serve the engine (OpenAI‑compatible, API‑key secured)

```bash
trtllm-serve /engines/llama3-engine \
  --tokenizer /models/Llama-3.1-8B-Instruct \
  --host 127.0.0.1 --port 8000 \
  --api_key "$ROBOT_LLM_KEY"
```

This exposes the same `/v1/chat/completions` endpoint vLLM did. Point the orchestrator at it:

```bash
export ROBOT_LLM_URL=http://localhost:8000/v1
```

Nothing else in [06 — Orchestrator](06-orchestrator.md) or [07 — Tool Calling](07-tool-calling-motion.md) changes.

---

## 5. Measure the win

Compare time‑to‑first‑token before and after:

```bash
python3 - <<'PY'
import time, os
from openai import OpenAI
c = OpenAI(base_url=os.environ["ROBOT_LLM_URL"],
           api_key=os.environ["ROBOT_LLM_KEY"])
t0 = time.perf_counter()
for chunk in c.chat.completions.create(
        model="robot-llm", stream=True,
        messages=[{"role":"user","content":"Say hello in one short sentence."}]):
    if chunk.choices[0].delta.content:
        print(f"TTFT: {(time.perf_counter()-t0)*1000:.0f} ms")
        break
PY
```

**Targets on a 7–8B FP8 engine, Thor at MAXN:**
- TTFT: ~150–250 ms (often lower)
- Throughput: well above natural speaking rate, so TTS becomes the pacing factor, not the LLM

If TTFT is high, check: power mode (`nvpmodel -m 0`), thermal throttling (`jtop`), context length, and whether the engine actually loaded FP8.

---

## 6. Persisting the build

Engines live in `~/engines/llama3-engine`. Back this directory up — rebuilding takes time. To serve it as a long‑running service, wrap `trtllm-serve` in the systemd unit from [09 — Deployment](09-deployment.md) (or run it inside the container with `--restart unless-stopped`).

---

## Gotchas

- **Engine portability:** rebuild after a JetPack/TensorRT upgrade or on different hardware. Mismatched versions fail to load.
- **Tokenizer path:** must point at the original HF model dir (for `tokenizer.json` / config), even though weights come from the engine.
- **Tool calling:** TensorRT‑LLM's serve supports tool/function calling for supported models; confirm the parser/format for your model family, mirroring the vLLM flags in [07](07-tool-calling-motion.md).
- **Memory:** the engine + KV cache are sized at build time by `max_batch_size`/`max_seq_len`. If you OOM, lower them.

Next: [04 — TTS Engine](04-tts-engine.md).
