# 12 — Troubleshooting

Symptom → likely cause → fix. Grouped by subsystem.

---

## GPU / drivers

**`nvidia-smi` not found or GPU missing**
- JetPack SDK components didn't install. Re‑run NVIDIA SDK Manager's "SDK Components" step against the booted device. Reboot.

**GPU not visible inside Docker**
- `docker run --rm --runtime nvidia nvidia/cuda:13.0-base nvidia-smi` fails.
- Re‑run `sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker`. Confirm you pass `--runtime nvidia --gpus all`.

**Random slowdowns under load**
- Thermal throttling. Open `jtop`, watch temp/clocks. Improve cooling/airflow; ensure the active fan runs (`sudo jetson_clocks --fan`). Confirm `nvpmodel -m 0`.

---

## LLM server

**Container exits immediately / OOM**
- Model too big for available unified memory alongside everything else.
- Lower `--gpu-memory-utilization`, use FP8/INT4, reduce `--max-model-len`, or pick a smaller model. Check `docker logs robot-brain`.

**Server takes minutes to start**
- Normal on first load (weights → GPU). The readiness probe in [09](09-deployment.md) handles this. Add a warm‑up request.

**401 Unauthorized on every call**
- Key mismatch. Confirm the client's `ROBOT_LLM_KEY` exactly equals the server's `--api-key`. Re‑`source` the env file; restart both services after changing the key.

**404 / "model not found"**
- The `model` field in requests must match `--served-model-name` (we use `robot-llm`). Check `GET /v1/models`.

**Tool calls never happen**
- Server missing `--enable-auto-tool-choice --tool-call-parser <family>`. Use the parser matching your model (`llama3_json` for Llama 3.x). Confirm you pass `tools=TOOLS` in the request.

**Tool‑call JSON is malformed / args empty**
- Wrong parser for the model family, or you're not accumulating streamed `tool_calls` fragments by index. See the accumulation loop in [07](07-tool-calling-motion.md).

---

## TTS (voice out)

**No sound at all**
- `aplay -l` lists devices? Test `speaker-test -t wav -c 2`. Set the default card in `~/.asoundrc`. Under systemd, ensure the service user is in the `audio` group (`sudo usermod -aG audio YOUR_USER`).

**Chipmunk / deep / garbled voice**
- Sample‑rate mismatch. Match `aplay -r` to the voice's actual rate (in the voice's `.onnx.json`). Most Piper medium voices are 22050 Hz.

**Crackle / stutter / underruns**
- CPU starved (Piper is CPU‑bound). Confirm MAXN/clocks. Consider a lower‑quality voice or move to Riva (GPU).

**Long pause before first word**
- Not streaming, or chunking by paragraph not sentence. Verify the sentence regex flushes on `.`/`!`/`?` and that `speak()` is called mid‑stream ([06](06-orchestrator.md)).

---

## STT (voice in)

**Transcribes nothing / cuts off early**
- VAD too aggressive or `SILENCE_MS` too low. Lower VAD aggressiveness (`webrtcvad.Vad(1)`), raise `SILENCE_MS`. Confirm mic at 16 kHz mono.

**Transcribes the robot's own voice (feedback loop)**
- Echo. Implement mic‑muting while speaking via the `speaking` Event ([05](05-stt-voice-input.md)), and/or enable AEC / use a mic array.

**Slow transcription**
- Model too large. Use `small.en`/`base.en`, `beam_size=1`, `compute_type="float16"`, `device="cuda"`.

**`cuda` errors loading whisper**
- CTranslate2/CUDA mismatch. Reinstall `faster-whisper` matching your CUDA, or run STT on CPU (`device="cpu"`, slower) to isolate.

---

## Orchestrator

**`KeyError: 'ROBOT_LLM_KEY'`**
- Env not loaded. `source ~/.robot.env && export ROBOT_LLM_KEY` (or rely on systemd `EnvironmentFile`).

**Robot speaks the whole reply at once, late**
- You're awaiting the full completion. Ensure `stream=True` and per‑sentence `speak()`.

**Sentences spoken out of order or overlapping**
- Multiple TTS processes. The single worker thread + queue serializes playback; don't call `aplay` directly elsewhere.

**Replies too long / rambling**
- Lower `max_tokens`; strengthen the "few short sentences" system prompt.

**Context grows, latency creeps up**
- Trim history (keep system + last N turns), reduce `--max-model-len`.

---

## ROS 2

**Robot doesn't move on tool calls**
- `ros2 topic echo /cmd_vel` — are commands published? If yes, the base driver isn't subscribed or expects a different topic/type. If no, the bridge isn't running/spinning.

**Robot keeps moving / won't stop**
- Watchdog not firing or duration logic wrong. Verify the 0.1 s watchdog publishes a zero `Twist` after 0.5 s of silence, and `drive()` publishes `Twist()` at the end. Test with wheels off the ground.

**`rclpy` import errors**
- `source /opt/ros/<distro>/setup.bash` before running, and in the systemd unit's environment.

---

## Deployment

**Services don't start on boot**
- `systemctl status` / `journalctl -u <svc>`. Check `EnvironmentFile` path, `User=`, and `Requires=`/`After=` ordering. Confirm `enable`d.

**Brain crash‑loops at boot**
- Starting before the LLM is ready. Ensure the `ExecStartPre` curl readiness loop is present ([09](09-deployment.md)).

**No audio under systemd**
- Session/audio server not available. Use ALSA directly (as our code does) with the user in `audio` group, or run the brain as a user service with `loginctl enable-linger`.

---

## General method

When stuck, **bisect the pipeline**:
1. `curl` the LLM directly — is the brain even responding?
2. Pipe text through Piper manually — does audio work alone?
3. Run `robot_ears.py` alone — does STT work alone?
4. Run the orchestrator in text mode — isolate from STT.
5. Add tools/ROS last.

Test each stage in isolation before blaming the integration. Most "the robot is broken" reports are one stage misconfigured.

See also: [11 — Latency Tuning](11-latency-tuning.md) for performance issues, [10 — Security](10-security.md) for auth/network.
