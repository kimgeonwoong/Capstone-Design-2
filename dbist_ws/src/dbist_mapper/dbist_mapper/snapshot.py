"""탐지 사진 만들기: 카메라 프레임 위에 박스를 그려 JPEG 바이트로 만든다.

ROS 메시지 대신 같은 필드를 가진 객체(sensor_msgs/Image)를 받으므로 ROS 없이도 시험할 수 있다.
cv_bridge 없이 numpy로 변환하고, OpenCV(cv2)가 없거나 변환에 실패하면 None을 돌려줄 뿐 예외를 내지 않는다
(사진이 없어도 지도 기록은 계속돼야 하기 때문).
"""
from __future__ import annotations
import numpy as np


def to_bgr(data, height: int, width: int, encoding: str, step: int) -> np.ndarray:
    buf = np.frombuffer(bytes(data), dtype=np.uint8)
    if encoding in ('bgr8', 'rgb8'):
        arr = buf.reshape(height, step)[:, : width * 3].reshape(height, width, 3)
        return arr[:, :, ::-1].copy() if encoding == 'rgb8' else arr.copy()
    if encoding in ('mono8', '8UC1'):
        g = buf.reshape(height, step)[:, :width]
        return np.repeat(g[:, :, None], 3, axis=2)
    if encoding in ('bgra8', 'rgba8'):
        arr = buf.reshape(height, step)[:, : width * 4].reshape(height, width, 4)
        return (arr[:, :, [0, 1, 2]] if encoding == 'bgra8' else arr[:, :, [2, 1, 0]]).copy()
    raise ValueError(f'지원하지 않는 인코딩: {encoding}')


def make_snapshot(img, boxes, highlight: int = 0, quality: int = 80, max_width: int = 640):
    """img: sensor_msgs/Image 형태(data, height, width, encoding, step). boxes: [(x, y, w, h, conf), ...] 픽셀, 좌상단 기준.
    highlight 번째 박스를 굵은 초록, 나머지는 얇은 회색으로 그린다. 실패하면 None."""
    try:
        import cv2
        bgr = to_bgr(img.data, img.height, img.width, img.encoding, img.step)
        h, w = bgr.shape[:2]
        for i, (x, y, bw, bh, conf) in enumerate(boxes):
            p1, p2 = (int(round(x)), int(round(y))), (int(round(x + bw)), int(round(y + bh)))
            if i == highlight:
                cv2.rectangle(bgr, p1, p2, (0, 200, 0), 3)
                label = f'trash {conf:.2f}'
                (tw, th), base = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                top = max(p1[1] - th - base - 4, 0)
                cv2.rectangle(bgr, (p1[0], top), (p1[0] + tw + 6, top + th + base + 4), (0, 200, 0), -1)
                cv2.putText(bgr, label, (p1[0] + 3, top + th + 1), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv2.LINE_AA)
            else:
                cv2.rectangle(bgr, p1, p2, (160, 160, 160), 1)
        if max_width and w > max_width:
            bgr = cv2.resize(bgr, (max_width, int(round(h * max_width / w))), interpolation=cv2.INTER_AREA)
        ok, enc = cv2.imencode('.jpg', bgr, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
        return enc.tobytes() if ok else None
    except Exception:
        return None
