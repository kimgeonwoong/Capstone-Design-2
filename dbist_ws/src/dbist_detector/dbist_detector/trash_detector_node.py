import time
import rclpy
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from sensor_msgs.msg import Image
from dbist_msgs.msg import TrashBox, TrashDetections
from .detector_core import TrashDetector, image_to_bgr


class TrashDetectorNode(Node):
    def __init__(self):
        super().__init__('trash_detector')
        self.declare_parameter('model_path', '')
        self.declare_parameter('conf_thr', 0.25)          # 가칭: 시험으로 확정
        self.declare_parameter('imgsz', 640)
        self.declare_parameter('device', '')              # '' = 자동, Jetson .pt는 'cuda:0'
        self.declare_parameter('max_fps', 5.0)            # 처리 상한 (초과 프레임은 버림)
        self.declare_parameter('image_topic', '/image_raw')
        self.declare_parameter('output_topic', '/detections')
        self.declare_parameter('publish_empty', False)    # 설계: 검출 없으면 여기서 종료
        g = lambda n: self.get_parameter(n).value
        if not g('model_path'):
            raise RuntimeError('model_path 파라미터가 필요합니다 (예: export/yolo11s-s1/best.pt)')
        self.det = TrashDetector(g('model_path'), g('conf_thr'), g('imgsz'), g('device'))
        self.min_dt = 1.0 / max(g('max_fps'), 0.1); self.publish_empty = g('publish_empty')
        self.last = 0.0; self.n = 0; self.ms_sum = 0.0
        self.pub = self.create_publisher(TrashDetections, g('output_topic'), 10)
        self.sub = self.create_subscription(Image, g('image_topic'), self.on_image, qos_profile_sensor_data)
        self.get_logger().info(f"model={g('model_path')} conf_thr={g('conf_thr')} max_fps={g('max_fps')}")

    def on_image(self, msg: Image):
        now = time.monotonic()
        if now - self.last < self.min_dt:
            return
        self.last = now
        try:
            bgr = image_to_bgr(bytes(msg.data), msg.height, msg.width, msg.encoding, msg.step)
        except ValueError as e:
            self.get_logger().error(str(e), throttle_duration_sec=10.0); return
        t = time.monotonic(); boxes = self.det.infer(bgr); ms = (time.monotonic() - t) * 1000
        self.n += 1; self.ms_sum += ms
        if self.n % 50 == 0:
            self.get_logger().info(f'추론 평균 {self.ms_sum / self.n:.1f} ms ({self.n}프레임)')
        if not boxes and not self.publish_empty:
            return
        out = TrashDetections(); out.header = msg.header; out.image = msg   # stamp = 촬영 시각
        out.boxes = [TrashBox(x=x, y=y, w=w, h=h, conf=c) for x, y, w, h, c in boxes]
        self.pub.publish(out)


def main():
    rclpy.init(); node = TrashDetectorNode()
    try:
        rclpy.spin(node)
    finally:
        node.destroy_node(); rclpy.shutdown()
