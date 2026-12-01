"""보정 확인 도구 (ROS 없이 실행): 사진 속 픽셀이 로봇 기준 어디(앞 몇 m, 왼쪽 몇 m)로 계산되는지 출력합니다.

예) 카메라 높이 0.30 m, 아래로 25도 숙임, 사진 640x480에서 물체 하단이 (320, 400)에 보일 때
    ros2 run dbist_mapper ground_probe --u 320 --v 400 --cam-z 0.30 --pitch 25
물체를 줄자로 잰 거리에 두고 같은 방법으로 계산해 값이 맞는지 비교하세요. 안 맞으면 장착 높이·각도·화각을 고칩니다.
"""
import argparse
import math
from .projection import Camera, GroundProjector, Mount, planar_pose


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--u', type=float, required=True, help='물체 하단 중심의 가로 픽셀')
    ap.add_argument('--v', type=float, required=True, help='물체 하단 중심의 세로 픽셀')
    ap.add_argument('--width', type=int, default=640)
    ap.add_argument('--height', type=int, default=480)
    ap.add_argument('--hfov', type=float, default=60.0, help='가로 화각(도). 보정 전 임시값')
    ap.add_argument('--fx', type=float); ap.add_argument('--fy', type=float)
    ap.add_argument('--cx', type=float); ap.add_argument('--cy', type=float)
    ap.add_argument('--dist', type=float, nargs='*', default=[], help='k1 k2 p1 p2 k3')
    ap.add_argument('--cam-x', type=float, default=0.0); ap.add_argument('--cam-y', type=float, default=0.0)
    ap.add_argument('--cam-z', type=float, default=0.30, help='바닥에서 카메라 높이(m)')
    ap.add_argument('--pitch', type=float, default=0.0, help='아래로 숙인 각도(도)')
    ap.add_argument('--yaw', type=float, default=0.0); ap.add_argument('--roll', type=float, default=0.0)
    ap.add_argument('--d-max', type=float, default=99.0)
    a = ap.parse_args(argv)
    if a.fx:
        cam = Camera(a.fx, a.fy or a.fx, a.cx if a.cx is not None else a.width / 2, a.cy if a.cy is not None else a.height / 2,
                     a.dist, a.width, a.height)
    else:
        cam = Camera.from_fov(a.width, a.height, a.hfov)
    pr = GroundProjector(cam, Mount(a.cam_x, a.cam_y, a.cam_z, a.pitch, a.yaw, a.roll), d_max=a.d_max, bottom_margin_px=0)
    hit = pr.locate_pixel(a.u, a.v, planar_pose(0, 0, 0))
    if hit.reason == 'above_horizon':
        print('시선이 지평선 위입니다 (바닥에 닿지 않음). 카메라 각도(--pitch)나 픽셀을 확인하세요.')
        return 1
    print(f'앞 {hit.forward:.3f} m, 왼쪽 {hit.left:+.3f} m (수평거리 {hit.distance:.3f} m, 방위 {math.degrees(math.atan2(hit.left, hit.forward)):+.1f}도)')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
