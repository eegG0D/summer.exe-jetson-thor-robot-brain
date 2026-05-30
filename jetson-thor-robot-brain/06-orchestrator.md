# 06 — The Orchestrator (The Live Brain)

This is the heart of the system. It connects ears → brain → mouth and makes the robot *think and talk live* by streaming.

The core idea: **don't wait for the full answer.** Stream tokens from the LLM, buffer them into sentences, and hand each finished sentence to a TTS worker that plays speech while the model keeps generating.

---

## The streaming principle

```
LLM emits:  "I think"  " the wall"  " is close."  " I'll turn"  " left."
buffer:     I think the wall is close.|   ← complete sentence → SPEAK NOW
            I'll turn left.|                ← complete → SPEAK NOW (after first)
```

The TTS worker plays sentences in order on a background thread, so receiving tokens never blocks on audio, and audio never blocks on tokens. Result: first word out of the speaker in well under a second.

---

## `robot_brain.py`

```python
#!/usr/bin/env python3
"""Streaming robot brain: LLM -> sentence chunker -> TTS -> speaker."""
import os
import re
import queue
import subprocess
import threading

from openai import OpenAI

# --- Config (env-driven so you can swap servers without code changes) ---
API_BASE = os.environ.get("ROBOT_LLM_URL", "http://localhost:8000/v1")
API_KEY  = os.environ["ROBOT_LLM_KEY"]           # required; fail loudly if unset
MODEL    = os.environ.get("ROBOT_MODEL", "robot-llm")
VOICE    = os.environ.get("ROBOT_VOICE", "en_US-lessac-medium")
TTS_RATE = int(os.environ.get("ROBOT_TTS_RATE", "22050"))

SYSTEM_PROMPT = (
    "You are the brain of a small mobile robot. "
    "Speak naturally and briefly, like talking out loud — a few short sentences. "
    "Never use markdown, bullet points, or emoji; everything you say is spoken aloud."
)

client = OpenAI(base_url=API_BASE, api_key=API_KEY)

# --- Shared state: lets the mic mute itself while we talk (see guide 05) ---
speaking = threading.Event()

# --- TTS worker: synthesizes + plays queued sentences, in order ---------
_speech_q: "queue.Queue[str | None]" = queue.Queue()

def _tts_worker():
    while True:
        sentence = _speech_q.get()
        if sentence is None:                 # shutdown signal
            break
        speaking.set()
        piper = subprocess.Popen(
            ["piper", "-m", VOICE, "--output-raw"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        )
        aplay = subprocess.Popen(
            ["aplay", "-r", str(TTS_RATE), "-f", "S16_LE", "-t", "raw", "-"],
            stdin=piper.stdout,
        )
        piper.stdin.write(sentence.encode())
        piper.stdin.close()
        aplay.wait()
        speaking.clear()
        _speech_q.task_done()

threading.Thread(target=_tts_worker, daemon=True).start()

def speak(sentence: str):
    sentence = sentence.strip()
    if sentence:
        _speech_q.put(sentence)

# --- Sentence boundary detection ----------------------------------------
_SENTENCE_END = re.compile(r"(.+?[.!?])(\s|$)")

def think_and_talk(user_text: str, history: list | None = None) -> list:
    """Stream the LLM response, speaking each sentence as it completes."""
    history = history or [{"role": "system", "content": SYSTEM_PROMPT}]
    history.append({"role": "user", "content": user_text})

    stream = client.chat.completions.create(
        model=MODEL, stream=True, temperature=0.7, max_tokens=300,
        messages=history,
    )

    full_reply = ""
    buffer = ""
    for chunk in stream:
        delta = chunk.choices[0].delta.content or ""
        if not delta:
            continue
        buffer += delta
        full_reply += delta
        print(delta, end="", flush=True)            # live transcript to console

        while (m := _SENTENCE_END.match(buffer)):   # flush each full sentence
            speak(m.group(1))
            buffer = buffer[m.end():]

    if buffer.strip():                              # leftover w/o trailing punct
        speak(buffer)
    print()

    history.append({"role": "assistant", "content": full_reply})
    return history

# --- Entry point: text or voice loop ------------------------------------
def text_loop():
    print("Robot brain online (text). Ctrl+C to quit.")
    history = None
    try:
        while True:
            text = input("\nYou: ")
            if text.strip():
                print("Robot: ", end="", flush=True)
                history = think_and_talk(text, history)
    except KeyboardInterrupt:
        _speech_q.put(None)
        print("\nShutting down.")

def voice_loop():
    from robot_ears import listen        # see guide 05
    speak("Robot online. I'm listening.")
    history = None
    while True:
        text = listen()
        if not text:
            continue
        print(f"\nYou: {text}\nRobot: ", end="", flush=True)
        history = think_and_talk(text, history)

if __name__ == "__main__":
    mode = os.environ.get("ROBOT_MODE", "text")
    (voice_loop if mode == "voice" else text_loop)()
```

---

## Run it

Text mode (type to the robot, hear it reply):

```bash
source ~/.robot.env && export ROBOT_LLM_KEY
python3 robot_brain.py
```

Voice mode (full conversation — requires `robot_ears.py` from guide 05):

```bash
ROBOT_MODE=voice python3 robot_brain.py
```

You should hear the robot begin speaking its **first sentence** while it's still generating the rest. That's the live loop working.

---

## How the pieces interact

- **`history`** carries the conversation so the robot remembers context across turns. Trim it if it grows past your context window (keep system prompt + last N turns).
- **`speaking` Event** is imported by `robot_ears.py` to mute the mic during playback (echo prevention, guide 05). Move it to a tiny shared `robot_state.py` if you prefer to avoid a circular import.
- **`max_tokens=300`** caps reply length — short replies are faster and feel more natural spoken. Tune to taste.
- **Sentence regex** is intentionally simple. For abbreviations ("Dr.", "3.14") that falsely trigger a split, switch to a smarter splitter (e.g., a lightweight rule set) — usually unnecessary for short spoken replies.

---

## Memory / context management

To keep latency stable and avoid overflowing the context window:

```python
def trim(history, keep_turns=6):
    sys = history[:1]
    rest = history[1:]
    return sys + rest[-keep_turns*2:]    # 2 messages per turn (user+assistant)
```

Call `history = trim(history)` after each `think_and_talk`.

---

## Adding tools (motion) and ROS

The orchestrator above only talks. To also **act** (drive motors, etc.), extend `think_and_talk` to handle tool‑call deltas — see [07 — Tool Calling & Motion](07-tool-calling-motion.md). To bridge to a real robot framework, see [08 — ROS 2 Integration](08-ros2-integration.md).

---

## Checklist

- [ ] Text mode replies are spoken, first sentence starts fast
- [ ] Voice mode works end‑to‑end (with guide 05)
- [ ] Mic mutes while speaking (no self‑transcription)
- [ ] Conversation context persists across turns
- [ ] Reply length capped for snappy speech

Next: [07 — Tool Calling & Motion](07-tool-calling-motion.md).
