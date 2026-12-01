import rclpy
from rclpy.duration import Duration
from rclpy.node import Node
from rclpy.time import Time
import tf2_ros
from dbist_msgs.msg import TrashDetections
from .projection import Camera, GroundProjector, Mount, quat_to_matrix
from .server_client import AsyncSender, ServerClient
from .snapshot import make_snapshot
import numpy as np


class TrashMapperNode(Node):
    """/detections(픽셀 박스) -> 지도 좌표 변환 -> 지도 서버(POST /api/detections).
    중복 병합은 서버가 합니다. 변환에 실패한 탐지는 지점을 만들지 않고 '위치 미확정' 횟수만 올립니다."""

    def __init__(self):
        super().__init__('trash_mapper')
        d = self.declare_parameter
        d('server_url', 'http://localhost:8080')
        d('robot_id', 'robot-01'); d('model_ver', 'unknown')
        d('run_id', 0)                       # 0이면 시작할 때 새 순찰을 만들고, 끝나면 '완료'로 기록
        d('detections_topic', '/detections')
        d('map_frame', 'map'); d('base_frame', 'base_link')
        d('tf_timeout', 0.3)                 # 촬영 시각의 TF를 기다리는 최대 시간(초)
        d('conf_thr', 0.25)                  # 가칭: 시험으로 확정
        d('d_max', 4.0)                      # 가칭: 최대 투영 거리(m). 멀수록 위치 오차가 커서 제한
        d('bottom_margin_px', 4)             # 박스 하단이 사진 끝에 닿으면 접지점을 알 수 없어 미확정 처리
        d('save_snapshots', True)            # 탐지 사진(박스 그린 프레임)을 서버에 올려 뷰어에 표시
        d('snapshot_quality', 80)
        d('image_width', 640); d('image_height', 480)
        d('hfov_deg', 60.0)                  # 보정 전 임시 화각. fx>0 이면 아래 보정값을 사용
        d('fx', 0.0); d('fy', 0.0); d('cx', 0.0); d('cy', 0.0)
        d('dist', [0.0, 0.0, 0.0, 0.0, 0.0])  # k1 k2 p1 p2 k3
        d('cam_x', 0.0); d('cam_y', 0.0); d('cam_z', 0.30)  # base_link(바퀴축 중심 바닥) 기준 카메라 위치(m)
        d('cam_pitch_deg', 25.0); d('cam_yaw_deg', 0.0); d('cam_roll_deg', 0.0)
        g = lambda n: self.get_parameter(n).value

        w, h = int(g('image_width')), int(g('image_height'))
        if g('fx') > 0:
            cam = Camera(g('fx'), g('fy') or g('fx'), g('cx') or w / 2.0, g('cy') or h / 2.0, list(g('dist')), w, h)
        else:
            cam = Camera.from_fov(w, h, g('hfov_deg'))
            self.get_logger().warn('카메라 보정값(fx, fy, cx, cy, dist)이 없어 화각 %.0f도 임시값을 씁니다. 위치가 부정확합니다.' % g('hfov_deg'))
        self.proj = GroundProjector(cam, Mount(g('cam_x'), g('cam_y'), g('cam_z'), g('cam_pitch_deg'), g('cam_yaw_deg'), g('cam_roll_deg')),
                                    d_max=g('d_max'), bottom_margin_px=g('bottom_margin_px'))
        self.save_snapshots, self.snapshot_quality = bool(g('save_snapshots')), int(g('snapshot_quality'))
        self.conf_thr, self.map_frame, self.base_frame, self.tf_timeout = g('conf_thr'), g('map_frame'), g('base_frame'), g('tf_timeout')

        self.tf_buffer = tf2_ros.Buffer()
        self.tf_listener = tf2_ros.TransformListener(self.tf_buffer, self)
        lg = self.get_logger()
        self.sender = AsyncSender(ServerClient(g('server_url')), g('robot_id'), g('model_ver'), int(g('run_id')),
                                  log=lambda lv, m: getattr(lg, lv if lv != 'warn' else 'warning')(m))
        self.sender.start()
        self.n_ok = self.n_fail = 0
        self.sub = self.create_subscription(TrashDetections, g('detections_topic'), self.on_detections, 10)
        lg.info(f"trash_mapper: {g('detections_topic')} -> {g('server_url')} (conf_thr={self.conf_thr}, d_max={g('d_max')} m)")

    def on_detections(self, msg):
        boxes = [b for b in msg.boxes if b.conf >= self.conf_thr]
        if not boxes:
            return
        try:
            t = self.tf_buffer.lookup_transform(self.map_frame, self.base_frame, Time.from_msg(msg.header.stamp),
                                                timeout=Duration(seconds=self.tf_timeout))
        except Exception as e:  # TF 없음·시간 범위 밖: 위치를 알 수 없으니 미확정
            self.sender.submit_unlocalized(len(boxes)); self.n_fail += len(boxes)
            self.get_logger().warning(f'TF {self.map_frame}->{self.base_frame} 조회 실패, 미확정 {len(boxes)}건: {e}', throttle_duration_sec=5.0)
            return
        q, p = t.transform.rotation, t.transform.translation
        pose = (quat_to_matrix(q.x, q.y, q.z, q.w), np.array([p.x, p.y, p.z]))
        px_boxes = [(b.x, b.y, b.w, b.h, b.conf) for b in boxes]
        for i, b in enumerate(boxes):
            hit = self.proj.locate_box((b.x, b.y, b.w, b.h), pose)
            if hit.ok:
                jpeg = None
                if self.save_snapshots and self.sender.pending < 20:   # 서버가 막혀 쌓이는 중이면 사진은 생략(메모리 보호)
                    jpeg = make_snapshot(msg.image, px_boxes, i, self.snapshot_quality)
                self.sender.submit_detection(hit.x, hit.y, float(b.conf), jpeg=jpeg); self.n_ok += 1
                self.get_logger().info(f'탐지 conf={b.conf:.2f} -> 지도 ({hit.x:.2f}, {hit.y:.2f}) m, 로봇 앞 {hit.forward:.2f} / 왼쪽 {hit.left:+.2f} m',
                                       throttle_duration_sec=1.0)
            else:
                self.sender.submit_unlocalized(); self.n_fail += 1
                self.get_logger().info(f'미확정({hit.reason})', throttle_duration_sec=2.0)

    def shutdown(self):
        self.sender.stop()
        self.get_logger().info(f'종료: 위치 확정 {self.n_ok}건, 미확정 {self.n_fail}건, 전송 {self.sender.sent}건, 버림 {self.sender.dropped}건')


def main():
    rclpy.init()
    node = TrashMapperNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.shutdown(); node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()
