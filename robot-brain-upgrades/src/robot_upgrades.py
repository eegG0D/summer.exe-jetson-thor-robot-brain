#!/usr/bin/env python3
"""Integration glue: register all upgrade hardware as brain tools.

Import this from the base orchestrator (robot_brain.py) AFTER it defines
ACTIONS and TOOLS. It conditionally wires up whatever hardware is present --
each subsystem is optional, so a missing camera/mic/servo board won't crash
the brain; that capability is just skipped (and logged).

Usage in robot_brain.py:
    from robot_actions import ACTIONS, TOOLS
    import robot_upgrades
    robot_upgrades.register(ACTIONS, TOOLS)

Every tool here goes through code-level clamps / sensor gating (see the
individual modules and ../reference/safety.md). The model proposes; this
layer disposes.
"""
import math


def _try(label, fn):
    """Run a registration step, logging and swallowing failures so one
    missing device doesn't take down the others."""
    try:
        fn()
        print(f"[upgrades] enabled: {label}")
    except Exception as e:  # hardware/SDK/import may be absent
        print(f"[upgrades] skipped {label}: {e}")


def register(ACTIONS: dict, TOOLS: list):
    vision = {"obj": None}
    audio = {"obj": None}

    # ---------------- Vision: ZED 2i ---------------------------------- #
    def _vision():
        from zed_perception import ZedPerception
        vision["obj"] = ZedPerception()

        def look():
            return vision["obj"].describe()

        ACTIONS["look"] = look
        TOOLS.append({"type": "function", "function": {
            "name": "look",
            "description": "Look around and describe nearby objects and "
                           "their distances and directions.",
            "parameters": {"type": "object", "properties": {}}}})
    _try("ZED 2i vision (look)", _vision)

    # ---------------- Hearing: ReSpeaker DOA -------------------------- #
    def _audio():
        from respeaker_doa import ReSpeaker
        audio["obj"] = ReSpeaker()

        def face_speaker():
            rel = audio["obj"].direction_relative()  # [-180,180], + = left
            if "turn" in ACTIONS:
                return ACTIONS["turn"](rel)
            return f"speaker is {rel:+.0f} deg (no turn action available)"

        ACTIONS["face_speaker"] = face_speaker
        TOOLS.append({"type": "function", "function": {
            "name": "face_speaker",
            "description": "Turn the robot to face whoever just spoke.",
            "parameters": {"type": "object", "properties": {}}}})
    _try("ReSpeaker DOA (face_speaker)", _audio)

    # ---------------- Limbs: servos via PCA9685 ----------------------- #
    def _limbs():
        from robot_limbs import set_joint, center_all
        center_all()

        def look_direction(pan: float, tilt: float = 90.0):
            set_joint("neck_pan", pan)
            set_joint("neck_tilt", tilt)
            return f"looking at pan {pan:.0f}, tilt {tilt:.0f}"

        def grip(close: bool):
            return set_joint("gripper", 10 if close else 80)

        ACTIONS["look_direction"] = look_direction
        ACTIONS["grip"] = grip
        TOOLS.extend([
            {"type": "function", "function": {
                "name": "look_direction",
                "description": "Aim the head/camera. pan 0=right..180=left, "
                               "tilt 45=down..135=up.",
                "parameters": {"type": "object", "properties": {
                    "pan": {"type": "number"},
                    "tilt": {"type": "number"}},
                    "required": ["pan"]}}},
            {"type": "function", "function": {
                "name": "grip",
                "description": "Open or close the gripper.",
                "parameters": {"type": "object", "properties": {
                    "close": {"type": "boolean"}},
                    "required": ["close"]}}},
        ])
    _try("servo limbs (look_direction, grip)", _limbs)

    # ---------------- Vision-gated motion override -------------------- #
    # If both vision and a move_forward action exist, wrap move_forward so it
    # refuses to drive into a close obstacle, no matter what the model asks.
    def _gate():
        if vision["obj"] is None or "move_forward" not in ACTIONS:
            raise RuntimeError("vision or move_forward unavailable")
        inner = ACTIONS["move_forward"]

        def gated_move_forward(distance_m: float, speed: float = 0.2):
            v = vision["obj"]
            if not v.is_healthy():
                return "blocked: vision unhealthy, refusing to move (fail safe)"
            if v.nearest_distance() < 0.5:
                return "blocked: obstacle within 0.5 m"
            return inner(distance_m, speed)

        ACTIONS["move_forward"] = gated_move_forward
    _try("vision-gated move_forward", _gate)

    return ACTIONS, TOOLS


if __name__ == "__main__":
    # Smoke test without the full brain: build empty registries and register.
    actions, tools = {}, []
    register(actions, tools)
    print("\nRegistered actions:", sorted(actions))
    print("Registered tools:", [t["function"]["name"] for t in tools])
