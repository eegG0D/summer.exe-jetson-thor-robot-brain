# Reference — Quick Reference Card

Every key command on one page. Assumes you've read the full guides.

---

## Performance (run on boot, see guide 09)

```bash
sudo nvpmodel -m 0          # MAXN
sudo jetson_clocks          # pin clocks (re-apply each boot)
jtop                        # live monitor
```

## Containers

```bash
# verify GPU in Docker
docker run --rm --runtime nvidia nvidia/cuda:13.0-base nvidia-smi
```

## Generate API key

```bash
python3 -c "import secrets; print('sk-robot-'+secrets.token_urlsafe(32))"
```

## LLM server — vLLM (with tools + API key)

```bash
docker run -d --name robot-brain --restart unless-stopped \
  --runtime nvidia --gpus all --ipc=host -p 127.0.0.1:8000:8000 \
  -v ~/models:/models \
  vllm/vllm-openai:latest \
    --model /models/Llama-3.1-8B-Instruct --served-model-name robot-llm \
    --quantization fp8 --max-model-len 8192 --gpu-memory-utilization 0.6 \
    --enable-auto-tool-choice --tool-call-parser llama3_json \
    --api-key "$ROBOT_LLM_KEY"

docker logs -f robot-brain          # wait for "startup complete"
```

## LLM server — TensorRT‑LLM (max speed)

```bash
trtllm-serve /engines/llama3-engine \
  --tokenizer /models/Llama-3.1-8B-Instruct \
  --host 127.0.0.1 --port 8000 --api_key "$ROBOT_LLM_KEY"
```

## Verify server

```bash
# 401 expected (no key)
curl -s http://localhost:8000/v1/models
# success
curl -s http://localhost:8000/v1/models -H "Authorization: Bearer $ROBOT_LLM_KEY"
# streaming chat
curl -N http://localhost:8000/v1/chat/completions \
  -H "Authorization: Bearer $ROBOT_LLM_KEY" -H "Content-Type: application/json" \
  -d '{"model":"robot-llm","stream":true,"messages":[{"role":"user","content":"hi"}]}'
```

## TTS — Piper

```bash
python3 -m piper.download_voices en_US-lessac-medium
echo "Hello." | piper -m en_US-lessac-medium --output-raw | aplay -r 22050 -f S16_LE -t raw -
```

## Audio devices

```bash
aplay -l ; arecord -l                       # list playback / capture
speaker-test -t wav -c 2                     # test speaker
arecord -d 3 -f cd /tmp/m.wav && aplay /tmp/m.wav   # test mic
```

## Run the brain

```bash
source /etc/robot/robot.env && export ROBOT_LLM_KEY
python3 robot_brain.py                       # text mode
ROBOT_MODE=voice python3 robot_brain.py      # voice mode
```

## Measure TTFT

```bash
python3 - <<'PY'
import time, os
from openai import OpenAI
c=OpenAI(base_url=os.environ["ROBOT_LLM_URL"],api_key=os.environ["ROBOT_LLM_KEY"])
t0=time.perf_counter()
for ch in c.chat.completions.create(model="robot-llm",stream=True,
    messages=[{"role":"user","content":"Say hi."}]):
  if ch.choices[0].delta.content: print(f"TTFT {(time.perf_counter()-t0)*1000:.0f}ms");break
PY
```

## systemd

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now jetson-perf robot-llm robot-brain
journalctl -u robot-brain -f
sudo systemctl restart robot-llm            # after model change
sudo systemctl restart robot-brain          # after code change
```

## ROS 2

```bash
source /opt/ros/jazzy/setup.bash
ros2 topic list
ros2 topic echo /cmd_vel                     # watch motion commands
```

## Rotate a leaked key

```bash
NEW=$(python3 -c "import secrets;print('sk-robot-'+secrets.token_urlsafe(32))")
sudo sed -i "s/^ROBOT_LLM_KEY=.*/ROBOT_LLM_KEY=$NEW/" /etc/robot/robot.env
sudo systemctl restart robot-llm robot-brain
```

---

## Environment variables (robot.env)

| Var | Example | Meaning |
|-----|---------|---------|
| `ROBOT_LLM_URL` | `http://localhost:8000/v1` | server base URL |
| `ROBOT_LLM_KEY` | `sk-robot-...` | API key (secret) |
| `ROBOT_MODEL` | `robot-llm` | served model name |
| `ROBOT_VOICE` | `en_US-lessac-medium` | Piper voice |
| `ROBOT_TTS_RATE` | `22050` | voice sample rate |
| `ROBOT_MODE` | `text` / `voice` | input mode |
| `ROBOT_STT_MODEL` | `small.en` | whisper model |

## Latency targets (7–8B FP8, MAXN)

| Metric | Good | Great |
|--------|------|-------|
| TTFT | <300 ms | <150 ms |
| Tokens/sec | >40 | >80 |
| Perceived gap | <700 ms | <400 ms |
