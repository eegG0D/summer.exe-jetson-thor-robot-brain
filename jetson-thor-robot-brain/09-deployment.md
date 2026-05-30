# 09 — Deployment & Autostart

A robot must come up on power‑on with no keyboard. This guide makes the LLM server, performance settings, and the brain start automatically and recover from crashes, using **systemd**.

---

## 1. Environment file

Centralize config (including the secret API key) in one file with locked‑down permissions:

`/etc/robot/robot.env`:

```bash
ROBOT_LLM_URL=http://localhost:8000/v1
ROBOT_LLM_KEY=sk-robot-REPLACE-WITH-REAL-KEY
ROBOT_MODEL=robot-llm
ROBOT_VOICE=en_US-lessac-medium
ROBOT_TTS_RATE=22050
ROBOT_MODE=voice
ROBOT_STT_MODEL=small.en
```

```bash
sudo mkdir -p /etc/robot
sudo mv robot.env /etc/robot/robot.env
sudo chmod 600 /etc/robot/robot.env
sudo chown root:root /etc/robot/robot.env
```

---

## 2. Lock performance on boot

`jetson_clocks` doesn't persist. Re‑apply it at boot:

`/etc/systemd/system/jetson-perf.service`:

```ini
[Unit]
Description=Lock Jetson to max performance
After=multi-user.target

[Service]
Type=oneshot
ExecStart=/usr/bin/nvpmodel -m 0
ExecStart=/usr/bin/jetson_clocks
RemainAfterExit=true

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable --now jetson-perf.service
```

---

## 3. LLM server service

If using the **vLLM container**, Docker's `--restart unless-stopped` already auto‑starts it on boot (Docker starts at boot). To manage it explicitly via systemd instead:

`/etc/systemd/system/robot-llm.service`:

```ini
[Unit]
Description=Robot LLM server (vLLM)
After=docker.service jetson-perf.service network-online.target
Requires=docker.service

[Service]
Type=simple
EnvironmentFile=/etc/robot/robot.env
ExecStartPre=-/usr/bin/docker rm -f robot-brain
ExecStart=/usr/bin/docker run --name robot-brain \
  --runtime nvidia --gpus all --ipc=host \
  -p 127.0.0.1:8000:8000 \
  -v /home/YOUR_USER/models:/models \
  vllm/vllm-openai:latest \
    --model /models/Llama-3.1-8B-Instruct \
    --served-model-name robot-llm \
    --quantization fp8 --max-model-len 8192 \
    --gpu-memory-utilization 0.6 \
    --enable-auto-tool-choice --tool-call-parser llama3_json \
    --api-key ${ROBOT_LLM_KEY}
ExecStop=/usr/bin/docker stop robot-brain
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

For **TensorRT‑LLM**, replace `ExecStart` with your `trtllm-serve` command (run inside its container or natively).

---

## 4. Brain service

`/etc/systemd/system/robot-brain.service`:

```ini
[Unit]
Description=Robot brain orchestrator
After=robot-llm.service sound.target
Requires=robot-llm.service

[Service]
Type=simple
User=YOUR_USER
EnvironmentFile=/etc/robot/robot.env
WorkingDirectory=/home/YOUR_USER/robot
ExecStartPre=/bin/bash -c 'until curl -sf -H "Authorization: Bearer $ROBOT_LLM_KEY" $ROBOT_LLM_URL/models; do sleep 2; done'
ExecStart=/usr/bin/python3 /home/YOUR_USER/robot/robot_brain.py
Restart=always
RestartSec=3

[Install]
WantedBy=multi-user.target
```

The `ExecStartPre` curl loop **waits for the LLM to be ready** before starting the brain — avoids a crash loop while the model loads (which can take a minute or two for the first load).

> **Audio under systemd:** services run without a user session, so PulseAudio/PipeWire may not be reachable. Easiest fix is to use ALSA directly (as `aplay` does in our code) and run the brain service as `User=YOUR_USER` with that user in the `audio` group: `sudo usermod -aG audio YOUR_USER`. If you rely on PipeWire, run the brain as a **user service** (`systemctl --user`) with lingering enabled (`loginctl enable-linger YOUR_USER`).

---

## 5. Enable and verify

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now robot-llm.service robot-brain.service

# watch them come up
journalctl -u robot-llm.service -f
journalctl -u robot-brain.service -f
```

Reboot to confirm the whole stack auto‑starts:

```bash
sudo reboot
# after boot, with no login:
systemctl status robot-llm.service robot-brain.service
```

---

## 6. Warm‑up (kill the cold‑start delay)

The first inference after load is slowest. Add a warm‑up request so the *first real* user query is fast. Either bake it into `robot_brain.py` startup:

```python
# at the end of module init, before the loop:
try:
    client.chat.completions.create(model=MODEL, max_tokens=1,
        messages=[{"role":"user","content":"warmup"}])
except Exception:
    pass
```

…or rely on the `ExecStartPre` readiness probe plus this.

---

## 7. Updating models or code

```bash
# new model weights / engine
sudo systemctl restart robot-llm.service
# brain code change
sudo systemctl restart robot-brain.service
```

Keep the old container image/engine until the new one is verified so you can roll back fast.

---

## Checklist

- [ ] `/etc/robot/robot.env` exists, chmod 600
- [ ] `jetson-perf.service` re‑applies MAXN + clocks on boot
- [ ] LLM server auto‑starts and restarts on failure
- [ ] Brain waits for LLM readiness before starting
- [ ] Audio works under systemd (audio group or user service)
- [ ] Survives a full reboot with no keyboard
- [ ] Warm‑up request in place

Next: [10 — Security](10-security.md).
