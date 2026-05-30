# 01 — Hardware Setup

Goal: a Thor that's flashed, locked to max performance, can run GPU containers, and can play/record audio.

---

## 1. Flash JetPack

JetPack is NVIDIA's Linux distribution for Jetson (Ubuntu + CUDA + TensorRT + cuDNN + drivers). Thor ships on JetPack 7.x (Ubuntu 24.04, CUDA 13 era).

1. On a **host Ubuntu PC**, install **NVIDIA SDK Manager** from the NVIDIA Developer site.
2. Put the Thor into **recovery mode** (hold the FORCE RECOVERY button while powering on / pressing reset — see your dev‑kit's quick‑start card).
3. Connect Thor to the host via USB‑C.
4. In SDK Manager, select the detected Thor, choose the latest JetPack, and flash. Include "Jetson SDK Components" (CUDA, TensorRT, etc.).
5. Complete the on‑device Ubuntu first‑boot setup (user, network, timezone).

Verify after boot:

```bash
cat /etc/nv_tegra_release      # shows the L4T / JetPack release
nvidia-smi                     # GPU present and driver loaded
sudo apt update && sudo apt -y full-upgrade
sudo reboot
```

> If `nvidia-smi` isn't found, the GPU driver/components didn't install — re‑run SDK Manager's "SDK Components" step targeting the booted device over Ethernet/SSH.

---

## 2. Lock to maximum performance

By default the board manages power dynamically, which adds latency jitter. For a robot brain, pin it to max.

```bash
# List available power modes; mode 0 is the highest (MAXN)
sudo nvpmodel -q
sudo nvpmodel -m 0          # MAXN: all CPU cores + GPU at full power

# Pin clocks to maximum (disables dynamic frequency scaling)
sudo jetson_clocks

# Optional: turn the fan to a fixed profile if you see thermal throttling
sudo jetson_clocks --fan
```

`nvpmodel -m 0` persists across reboots. `jetson_clocks` does **not** — re‑apply it on boot (we do this via systemd in [09 — Deployment](09-deployment.md)).

**Thermals matter.** Sustained LLM inference is hot. Use the dev kit's active cooler, ensure airflow, and watch temps (next step). If you see clocks dropping under load, improve cooling before blaming the model.

---

## 3. Install monitoring (`jtop`)

`jtop` gives you a live dashboard of GPU utilization, memory, power, and temperature — essential while tuning.

```bash
sudo pip3 install -U jetson-stats
sudo systemctl restart jtop.service
# log out and back in, then:
jtop
```

Keep `jtop` open in a second terminal during everything that follows. Watch:
- **GPU%** — should pin high during inference.
- **RAM** — unified memory; model + KV cache + TTS/STT all draw from here.
- **Temp** — if it's near the throttle limit, fix cooling.

---

## 4. Install the container runtime

The cleanest way to run inference servers on Jetson is in NVIDIA containers — they bundle the exact CUDA/TensorRT builds for ARM64 + Tegra, so you avoid dependency hell.

```bash
sudo apt -y install nvidia-container-toolkit docker.io
sudo nvidia-ctk runtime configure --runtime=docker
sudo systemctl restart docker

# run docker without sudo
sudo usermod -aG docker $USER
# log out and back in for the group to take effect
```

Verify the GPU is visible inside a container:

```bash
docker run --rm --runtime nvidia nvidia/cuda:13.0-base nvidia-smi
```

You should see the same GPU info as on the host. If not, re‑run the `nvidia-ctk` step and restart Docker.

> **`jetson-containers` helper:** NVIDIA/community maintain the `jetson-containers` project, which auto‑selects image tags matching your JetPack. We use it in [03 — TensorRT‑LLM](03-tensorrt-llm.md). Install now if you like:
> ```bash
> git clone https://github.com/dusty-nv/jetson-containers
> bash jetson-containers/install.sh
> ```

---

## 5. Audio: speaker and microphone

### List devices

```bash
aplay -l       # playback (speaker) devices
arecord -l     # capture (mic) devices
```

Note the **card** and **device** numbers for each.

### Test the speaker

```bash
speaker-test -t wav -c 2     # Ctrl+C to stop
# or generate and play a tone
aplay /usr/share/sounds/alsa/Front_Center.wav
```

### Test the microphone

```bash
# record 3 seconds, then play it back
arecord -d 3 -f cd /tmp/mic-test.wav
aplay /tmp/mic-test.wav
```

### Set defaults (optional but convenient)

If you have multiple devices, set the default card so apps "just work". Create/edit `~/.asoundrc`:

```
pcm.!default { type hw card 1 }
ctl.!default { type hw card 1 }
```

Replace `1` with your device's card number from `aplay -l` / `arecord -l`.

> **USB mic arrays** (e.g., ReSpeaker) often include hardware noise/echo handling — worth it for a robot that hears itself. See echo handling in [05 — Voice Input](05-stt-voice-input.md).

---

## 6. Storage and swap (optional)

LLM weights are large (an 8B FP8 model is ~8 GB; engines and caches add more). If your eMMC/SD is tight, mount an NVMe SSD and store models there.

```bash
# example: models live on an NVMe mounted at /mnt/nvme
mkdir -p /mnt/nvme/models
ln -s /mnt/nvme/models ~/models
```

Thor has plenty of RAM, so swap is rarely needed for inference, but if you run many services, a modest zram swap helps:

```bash
sudo apt -y install zram-config
```

---

## Checklist before moving on

- [ ] `nvidia-smi` works on host and inside a container
- [ ] `nvpmodel -m 0` set; `jetson_clocks` applied
- [ ] `jtop` running in a spare terminal
- [ ] Speaker plays a test sound
- [ ] Mic records and plays back clearly
- [ ] `~/models` exists (symlinked to fast storage if needed)

Next: [02 — LLM Server](02-llm-server.md).
