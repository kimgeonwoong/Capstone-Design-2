import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import pytest
from dbist_mapper.server_client import AsyncSender, ServerClient, ServerError


class Stub:
    """지도 서버 흉내: 받은 요청을 기록한다."""
    def __init__(self, port=0):
        self.calls, self.fail_next, self.run_exists, self.merged = [], 0, True, False
        self.fail_image = 0
        stub = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass
            def _go(self):
                n = int(self.headers.get('Content-Length') or 0)
                raw = self.rfile.read(n)
                is_json = 'json' in (self.headers.get('Content-Type') or '') or not raw
                body = json.loads(raw or b'{}') if is_json else {'jpeg_bytes': len(raw), 'type': self.headers.get('Content-Type')}
                stub.calls.append((self.command, self.path, body))
                code, out = 200, {}
                if self.path == '/api/runs' and self.command == 'POST':
                    out = {'id': 7, 'status': '진행 중'}
                elif self.path == '/api/detections':
                    if not stub.run_exists:
                        code, out = 400, {'error': '없는 순찰입니다'}
                    elif body.get('x') is None:
                        code, out = 400, {'error': 'x, y(m)가 필요합니다'}
                    else:
                        out = {'merged': stub.merged, 'point': {'id': 40 + len(stub.calls)}}
                elif self.path.endswith('/image'):
                    if stub.fail_image > 0:
                        stub.fail_image -= 1
                        self.send_response(503); self.send_header('Content-Length', '0'); self.end_headers(); return
                    out = {'kept': False}
                elif self.path.startswith('/api/runs/'):
                    out = {'ok': True}
                data = json.dumps(out).encode()
                self.send_response(code); self.send_header('Content-Type', 'application/json')
                self.send_header('Content-Length', str(len(data))); self.end_headers(); self.wfile.write(data)
            do_POST = do_PATCH = _go

        self.srv = ThreadingHTTPServer(('127.0.0.1', port), H)
        self.port = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def close(self):
        self.srv.shutdown(); self.srv.server_close()

    def paths(self):
        return [(m, p) for m, p, _ in self.calls]


def wait(cond, t=5.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def stub():
    s = Stub()
    yield s
    try:
        s.close()
    except Exception:
        pass


def test_client_error_mapping(stub):
    c = ServerClient(f'http://127.0.0.1:{stub.port}')
    stub.run_exists = False
    with pytest.raises(ServerError) as e:
        c.detection(1.0, 2.0, 0.5, run_id=9)
    assert e.value.code == 400 and '순찰' in str(e.value)
    dead = ServerClient('http://127.0.0.1:1', timeout=0.5)
    with pytest.raises(ServerError) as e:
        dead.start_run()
    assert e.value.code is None


def test_sender_starts_run_sends_and_finishes(stub):
    s = AsyncSender(ServerClient(f'http://127.0.0.1:{stub.port}'), 'robot-01', 'yolo-x')
    s.start()
    s.submit_detection(1.5, 2.5, 0.8)
    s.submit_unlocalized(2)
    assert wait(lambda: s.sent == 2)
    s.stop()
    paths = stub.paths()
    assert paths[0] == ('POST', '/api/runs')
    assert stub.calls[0][2] == {'robot_id': 'robot-01', 'model_ver': 'yolo-x'}
    det = next(b for m, p, b in stub.calls if p == '/api/detections')
    assert det == {'x': 1.5, 'y': 2.5, 'conf': 0.8, 'run_id': 7}
    assert ('POST', '/api/runs/7/unlocalized') in paths
    patch = [b for m, p, b in stub.calls if m == 'PATCH']
    assert patch == [{'status': '완료'}]          # 이 노드가 시작한 순찰은 종료 시 완료로 기록


def test_sender_attaches_to_given_run_and_does_not_close_it(stub):
    s = AsyncSender(ServerClient(f'http://127.0.0.1:{stub.port}'), run_id=12)
    s.start(); s.submit_detection(0.0, 0.0)
    assert wait(lambda: s.sent == 1); s.stop()
    assert ('POST', '/api/runs') not in stub.paths() and not any(m == 'PATCH' for m, _ in stub.paths())
    assert next(b for m, p, b in stub.calls if p == '/api/detections')['run_id'] == 12


def test_sender_retries_until_server_is_back():
    s0 = Stub(); port = s0.port; s0.close()                  # 서버 꺼진 상태로 시작
    s = AsyncSender(ServerClient(f'http://127.0.0.1:{port}', timeout=0.5), retry_s=0.1)
    s.start()
    for i in range(3):
        s.submit_detection(float(i), 0.0, 0.5)
    time.sleep(0.5)
    assert s.sent == 0 and s.pending == 3 and s.last_error  # 쌓아 두고 기다림
    s1 = Stub(port=port)                                    # 서버가 켜짐
    try:
        assert wait(lambda: s.sent == 3)
        xs = [b['x'] for m, p, b in s1.calls if p == '/api/detections']
        assert xs == [0.0, 1.0, 2.0]                         # 순서 유지
    finally:
        s.stop(); s1.close()


def test_sender_drops_oldest_when_queue_full():
    s0 = Stub(); port = s0.port; s0.close()
    s = AsyncSender(ServerClient(f'http://127.0.0.1:{port}', timeout=0.3), max_queue=3, retry_s=5.0)
    for i in range(5):
        s._put(('det', float(i), 0.0, None, None))
    assert s.pending == 3 and s.dropped == 2 and s._q[0][1] == 2.0


def test_rejected_request_is_dropped_not_retried_forever(stub):
    s = AsyncSender(ServerClient(f'http://127.0.0.1:{stub.port}'), retry_s=0.1)
    s.start()
    stub.run_exists = False                                   # 서버 DB가 초기화돼 순찰이 사라진 상황
    s.submit_detection(1.0, 1.0)
    assert wait(lambda: s.pending == 0)
    assert s.sent == 0 and s.run_id is None                   # 버리고, 다음 보고 때 새 순찰을 시작하도록 초기화
    stub.run_exists = True
    s.submit_detection(2.0, 2.0)
    assert wait(lambda: s.sent == 1)
    assert [p for m, p in stub.paths() if p == '/api/runs'].count('/api/runs') == 2
    s.stop()


def test_new_point_uploads_snapshot_once_and_merged_does_not(stub):
    s = AsyncSender(ServerClient(f'http://127.0.0.1:{stub.port}'), run_id=3)
    s.start()
    s.submit_detection(1.0, 1.0, 0.7, jpeg=b'\xff\xd8\xff-new')           # 새 지점 -> 사진 업로드
    assert wait(lambda: s.sent == 2)
    stub.merged = True
    s.submit_detection(1.1, 1.0, 0.8, jpeg=b'\xff\xd8\xff-merged')        # 병합 -> 올리지 않음
    assert wait(lambda: s.sent == 3); s.stop()
    imgs = [(p, b) for m, p, b in stub.calls if p.endswith('/image')]
    assert len(imgs) == 1 and imgs[0][1] == {'jpeg_bytes': len(b'\xff\xd8\xff-new'), 'type': 'image/jpeg'}
    assert imgs[0][0].startswith('/api/points/') and '/image' in imgs[0][0]
    dets = [b for m, p, b in stub.calls if p == '/api/detections']
    assert len(dets) == 2 and all('jpeg' not in b for b in dets)              # 탐지 JSON에는 사진 바이트가 들어가지 않는다


def test_snapshot_upload_failure_retries_without_resending_detection(stub):
    stub.fail_image = 2                                                         # 사진 업로드만 두 번 실패
    s = AsyncSender(ServerClient(f'http://127.0.0.1:{stub.port}'), run_id=3, retry_s=0.05)
    s.start()
    s.submit_detection(2.0, 2.0, 0.6, jpeg=b'\xff\xd8\xff-x')
    assert wait(lambda: s.sent == 2 and s.pending == 0); s.stop()
    assert len([1 for m, p, b in stub.calls if p == '/api/detections']) == 1    # 탐지는 한 번만 (횟수가 부풀지 않음)
    assert len([1 for m, p, b in stub.calls if p.endswith('/image')]) == 3      # 사진은 실패 2번 + 성공 1번


def test_detection_without_snapshot_still_works(stub):
    s = AsyncSender(ServerClient(f'http://127.0.0.1:{stub.port}'), run_id=3)
    s.start(); s.submit_detection(0.5, 0.5, 0.9)
    assert wait(lambda: s.sent == 1); s.stop()
    assert not any(p.endswith('/image') for m, p, b in stub.calls)
