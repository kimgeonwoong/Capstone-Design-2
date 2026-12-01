import numpy as np, pytest
from dbist_detector.detector_core import image_to_bgr

def test_bgr_and_rgb_with_padding():
    h, w, step = 4, 5, 5 * 3 + 3
    row = np.zeros((h, step), np.uint8); img = np.arange(h * w * 3, dtype=np.uint8).reshape(h, w, 3)
    row[:, : w * 3] = img.reshape(h, w * 3)
    assert np.array_equal(image_to_bgr(row.tobytes(), h, w, 'bgr8', step), img)
    assert np.array_equal(image_to_bgr(row.tobytes(), h, w, 'rgb8', step), img[:, :, ::-1])

def test_mono_and_bad():
    g = np.arange(12, dtype=np.uint8).reshape(3, 4)
    assert image_to_bgr(g.tobytes(), 3, 4, 'mono8', 4).shape == (3, 4, 3)
    with pytest.raises(ValueError): image_to_bgr(b'', 1, 1, 'yuv422', 2)
