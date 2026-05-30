# 08 — ROS 2 Integration

Most real robots run **ROS 2** (Robot Operating System 2): a middleware of nodes that publish/subscribe to topics, expose services, and run actions. This guide bridges the brain's tool calls to a ROS 2 robot so `move_forward` and `turn` actually drive hardware, and so the brain can *perceive* by subscribing to sensor topics.

> If your robot isn't ROS‑based, skip this — keep using direct motor calls in `robot_actions.py` ([07](07-tool-calling-motion.md)). The brain doesn't care how the muscles are wired.

---

## Concepts in 30 seconds

- **Node** — a process that does one job (e.g., a motor driver, the brain bridge).
- **Topic** — a named stream of messages. Publish to command, subscribe to perceive.
- **`/cmd_vel`** — the conventional topic for velocity commands (`geometry_msgs/Twist`: linear + angular). Most mobile bases listen on it.
- **Service / Action** — request/response and long‑running goals (e.g., "navigate to X").

The brain becomes a ROS node that **publishes** velocity commands (acting) and **subscribes** to sensor topics (perceiving).

---

## 1. Install ROS 2

Use the ROS 2 distribution matching your Ubuntu (Thor's JetPack 7 is Ubuntu 24.04 → ROS 2 Jazzy). NVIDIA also ships **Isaac ROS** containers optimized for Jetson if you want GPU‑accelerated perception.

```bash
# follow docs.ros.org for the apt setup for your distro, then:
sudo apt -y install ros-jazzy-ros-base python3-rclpy
source /opt/ros/jazzy/setup.bash
```

Verify:

```bash
ros2 topic list          # should run without error
```

---

## 2. A ROS bridge for robot actions

Replace the stub bodies in `robot_actions.py` with calls into a ROS node. Here's a self‑contained bridge that publishes to `/cmd_vel` and tracks the latest obstacle reading.

`robot_ros_bridge.py`:

```python
"""Bridges brain tool calls <-> ROS 2 topics."""
import math
import threading
import time

import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist
from sensor_msgs.msg import Range          # example proximity sensor

MAX_SPEED = 0.4        # m/s, hard cap
MAX_TURN_RATE = 1.0    # rad/s

class RobotBridge(Node):
    def __init__(self):
        super().__init__("robot_brain_bridge")
        self.cmd_pub = self.create_publisher(Twist, "/cmd_vel", 10)
        self.create_subscription(Range, "/proximity", self._on_range, 10)
        self._nearest = float("inf")
        # watchdog: stop if no command in 0.5 s
        self._last_cmd = time.time()
        self.create_timer(0.1, self._watchdog)

    def _on_range(self, msg):
        self._nearest = msg.range

    def _watchdog(self):
        if time.time() - self._last_cmd > 0.5:
            self.cmd_pub.publish(Twist())          # zero velocity = stop

    def obstacle_ahead(self, threshold=0.3):
        return self._nearest < threshold

    def drive(self, linear, angular, duration):
        linear  = max(-MAX_SPEED, min(MAX_SPEED, linear))
        angular = max(-MAX_TURN_RATE, min(MAX_TURN_RATE, angular))
        t = Twist()
        t.linear.x = linear
        t.angular.z = angular
        end = time.time() + duration
        while time.time() < end:
            self.cmd_pub.publish(t)
            self._last_cmd = time.time()
            time.sleep(0.05)
        self.cmd_pub.publish(Twist())              # stop at the end

# --- spin ROS in a background thread so the brain stays responsive ---
_bridge: RobotBridge | None = None

def start_ros():
    global _bridge
    rclpy.init()
    _bridge = RobotBridge()
    threading.Thread(target=rclpy.spin, args=(_bridge,), daemon=True).start()
    return _bridge
```

Now rewrite `robot_actions.py` to use it:

```python
from robot_ros_bridge import start_ros
import math

_bridge = start_ros()

def move_forward(distance_m: float, speed: float = 0.2):
    if _bridge.obstacle_ahead():
        return "blocked: obstacle ahead, did not move"
    distance_m = max(0.0, min(1.0, distance_m))
    speed = max(0.05, min(0.4, speed))
    _bridge.drive(linear=speed, angular=0.0, duration=distance_m / speed)
    return f"moved forward {distance_m:.2f} m"

def turn(degrees: float):
    degrees = max(-180.0, min(180.0, degrees))
    rate = 0.8                                   # rad/s
    rad = math.radians(degrees)
    _bridge.drive(linear=0.0,
                  angular=math.copysign(rate, rad),
                  duration=abs(rad) / rate)
    return f"turned {degrees:.0f} degrees"

def stop():
    _bridge.drive(0.0, 0.0, 0.0)
    return "stopped"

ACTIONS = {"move_forward": move_forward, "turn": turn, "stop": stop}
# TOOLS schemas unchanged from guide 07
```

The brain's orchestrator code is untouched — it still just calls `ACTIONS[name](**args)`.

---

## 3. Perception: feeding sensors into the brain

Two ways to give the model awareness of the world:

**(a) On demand via a tool.** Add a `look()` / `get_surroundings()` tool that returns the latest sensor summary. The model calls it when it wants to know.

```python
def get_surroundings():
    d = _bridge._nearest
    return f"nearest obstacle {d:.2f} m ahead" if d < 5 else "path is clear"
```

**(b) Proactively in the prompt.** Before each turn, inject a fresh sensor summary as a system/user message so the model always reasons with current state:

```python
history.append({"role": "system",
                "content": f"[sensors] {get_surroundings()}"})
```

For cameras, run perception (object detection, VLM captioning) as a separate node — Isaac ROS provides GPU‑accelerated pipelines — and feed a text summary or, with a vision‑language model, the image itself.

---

## 4. Running it all

```bash
source /opt/ros/jazzy/setup.bash
source ~/.robot.env && export ROBOT_LLM_KEY

# in one terminal: your robot's base driver (publishes odom, listens /cmd_vel)
ros2 launch your_robot bringup.launch.py

# in another: the brain
ROBOT_MODE=voice python3 robot_brain.py
```

Watch the bridge work:

```bash
ros2 topic echo /cmd_vel        # see velocity commands as the robot decides to move
```

---

## Safety in ROS context

Everything from [07 — Safety](07-tool-calling-motion.md) still applies, plus:

- The **watchdog timer** (above) stops the robot if the brain hangs or crashes — critical.
- Keep a **separate, higher‑priority safety node** (e.g., emergency stop on `/cmd_vel` override, bumper/LIDAR cutoff) that the LLM cannot bypass.
- Test with wheels off the ground first.

---

## Checklist

- [ ] ROS 2 installed and `ros2 topic list` works
- [ ] Bridge publishes to `/cmd_vel`, robot base responds
- [ ] Watchdog stops the robot on silence
- [ ] Sensor data reaches the model (tool or prompt injection)
- [ ] Independent safety/e‑stop path verified
- [ ] First tests done with wheels off the ground

Next: [09 — Deployment & Autostart](09-deployment.md).
