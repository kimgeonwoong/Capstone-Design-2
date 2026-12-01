import types
import numpy as np
import pytest
cv2 = pytest.importorskip('cv2')
from dbist_mapper.snapshot import make_snapshot, to_bgr


def fake_image(w=640, h=480, enc='rgb8', color=(10, 20, 30)):
    arr = np.zeros((h, w, 3), np.uint8); arr[:] = color
    return types.SimpleNamespace(data=arr.tobytes(), height=h, width=w, encoding=enc, step=w * 3)


def test_snapshot_is_decodable_jpeg_with_box_drawn():
    img = fake_image()
    jpg = make_snapshot(img, [(100, 200, 60, 40, 0.87), (400, 300, 30, 30, 0.5)], highlight=0)
    assert jpg[:3] == b'\xff\xd8\xff' and len(jpg) < 200_000
    out = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
    assert out.shape == (480, 640, 3)
    # 강조 박스 테두리(초록)가 그려졌고, 박스 밖 배경은 그대로다
    assert out[200, 130, 1] > 150 and out[200, 130, 0] < 80
    assert abs(int(out[10, 10, 1]) - 20) < 8


def test_rgb_is_converted_to_bgr_and_large_image_is_downscaled():
    img = fake_image(w=1280, h=960, enc='rgb8', color=(255, 0, 0))   # rgb8의 빨강
    jpg = make_snapshot(img, [], max_width=640)
    out = cv2.imdecode(np.frombuffer(jpg, np.uint8), cv2.IMREAD_COLOR)
    assert out.shape == (480, 640, 3) and out[100, 100, 2] > 200 and out[100, 100, 0] < 60   # BGR에서 빨강 = 채널 2


def test_failure_returns_none_instead_of_raising():
    bad = types.SimpleNamespace(data=b'abc', height=480, width=640, encoding='rgb8', step=1920)
    assert make_snapshot(bad, [(1, 1, 1, 1, 0.5)]) is None
    weird = fake_image(enc='yuv422_yuy2')
    assert make_snapshot(weird, []) is None
    with pytest.raises(ValueError):
        to_bgr(b'', 1, 1, 'xxx', 1)
