import math
import numpy as np
import pytest
from dbist_mapper.projection import Camera, GroundProjector, Mount, planar_pose, quat_to_matrix, rot_z

CAM = Camera.from_fov(640, 480, 60.0)
ID = planar_pose(0, 0, 0)


def proj(z=0.30, pitch=30.0, **kw):
    return GroundProjector(CAM, Mount(z=z, pitch_deg=pitch), bottom_margin_px=0, **kw)


def test_center_pixel_distance_matches_geometry():
    # 렌즈 높이 0.3 m, 30도 아래를 보면 시선 중심은 0.3/tan30 앞에 닿는다
    h = proj().locate_pixel(320, 240, ID)
    assert h.ok and h.forward == pytest.approx(0.3 / math.tan(math.radians(30)), abs=1e-6)
    assert h.left == pytest.approx(0.0, abs=1e-9)


def test_horizontal_camera_never_hits_ground_at_center():
    assert proj(pitch=0).locate_pixel(320, 240, ID).reason == "above_horizon"


def test_pixel_below_center_is_closer_and_above_is_farther():
    p = proj()
    c, low, high = p.locate_pixel(320, 240, ID), p.locate_pixel(320, 400, ID), p.locate_pixel(320, 150, ID)
    assert low.forward < c.forward < high.forward


def test_left_right_sign():
    p = proj()
    assert p.locate_pixel(100, 300, ID).left > 0     # 사진 왼쪽 = 로봇 왼쪽(+)
    assert p.locate_pixel(540, 300, ID).left < 0     # 사진 오른쪽 = 오른쪽(-)
    a, b = p.locate_pixel(100, 300, ID), p.locate_pixel(540, 300, ID)
    assert a.left == pytest.approx(-b.left, rel=0.02)  # 중앙(320) 기준 대칭


def test_known_geometry_vertical_angle():
    # 세로 픽셀 v의 시선은 중심에서 atan((v-cy)/fy)만큼 더 아래 -> 바닥 거리 = z / tan(pitch + that)
    v = 400
    ang = math.radians(30) + math.atan((v - CAM.cy) / CAM.fy)
    assert proj().locate_pixel(320, v, ID).forward == pytest.approx(0.3 / math.tan(ang), abs=1e-6)


def test_robot_pose_in_map():
    # 로봇이 지도에서 (2, 1)에 있고 y축(북) 방향을 본다(yaw=90도): 앞쪽 거리가 지도 y로, 왼쪽은 지도 -x로 간다
    pose = planar_pose(2.0, 1.0, math.radians(90))
    h = proj().locate_pixel(100, 300, pose)
    base = proj().locate_pixel(100, 300, ID)
    assert h.x == pytest.approx(2.0 - base.left, abs=1e-9)
    assert h.y == pytest.approx(1.0 + base.forward, abs=1e-9)
    assert h.forward == pytest.approx(base.forward) and h.left == pytest.approx(base.left)


def test_mount_offsets_and_yaw():
    p = GroundProjector(CAM, Mount(x=0.15, z=0.30, pitch_deg=30), bottom_margin_px=0)
    assert p.locate_pixel(320, 240, ID).forward == pytest.approx(0.15 + 0.3 / math.tan(math.radians(30)), abs=1e-6)
    py = GroundProjector(CAM, Mount(z=0.30, pitch_deg=30, yaw_deg=20), bottom_margin_px=0)
    h = py.locate_pixel(320, 240, ID)  # 카메라를 왼쪽으로 20도 돌렸으니 정면 시선은 왼쪽으로 간다
    assert h.left > 0 and math.degrees(math.atan2(h.left, h.forward)) == pytest.approx(20.0, abs=1e-6)


def test_tilted_ground_plane_z_of_robot_is_ignored_but_t_height_used():
    # 지도에서 로봇 위치 z가 0이 아니어도(R,t 전체 변환) 교차는 지도 z=0 평면
    pose = (rot_z(0.3), np.array([1.0, 2.0, 0.0]))
    assert proj().locate_pixel(320, 300, pose).ok


def test_distortion_roundtrip():
    cam = Camera(480, 480, 322, 238, dist=(-0.25, 0.08, 0.001, -0.0005, 0.0))
    for pt in [(10, 20), (600, 400), (320, 240), (50, 450), (630, 30)]:
        x, y = cam.undistort(*pt)
        u, v = cam.project(np.array([x, y, 1.0]))
        assert (u, v) == pytest.approx(pt, abs=1e-6)


def test_distortion_changes_result_vs_ideal():
    ideal = GroundProjector(Camera(480, 480, 320, 240), Mount(z=0.3, pitch_deg=30), bottom_margin_px=0)
    barrel = GroundProjector(Camera(480, 480, 320, 240, dist=(-0.3, 0, 0, 0, 0)), Mount(z=0.3, pitch_deg=30), bottom_margin_px=0)
    assert abs(ideal.locate_pixel(40, 100, ID).left - barrel.locate_pixel(40, 100, ID).left) > 1e-3


def test_too_far_and_d_max():
    h = GroundProjector(CAM, Mount(z=0.3, pitch_deg=5), d_max=2.0, bottom_margin_px=0).locate_pixel(320, 240, ID)
    assert not h.ok and h.reason == "too_far" and h.distance > 2.0


def test_box_contact_is_bottom_center_and_cut_off():
    p = GroundProjector(CAM, Mount(z=0.3, pitch_deg=30), bottom_margin_px=4)
    assert p.box_contact_pixel(100, 200, 40, 60) == (120.0, 260.0)
    assert p.locate_box((100, 200, 40, 60), ID).ok
    assert p.locate_box((100, 430, 40, 50), ID).reason == "cut_off"   # 하단이 480(사진 끝)


def test_quaternion_matrix():
    q = (0.0, 0.0, math.sin(0.4), math.cos(0.4))   # z축 0.8 rad
    assert np.allclose(quat_to_matrix(*q), rot_z(0.8), atol=1e-12)
    assert np.allclose(quat_to_matrix(0, 0, 0, 1), np.eye(3))


def test_from_fov_focal_length():
    assert Camera.from_fov(640, 480, 90).fx == pytest.approx(320.0)
