"""탐지 박스 -> 지도 좌표 변환 (설계도 A. 좌표 변환). ROS 없이 동작하는 순수 계산입니다.

가정: 쓰레기는 평평한 바닥 위에 있고, 박스 하단 중심이 바닥에 닿은 점(접지점)입니다.
순서: 접지점 픽셀 (u, v) -> 왜곡 보정 -> 카메라 시선 방향 -> 로봇/지도 좌표계로 변환 -> 바닥 평면(z=0)과 교차.

좌표계: base_link = x 앞, y 왼쪽, z 위 (원점은 바퀴축 중심의 바닥). 카메라 광학 좌표계 = x 오른쪽, y 아래, z 앞.
"""
from dataclasses import dataclass
import math
import numpy as np


class Camera:
    """핀홀 카메라 + Brown-Conrady 왜곡 (OpenCV와 같은 k1, k2, p1, p2, k3)."""

    def __init__(self, fx, fy, cx, cy, dist=(0.0, 0.0, 0.0, 0.0, 0.0), width=640, height=480):
        self.fx, self.fy, self.cx, self.cy = float(fx), float(fy), float(cx), float(cy)
        d = list(dist) + [0.0] * (5 - len(dist))
        self.k1, self.k2, self.p1, self.p2, self.k3 = (float(v) for v in d[:5])
        self.width, self.height = int(width), int(height)

    @classmethod
    def from_fov(cls, width, height, hfov_deg):
        """보정 전 임시값: 가로 화각만 알 때 (정사각 픽셀, 주점은 중앙). 실제 보정값으로 꼭 교체하세요."""
        fx = (width / 2.0) / math.tan(math.radians(hfov_deg) / 2.0)
        return cls(fx, fx, width / 2.0, height / 2.0, width=width, height=height)

    def _distort(self, x, y):
        r2 = x * x + y * y
        radial = 1.0 + self.k1 * r2 + self.k2 * r2 ** 2 + self.k3 * r2 ** 3
        dx = 2.0 * self.p1 * x * y + self.p2 * (r2 + 2.0 * x * x)
        dy = self.p1 * (r2 + 2.0 * y * y) + 2.0 * self.p2 * x * y
        return x * radial + dx, y * radial + dy

    def undistort(self, u, v):
        """픽셀 -> 왜곡 없는 정규화 좌표 (x/z, y/z)."""
        xd, yd = (u - self.cx) / self.fx, (v - self.cy) / self.fy
        x, y = xd, yd
        for _ in range(20):  # 고정점 반복 (OpenCV undistortPoints와 같은 방식)
            r2 = x * x + y * y
            radial = 1.0 + self.k1 * r2 + self.k2 * r2 ** 2 + self.k3 * r2 ** 3
            dx = 2.0 * self.p1 * x * y + self.p2 * (r2 + 2.0 * x * x)
            dy = self.p1 * (r2 + 2.0 * y * y) + 2.0 * self.p2 * x * y
            x, y = (xd - dx) / radial, (yd - dy) / radial
        return x, y

    def project(self, p_cam):
        """카메라 좌표계의 점 -> 픽셀 (시험·보정 확인용)."""
        x, y = p_cam[0] / p_cam[2], p_cam[1] / p_cam[2]
        xd, yd = self._distort(x, y)
        return self.fx * xd + self.cx, self.fy * yd + self.cy


def rot_x(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def rot_y(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


# 광학 좌표계(x 오른쪽, y 아래, z 앞) -> base 좌표계(x 앞, y 왼쪽, z 위): 카메라가 정면·수평을 볼 때
_R_OPT_TO_BASE = np.array([[0, 0, 1], [-1, 0, 0], [0, -1, 0]], float)


@dataclass
class Mount:
    """base_link 기준 카메라 장착 위치(m)와 자세(도). pitch는 **아래로** 숙인 각도가 +입니다."""
    x: float = 0.0
    y: float = 0.0
    z: float = 0.3          # 바닥에서 카메라 렌즈까지의 높이
    pitch_deg: float = 0.0
    yaw_deg: float = 0.0    # 왼쪽으로 돌린 각도가 +
    roll_deg: float = 0.0   # 광학 축 기준 시계 방향이 +

    def rotation(self):
        """카메라 광학 좌표 -> base 좌표 회전행렬."""
        r_opt = rot_z(math.radians(self.roll_deg))  # 광학 z축(시선) 둘레 회전
        r = rot_z(math.radians(self.yaw_deg)) @ rot_y(math.radians(self.pitch_deg)) @ _R_OPT_TO_BASE @ r_opt
        return r

    def translation(self):
        return np.array([self.x, self.y, self.z], float)


def planar_pose(x, y, yaw):
    """2D 위치·방향(map 기준 base_link) -> (R, t)."""
    return rot_z(yaw), np.array([x, y, 0.0], float)


def quat_to_matrix(qx, qy, qz, qw):
    n = math.sqrt(qx * qx + qy * qy + qz * qz + qw * qw) or 1.0
    qx, qy, qz, qw = qx / n, qy / n, qz / n, qw / n
    return np.array([
        [1 - 2 * (qy * qy + qz * qz), 2 * (qx * qy - qz * qw), 2 * (qx * qz + qy * qw)],
        [2 * (qx * qy + qz * qw), 1 - 2 * (qx * qx + qz * qz), 2 * (qy * qz - qx * qw)],
        [2 * (qx * qz - qy * qw), 2 * (qy * qz + qx * qw), 1 - 2 * (qx * qx + qy * qy)],
    ], float)


@dataclass
class Hit:
    ok: bool
    reason: str = ""        # 실패 사유: above_horizon / too_far / cut_off
    x: float = 0.0          # 지도 좌표 (m)
    y: float = 0.0
    distance: float = 0.0   # 로봇(base_link)에서 접지점까지 수평 거리 (m)
    forward: float = 0.0    # base_link 기준 앞쪽 거리 (m)
    left: float = 0.0       # base_link 기준 왼쪽 거리 (m)


class GroundProjector:
    def __init__(self, camera, mount, d_max=4.0, bottom_margin_px=4, ground_z=0.0):
        self.camera, self.mount = camera, mount
        self.d_max, self.bottom_margin_px, self.ground_z = d_max, bottom_margin_px, ground_z
        self._r_bc = mount.rotation()
        self._t_bc = mount.translation()

    def box_contact_pixel(self, x, y, w, h):
        """박스(좌상단 기준) 하단 중심 = 접지점 픽셀."""
        return x + w / 2.0, y + h

    def locate_box(self, box, pose):
        x, y, w, h = box[:4]
        # 박스가 사진 아래쪽 끝에 닿으면 물체가 잘려 있어 접지점이 틀리므로 미확정으로 둡니다.
        if self.bottom_margin_px and y + h >= self.camera.height - self.bottom_margin_px:
            return Hit(False, "cut_off")
        u, v = self.box_contact_pixel(x, y, w, h)
        return self.locate_pixel(u, v, pose)

    def locate_pixel(self, u, v, pose):
        """pose = (R_map_base, t_map_base). 반환 x, y는 지도 좌표."""
        r_mb, t_mb = pose
        xn, yn = self.camera.undistort(u, v)
        ray_base = self._r_bc @ np.array([xn, yn, 1.0])
        # base 좌표계에서 먼저 교차를 구하고(높이 = base z), 그 점을 지도로 옮깁니다.
        ray_map = r_mb @ ray_base
        origin_map = r_mb @ self._t_bc + t_mb
        if ray_map[2] >= -1e-9:
            return Hit(False, "above_horizon")  # 시선이 바닥을 향하지 않음 (지평선 위)
        s = (self.ground_z - origin_map[2]) / ray_map[2]
        p_map = origin_map + s * ray_map
        rel = r_mb.T @ (p_map - t_mb)  # base_link 기준
        dist = math.hypot(rel[0], rel[1])
        if dist > self.d_max:
            return Hit(False, "too_far", float(p_map[0]), float(p_map[1]), dist, float(rel[0]), float(rel[1]))
        return Hit(True, "", float(p_map[0]), float(p_map[1]), dist, float(rel[0]), float(rel[1]))
