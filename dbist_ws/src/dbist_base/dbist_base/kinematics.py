"""Pure math for the differential-drive bridge (no ROS imports, unit-testable)."""
import math


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def twist_to_motor_rpm(v, w, wheel_base, wheel_radius, gear_ratio, rpm_scale,
                       sign_l, sign_r, max_motor_rpm):
    """cmd_vel -> (left, right) MOTOR-shaft rpm for the driver's mode 1.

    Wheel rpm * gear_ratio * rpm_scale. If either side exceeds the limit both are
    scaled down together so the turning radius is preserved.
    """
    vl = v - w * wheel_base / 2.0
    vr = v + w * wheel_base / 2.0
    k = 60.0 / (2.0 * math.pi * wheel_radius) * gear_ratio * rpm_scale
    rl, rr = vl * k, vr * k
    m = max(abs(rl), abs(rr))
    if m > max_motor_rpm > 0:
        s = max_motor_rpm / m
        rl, rr = rl * s, rr * s
    return int(round(rl * sign_l)), int(round(rr * sign_r))


def twist_to_fr_turn(v, w, fr_per_mps, turn_per_radps, sign_fr, sign_turn, max_fr, max_turn):
    """cmd_vel (m/s, rad/s) -> integer (FR, TURN) for the car driver's mode 0."""
    fr = clamp(v * fr_per_mps * sign_fr, -max_fr, max_fr)
    turn = clamp(w * turn_per_radps * sign_turn, -max_turn, max_turn)
    return int(round(fr)), int(round(turn))


def wrap_delta(new, old, wrap=50000):
    """Encoder tick difference with counter wrap-around (same rule as the driver)."""
    d = new - old
    half = wrap // 2
    if d > half:
        d -= wrap
    elif d < -half:
        d += wrap
    return d


class OdomIntegrator:
    """Integrates left/right hall ticks into (x, y, th); starts at the first sample."""

    def __init__(self, tick_meter, wheel_base, sign_l=1, sign_r=1, wrap=50000):
        self.tm, self.L = tick_meter, wheel_base
        self.sl, self.sr, self.wrap = sign_l, sign_r, wrap
        self.x = self.y = self.th = 0.0
        self._last = None

    def update(self, hall_l, hall_r):
        """Returns (dist, dth) of this step."""
        if self._last is None:
            self._last = (hall_l, hall_r)
            return 0.0, 0.0
        dl = wrap_delta(hall_l, self._last[0], self.wrap) * self.sl * self.tm
        dr = wrap_delta(hall_r, self._last[1], self.wrap) * self.sr * self.tm
        self._last = (hall_l, hall_r)
        dist = (dl + dr) / 2.0
        dth = (dr - dl) / self.L
        self.x += dist * math.cos(self.th + dth / 2.0)
        self.y += dist * math.sin(self.th + dth / 2.0)
        self.th += dth
        return dist, dth


def yaw_to_quat(yaw):
    return 0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0)
