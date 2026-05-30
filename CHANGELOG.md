# Changelog

All notable additions to the Jetson Thor Robot Brain project. Dates are
ISO-8601. This is documentation/code for a build guide, not a released package,
so versions are milestones rather than semver releases.

## [Unreleased]

### Added — robot brain upgrades: tooling & deployment (2026-05-29)
- `robot-brain-upgrades/src/requirements.txt` — Python deps with notes on the
  four non-pip installs (pyzed, ReSpeaker `tuning.py`, rclpy, GPIO libs).
- `robot-brain-upgrades/src/flight_authorization.py` — physical arm-switch / RC
  flight interlock (Jetson.GPIO or libgpiod), **default-deny** on any error.
  Wired into `drone_control.py` via auto-import.
- `robot-brain-upgrades/deploy/robot-brain-upgraded.service` — systemd unit
  adding device groups, `PYTHONPATH`, arm-switch env, and LLM-readiness probe.
- `robot-brain-upgrades/firmware/balance_mcu/balance_mcu.ino` — reference
  balance-loop firmware (cascaded velocity→angle PID, command watchdog, tilt
  cutoff) matching the `balance_base.py` serial protocol.
- `robot-brain-upgrades/firmware/balance_mcu/platformio.ini` — build configs
  for Teensy 4.0/4.1, ESP32, STM32F411.
- `robot-brain-upgrades/firmware/README.md` — firmware build/flash/tuning guide.
- `robot-brain-upgrades/reference/power-tree.txt` — ASCII power/wiring diagram.
- `robot-brain-upgrades/reference/qgc-failsafe-checklist.md` — QGroundControl
  setup & failsafe checklist for the X500 v2.
- Top-level `README.md` and this `CHANGELOG.md`.

### Added — robot brain upgrades: hardware guides + source (2026-05-29)
- `robot-brain-upgrades/` — guides for five upgrades:
  - `01-vision-zed-2i.md` — ZED 2i stereo camera (depth, detection, SLAM).
  - `02-audio-respeaker.md` — ReSpeaker Mic Array v2.0 (beamforming, AEC, DOA).
  - `03-limbs-servos.md` — X08H V6.0 micro servos via PCA9685.
  - `04-mobility-px4-x500.md` — PX4 X500 v2 drone (MAVLink/MAVSDK, brain/reflexes
    split).
  - `05-self-balancing-base.md` — build-from-parts vs hoverboard, inverted
    pendulum control.
- `robot-brain-upgrades/reference/planning-bom.md` — BOM, port/power/weight/
  thermal budget.
- `robot-brain-upgrades/reference/safety.md` — unified 3-layer e-stop discipline.
- `robot-brain-upgrades/src/` — runnable modules: `zed_perception.py`,
  `respeaker_doa.py`, `robot_limbs.py`, `drone_control.py`, `balance_base.py`,
  and `robot_upgrades.py` (registers all as brain tools; skips missing hardware;
  adds a vision-gated `move_forward`).

### Added — core robot brain (2026-05-29)
- `jetson-thor-robot-brain/` — 13 guides (00–12) covering:
  overview/architecture, hardware setup, the LLM server (vLLM/Ollama),
  TensorRT-LLM for max speed, the TTS engine (Piper/Riva), STT voice input
  (faster-whisper + VAD), the streaming orchestrator, tool calling & motion
  safety, ROS 2 integration, deployment/autostart, security, latency tuning,
  and troubleshooting.
- `jetson-thor-robot-brain/reference/` — glossary, final repo layout,
  quick-reference command card.

### Notes
- Code targets documented SDK/firmware APIs; exact flags/symbols drift between
  versions. The standalone `python3 <file>.py` device tests are the real
  verification on actual hardware.
- The balance-MCU sketch is a reference skeleton with hardware stubs to
  implement and gains to tune.
- Drone flight is the highest-risk component: props-off testing, a live RC
  override, the physical arm interlock, and local regulations are mandatory.
