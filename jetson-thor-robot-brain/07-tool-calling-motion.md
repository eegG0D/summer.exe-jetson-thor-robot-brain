# 07 — Tool Calling & Motion (Giving It a Body)

Speaking is half a robot brain. The other half is **acting**: the model decides to move, grasp, or look, and your code carries it out safely. We do this with **tool calling** (a.k.a. function calling): the model emits structured JSON requesting an action, your code validates and executes it.

> **Golden rule:** the model *proposes*, your code *disposes*. Every safety limit lives in code, never in the prompt. A prompt is a suggestion; a clamp is a guarantee.

---

## 1. Enable tool calling on the server

vLLM needs the auto tool‑choice flags. The parser depends on the model family:

| Model family | `--tool-call-parser` |
|--------------|----------------------|
| Llama 3.x | `llama3_json` |
| Qwen / Hermes | `hermes` |
| Mistral | `mistral` |

```bash
docker run -d --name robot-brain --restart unless-stopped \
  --runtime nvidia --gpus all --ipc=host -p 127.0.0.1:8000:8000 \
  -v ~/models:/models \
  vllm/vllm-openai:latest \
    --model /models/Llama-3.1-8B-Instruct \
    --served-model-name robot-llm \
    --quantization fp8 \
    --enable-auto-tool-choice \
    --tool-call-parser llama3_json \
    --api-key "$ROBOT_LLM_KEY"
```

(TensorRT‑LLM's `trtllm-serve` supports tool calling for compatible models too; confirm the format for your model.)

---

## 2. Define the robot's "muscles"

Two parts: the **implementations** (what actually moves the robot) and the **schemas** (how the model is told the tools exist).

`robot_actions.py`:

```python
"""Robot action implementations + tool schemas. Replace bodies with real
motor/ROS calls. ALL safety limits live here, not in the prompt."""

# --- hard safety limits ---
MAX_DISTANCE_M = 1.0          # never drive more than 1 m per command
MAX_TURN_DEG   = 180.0
MAX_SPEED      = 0.4          # m/s

def _clamp(v, lo, hi):
    return max(lo, min(hi, v))

# --- implementations (stub: print; swap for motor/ROS commands) ---
def move_forward(distance_m: float, speed: float = 0.2):
    distance_m = _clamp(distance_m, 0.0, MAX_DISTANCE_M)
    speed      = _clamp(speed, 0.0, MAX_SPEED)
    print(f"[MOTOR] forward {distance_m:.2f} m @ {speed:.2f} m/s")
    # e.g. ros_publish_cmd_vel(linear=speed, duration=distance_m/speed)
    return f"moved forward {distance_m:.2f} m"

def turn(degrees: float):
    degrees = _clamp(degrees, -MAX_TURN_DEG, MAX_TURN_DEG)
    print(f"[MOTOR] turn {degrees:.0f}°")
    return f"turned {degrees:.0f} degrees"

def stop():
    print("[MOTOR] STOP")
    return "stopped"

ACTIONS = {"move_forward": move_forward, "turn": turn, "stop": stop}

# --- schemas advertised to the model ---
TOOLS = [
    {"type": "function", "function": {
        "name": "move_forward",
        "description": "Drive the robot forward a short distance in meters.",
        "parameters": {"type": "object",
            "properties": {
                "distance_m": {"type": "number", "description": "0 to 1 meter"},
                "speed": {"type": "number", "description": "optional m/s"}},
            "required": ["distance_m"]}}},
    {"type": "function", "function": {
        "name": "turn",
        "description": "Turn in place. Positive = left, negative = right.",
        "parameters": {"type": "object",
            "properties": {"degrees": {"type": "number"}},
            "required": ["degrees"]}}},
    {"type": "function", "function": {
        "name": "stop",
        "description": "Stop all motion immediately.",
        "parameters": {"type": "object", "properties": {}}}},
]
```

---

## 3. Streaming text + tool calls together

Tool calls also arrive as deltas. We keep speaking any text the model produces, accumulate the tool‑call fragments, and execute when the stream ends. Add to `robot_brain.py`:

```python
import json
from robot_actions import TOOLS, ACTIONS

def think_act_talk(user_text: str, history: list | None = None) -> list:
    history = history or [{"role": "system", "content": SYSTEM_PROMPT}]
    history.append({"role": "user", "content": user_text})

    stream = client.chat.completions.create(
        model=MODEL, stream=True, tools=TOOLS, temperature=0.7, max_tokens=300,
        messages=history,
    )

    buffer, full_reply = "", ""
    tool_calls = {}                  # index -> {"name":..., "args":...}
    for chunk in stream:
        delta = chunk.choices[0].delta

        if delta.content:            # spoken text -> chunk + speak live
            buffer += delta.content
            full_reply += delta.content
            print(delta.content, end="", flush=True)
            while (m := _SENTENCE_END.match(buffer)):
                speak(m.group(1)); buffer = buffer[m.end():]

        for tc in (delta.tool_calls or []):    # accumulate action requests
            slot = tool_calls.setdefault(tc.index, {"name": "", "args": ""})
            if tc.function.name:
                slot["name"] = tc.function.name
            if tc.function.arguments:
                slot["args"] += tc.function.arguments

    if buffer.strip():
        speak(buffer)
    print()

    # execute requested actions (validated inside each implementation)
    for slot in tool_calls.values():
        fn = ACTIONS.get(slot["name"])
        if not fn:
            print(f"[WARN] unknown tool {slot['name']!r}")
            continue
        try:
            args = json.loads(slot["args"] or "{}")
            fn(**args)
        except Exception as e:
            print(f"[ERROR] tool {slot['name']} failed: {e}")

    history.append({"role": "assistant", "content": full_reply})
    return history
```

Swap `think_and_talk` for `think_act_talk` in your loop and the robot now talks **and** moves.

---

## 4. Multi‑turn: act → observe → respond

For reactions that depend on what an action returned ("I moved forward and now see a wall"), loop: append the assistant's tool‑call message, run the tools, append `role:"tool"` results, and call the model again. Cap the rounds so it can't loop forever.

```python
def agentic_turn(user_text, history, max_rounds=4):
    history.append({"role": "user", "content": user_text})
    for _ in range(max_rounds):
        resp = client.chat.completions.create(
            model=MODEL, tools=TOOLS, messages=history)
        msg = resp.choices[0].message
        history.append(msg)
        if not msg.tool_calls:           # no more actions -> speak final answer
            speak(msg.content or "")
            break
        for tc in msg.tool_calls:        # run each requested action
            result = ACTIONS[tc.function.name](**json.loads(tc.function.arguments))
            history.append({"role": "tool", "tool_call_id": tc.id,
                            "content": json.dumps({"result": result})})
    return history
```

Here `result` strings (and any sensor readings you add) feed back into the model's next decision — true perceive‑act‑perceive behavior.

---

## 5. Safety — non‑negotiable

A language model can hallucinate an action. Engineer so a bad call can't hurt anyone:

1. **Clamp every parameter** in code (shown above). Distances, angles, speeds all bounded.
2. **Hardware e‑stop** reachable without the LLM — a physical button or a watchdog that cuts motor power. The brain must never be the only thing that can stop the robot.
3. **Watchdog timeout:** motors stop automatically if no fresh command arrives within N ms (so a crash/hang halts motion).
4. **Allow‑list tools.** Only functions in `ACTIONS` can ever run; unknown names are ignored.
5. **Validate types** before executing; reject malformed JSON.
6. **Rate‑limit** actions so the model can't spam motor commands.
7. **Geofence / sensor gating:** refuse `move_forward` if a proximity sensor says there's an obstacle, regardless of what the model asked.

```python
def move_forward(distance_m, speed=0.2):
    if obstacle_ahead():                 # sensor check overrides the model
        return "blocked: obstacle ahead, did not move"
    ...
```

---

## Checklist

- [ ] Server started with tool‑calling flags
- [ ] `robot_actions.py` with clamped implementations + schemas
- [ ] `think_act_talk` speaks and executes actions
- [ ] Multi‑turn agentic loop works (optional)
- [ ] **Hardware e‑stop + watchdog + sensor gating in place**

Next: [08 — ROS 2 Integration](08-ros2-integration.md) to drive a real robot stack.
