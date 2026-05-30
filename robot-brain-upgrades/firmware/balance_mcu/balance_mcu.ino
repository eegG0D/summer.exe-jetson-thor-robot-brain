/*
 * balance_mcu.ino  --  self-balancing base firmware (reference sketch)
 *
 * Runs the REAL-TIME balance loop on a dedicated microcontroller
 * (Teensy 4.x / STM32 / ESP32). The Jetson Thor ("the brain") only sends
 * high-level velocity setpoints over serial; THIS keeps the robot upright.
 *
 * Matches the protocol in src/balance_base.py:
 *     brain -> MCU :  'V' <float linear m/s> <float angular rad/s>   (LE)
 *                     'E'                                            (e-stop)
 *     MCU  -> brain:  "tilt=.. linvel=.. batt=.. fault=.."  at ~10 Hz
 *
 * THIS IS A REFERENCE SKELETON. You MUST:
 *   - implement readIMU(), readEncoders(), setMotor() for YOUR hardware
 *   - tune the PID gains on a stand / tethered (see guide 05)
 *   - verify the tilt cutoff and command watchdog before free balancing
 *
 * SAFETY (see ../../reference/safety.md):
 *   - Command watchdog: if no setpoint for CMD_TIMEOUT_MS, stop driving.
 *   - Tilt cutoff: if |tilt| > TILT_CUTOFF_DEG, it's falling -> cut motors.
 *   - A hardware e-stop must also cut motor power independently of this code.
 */

#include <Arduino.h>

// ----------------------- tuning constants ------------------------------ //
const float LOOP_HZ        = 200.0;      // balance loop rate (>=100 Hz)
const float DT             = 1.0 / LOOP_HZ;

// Angle PID (keeps tilt at the balance setpoint). TUNE THESE.
float Kp_angle = 18.0, Ki_angle = 0.0, Kd_angle = 0.6;
// Velocity PID (makes the robot track the commanded speed by leaning). TUNE.
float Kp_vel   = 0.05, Ki_vel   = 0.02, Kd_vel   = 0.0;

const float TILT_CUTOFF_DEG = 35.0;      // beyond this it's falling -> cut
const unsigned long CMD_TIMEOUT_MS = 300;// no setpoint -> stop (brain heartbeat)
const float MAX_MOTOR = 1.0;             // normalized motor output clamp

// ----------------------- runtime state --------------------------------- //
float cmd_linear  = 0.0;   // desired m/s   (from brain)
float cmd_angular = 0.0;   // desired rad/s (from brain)
unsigned long last_cmd_ms = 0;
bool faulted = false;

float angle_integral = 0.0, vel_integral = 0.0;
float prev_angle = 0.0, prev_vel = 0.0;
unsigned long last_loop_us = 0;
unsigned long last_report_ms = 0;

// ===================== HARDWARE HOOKS (implement these) ================= //
// Return current tilt angle in DEGREES (0 = upright), forward = positive.
float readTilt() {
  // TODO: read gyro+accel, complementary/Kalman fuse. Placeholder:
  return 0.0;
}
// Return measured forward velocity in m/s (from wheel encoders).
float readVelocity() {
  // TODO: differentiate encoder counts. Placeholder:
  return 0.0;
}
// Drive motors. `base` in [-1,1] forward, `turn` in [-1,1] yaw.
void setMotors(float base, float turn) {
  float left  = constrain(base + turn, -MAX_MOTOR, MAX_MOTOR);
  float right = constrain(base - turn, -MAX_MOTOR, MAX_MOTOR);
  // TODO: write to your motor driver (PWM/dir, VESC, ODrive, etc.)
  (void)left; (void)right;
}
float readBatteryVolts() { return 0.0; /* TODO */ }
// ======================================================================== //

// ----------------------- serial command parser ------------------------- //
// Reads 'V' + two little-endian floats, or 'E'. Non-blocking.
void parseSerial() {
  while (Serial.available() > 0) {
    int c = Serial.peek();
    if (c == 'E') {                 // e-stop
      Serial.read();
      faulted = true;
      cmd_linear = cmd_angular = 0.0;
    } else if (c == 'V') {          // velocity setpoint: 'V' f f
      if (Serial.available() >= 9) {
        Serial.read();              // consume 'V'
        union { uint8_t b[4]; float f; } lin, ang;
        for (int i = 0; i < 4; i++) lin.b[i] = Serial.read();
        for (int i = 0; i < 4; i++) ang.b[i] = Serial.read();
        cmd_linear  = lin.f;
        cmd_angular = ang.f;
        last_cmd_ms = millis();
        faulted = false;            // a fresh valid command clears e-stop
      } else {
        break;                      // wait for the rest of the frame
      }
    } else {
      Serial.read();                // discard junk byte, resync
    }
  }
}

// ----------------------- setup / loop ----------------------------------- //
void setup() {
  Serial.begin(115200);
  last_cmd_ms = millis();
  last_loop_us = micros();
}

void loop() {
  parseSerial();

  // Run the balance loop at a fixed rate.
  if (micros() - last_loop_us < (unsigned long)(1e6 * DT)) return;
  last_loop_us = micros();

  float tilt = readTilt();
  float vel  = readVelocity();

  // ----- safety: command watchdog (brain went silent) -----
  if (millis() - last_cmd_ms > CMD_TIMEOUT_MS) {
    cmd_linear = 0.0;
    cmd_angular = 0.0;             // hold position; keep balancing
  }

  // ----- safety: tilt cutoff (it's falling) -----
  if (fabs(tilt) > TILT_CUTOFF_DEG) {
    faulted = true;
  }
  if (faulted) {
    setMotors(0.0, 0.0);
    angle_integral = vel_integral = 0.0;
  } else {
    // Outer loop: velocity error -> desired lean angle.
    float vel_err = cmd_linear - vel;
    vel_integral += vel_err * DT;
    float desired_angle = Kp_vel * vel_err + Ki_vel * vel_integral
                          + Kd_vel * (vel - prev_vel) / DT;
    prev_vel = vel;

    // Inner loop: angle error -> motor base output.
    float angle_err = desired_angle - tilt;
    angle_integral += angle_err * DT;
    float base = Kp_angle * angle_err + Ki_angle * angle_integral
                 + Kd_angle * (angle_err - prev_angle) / DT;
    prev_angle = angle_err;

    base = constrain(base, -MAX_MOTOR, MAX_MOTOR);
    float turn = constrain(cmd_angular * 0.3, -MAX_MOTOR, MAX_MOTOR);
    setMotors(base, turn);
  }

  // ----- telemetry back to the brain (~10 Hz) -----
  if (millis() - last_report_ms > 100) {
    last_report_ms = millis();
    Serial.print("tilt="); Serial.print(tilt, 1);
    Serial.print(" linvel="); Serial.print(vel, 2);
    Serial.print(" batt="); Serial.print(readBatteryVolts(), 1);
    Serial.print(" fault="); Serial.println(faulted ? 1 : 0);
  }
}
