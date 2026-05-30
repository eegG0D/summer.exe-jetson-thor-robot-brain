# Reference — Final Repo Layout

Suggested file/folder structure once you've built everything. The Python lives in `~/robot/`; system config lives where systemd expects it.

```
~/robot/                        # application code
├── robot_brain.py              # orchestrator: LLM stream -> sentence chunk -> TTS (guide 06)
├── robot_ears.py               # STT: mic -> VAD -> whisper (guide 05)
├── robot_state.py              # shared `speaking` Event (echo gating)
├── robot_actions.py            # tool implementations + TOOLS schemas (guide 07)
├── robot_ros_bridge.py         # ROS 2 bridge (guide 08, optional)
├── requirements.txt            # python deps
└── .gitignore

~/models/                       # model weights (symlink to NVMe if needed)
└── Llama-3.1-8B-Instruct/

~/engines/                      # TensorRT-LLM engines (guide 03, optional)
└── llama3-engine/

/etc/robot/
└── robot.env                   # secrets + config, chmod 600 (guide 09/10)

/etc/systemd/system/
├── jetson-perf.service         # MAXN + jetson_clocks on boot (guide 09)
├── robot-llm.service           # LLM server (guide 09)
└── robot-brain.service         # orchestrator (guide 09)
```

---

## `robot_state.py`

Tiny shared module so `robot_brain.py` and `robot_ears.py` agree on when the robot is speaking (echo gating) without a circular import.

```python
import threading
speaking = threading.Event()
```

`robot_brain.py`'s TTS worker does `speaking.set()` / `speaking.clear()`; `robot_ears.py` checks `speaking.is_set()` to skip frames.

---

## `requirements.txt`

```
openai>=1.0
faster-whisper
sounddevice
webrtcvad
numpy
piper-tts
# rclpy is provided by the ROS 2 apt install, not pip
```

Install:

```bash
pip3 install -r requirements.txt
```

---

## `.gitignore`

```
*.env
.env
robot.env
__pycache__/
*.pyc
models/
engines/
*.wav
logs/
```

Never commit the env file or anything containing the API key.

---

## Module dependency graph

```
robot_brain.py ──imports──▶ robot_state.py
      │                          ▲
      ├──imports──▶ robot_ears.py┘   (voice mode)
      └──imports──▶ robot_actions.py
                          │
                          └──imports──▶ robot_ros_bridge.py  (if ROS)
```

`robot_brain.py` is the only entry point. Run it in text or voice mode via the `ROBOT_MODE` env var.
