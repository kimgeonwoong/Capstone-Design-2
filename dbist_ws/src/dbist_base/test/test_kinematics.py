import math
from dbist_base.kinematics import (twist_to_fr_turn, twist_to_motor_rpm,
                                   wrap_delta, OdomIntegrator)

TM = 0.00015707963
L = 0.205


def test_mapping_and_clamp():
    assert twist_to_fr_turn(0.2, 0.0, 100, 20, 1, 1, 60, 60) == (20, 0)
    assert twist_to_fr_turn(5.0, 9.0, 100, 20, 1, 1, 60, 60) == (60, 60)
    assert twist_to_fr_turn(0.2, 0.0, 100, 20, -1, 1, 60, 60) == (-20, 0)


def test_wrap():
    assert wrap_delta(10, 49990) == 20
    assert wrap_delta(49990, 10) == -20
    assert wrap_delta(120, 100) == 20


def test_straight_one_meter():
    o = OdomIntegrator(TM, L)
    o.update(0, 0)
    n = int(1.0 / TM)
    for i in range(1, 11):
        o.update(i * n // 10 % 50000, i * n // 10 % 50000)
    assert abs(o.x - 1.0) < 0.01 and abs(o.y) < 1e-6 and abs(o.th) < 1e-6


def test_spin_in_place_ccw():
    o = OdomIntegrator(TM, L)
    o.update(0, 0)
    # right wheel forward, left backward by pi*L/2 each -> +pi/2 rotation... use small steps
    step = int((math.pi * L / 4) / TM)   # arc per wheel for 90 deg total turn? (dr-dl)/L = pi/2
    o.update(-step % 50000, step)
    assert abs(o.th - math.pi / 2) < 0.02 and abs(o.x) < 0.02


def test_sign_flip():
    o = OdomIntegrator(TM, L, sign_l=-1, sign_r=-1)
    o.update(0, 0)
    o.update(1000, 1000)
    assert o.x < 0


def test_motor_rpm_straight():
    # 0.2 m/s, r=0.065 -> ~29.4 wheel rpm -> ~1470 motor rpm
    l, r = twist_to_motor_rpm(0.204, 0.0, 0.205, 0.065, 50, 1.0, 1, 1, 5000)
    assert l == r and 1490 <= l <= 1510


def test_motor_rpm_spin_and_signs():
    l, r = twist_to_motor_rpm(0.0, 1.0, 0.205, 0.065, 50, 1.0, 1, 1, 5000)
    assert l == -r and r > 0
    l2, r2 = twist_to_motor_rpm(0.0, 1.0, 0.205, 0.065, 50, 1.0, -1, 1, 5000)
    assert l2 == -l and r2 == r


def test_motor_rpm_clamp_keeps_ratio():
    l, r = twist_to_motor_rpm(1.0, 1.0, 0.205, 0.065, 50, 1.0, 1, 1, 1800)
    assert max(abs(l), abs(r)) <= 1800
    assert abs(r / l - (1.0 + 0.1025) / (1.0 - 0.1025)) < 0.01
