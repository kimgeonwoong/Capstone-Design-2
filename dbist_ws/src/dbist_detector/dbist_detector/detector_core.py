"""ROS와 무관한 핵심 로직 (단독 시험 가능): 이미지 메시지 -> numpy 변환, YOLO 추론."""
from __future__ import annotations
import numpy as np


def image_to_bgr(data: bytes, height: int, width: int, encoding: str, step: int) -> np.ndarray:
    """sensor_msgs/Image 필드를 BGR uint8 배열로. cv_bridge 없이 처리(Jetson 의존성 문제 회피)."""
    buf = np.frombuffer(data, dtype=np.uint8)
    if encoding in ('bgr8', 'rgb8'):
        arr = buf.reshape(height, step)[:, : width * 3].reshape(height, width, 3)
        return arr[:, :, ::-1].copy() if encoding == 'rgb8' else arr.copy()
    if encoding in ('mono8', '8UC1'):
        g = buf.reshape(height, step)[:, :width]
        return np.repeat(g[:, :, None], 3, axis=2)
    if encoding in ('bgra8', 'rgba8'):
        arr = buf.reshape(height, step)[:, : width * 4].reshape(height, width, 4)
        return (arr[:, :, [0, 1, 2]] if encoding == 'bgra8' else arr[:, :, [2, 1, 0]]).copy()
    raise ValueError(f'지원하지 않는 인코딩: {encoding} (bgr8/rgb8/mono8/bgra8/rgba8)')


class TrashDetector:
    def __init__(self, model_path: str, conf_thr: float = 0.25, imgsz: int = 640, device: str | None = None):
        from ultralytics import YOLO
        self.model = YOLO(model_path, task='detect')   # .pt / .onnx / .engine 모두 가능
        self.conf_thr, self.imgsz, self.device = conf_thr, imgsz, (device or None)

    def infer(self, bgr: np.ndarray):
        """반환: [(x, y, w, h, conf), ...] 픽셀 좌표, 좌상단 기준."""
        r = self.model.predict(bgr, conf=self.conf_thr, imgsz=self.imgsz, device=self.device, verbose=False)[0]
        if r.boxes is None or len(r.boxes) == 0:
            return []
        xyxy = r.boxes.xyxy.cpu().numpy(); conf = r.boxes.conf.cpu().numpy()
        return [(float(a), float(b), float(c - a), float(d - b), float(p)) for (a, b, c, d), p in zip(xyxy, conf)]
