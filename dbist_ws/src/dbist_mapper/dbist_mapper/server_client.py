"""지도 서버(trash-map-web)와 통신. 표준 라이브러리만 사용합니다.

AsyncSender는 ROS 콜백이 네트워크 때문에 멈추지 않도록 별도 스레드에서 보내고,
서버가 꺼져 있거나 네트워크가 끊기면 쌓아 두었다가(최대 max_queue건) 다시 보냅니다.
"""
import collections
import json
import threading
import time
import urllib.error
import urllib.request


class ServerError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code  # HTTP 상태 코드. 네트워크 오류면 None


class ServerClient:
    def __init__(self, base_url, timeout=3.0):
        self.base = base_url.rstrip('/') + '/api'
        self.timeout = timeout

    def _req(self, method, path, body=None, raw=None, content_type=None):
        """body는 JSON으로, raw는 그대로(예: JPEG 바이트) 보낸다."""
        if raw is not None:
            data, headers = raw, {'Content-Type': content_type or 'application/octet-stream'}
        else:
            data = json.dumps(body).encode() if body is not None else None
            headers = {'Content-Type': 'application/json'} if data else {}
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                return json.loads(r.read().decode() or '{}')
        except urllib.error.HTTPError as e:
            try:
                msg = json.loads(e.read().decode()).get('error', '')
            except Exception:
                msg = ''
            raise ServerError(e.code, msg or f'HTTP {e.code}') from None
        except (urllib.error.URLError, OSError, TimeoutError) as e:
            raise ServerError(None, f'서버에 연결할 수 없습니다: {e}') from None

    def start_run(self, robot_id='robot-01', model_ver='unknown', map_ver=None):
        body = {'robot_id': robot_id, 'model_ver': model_ver}
        if map_ver:
            body['map_ver'] = map_ver
        return self._req('POST', '/runs', body)

    def patch_run(self, run_id, **fields):
        return self._req('PATCH', f'/runs/{run_id}', fields)

    def detection(self, x, y, conf=None, run_id=None, image_path=None):
        body = {'x': x, 'y': y}
        if conf is not None:
            body['conf'] = conf
        if run_id:
            body['run_id'] = run_id
        if image_path:
            body['image_path'] = image_path
        return self._req('POST', '/detections', body)

    def upload_image(self, point_id, jpeg):
        """새로 만들어진 지점에 탐지 사진(JPEG 바이트)을 올린다. 서버는 대표 사진이 이미 있으면 바꾸지 않는다."""
        return self._req('POST', f'/points/{point_id}/image', raw=jpeg, content_type='image/jpeg')

    def unlocalized(self, run_id, n=1):
        return self._req('POST', f'/runs/{run_id}/unlocalized', {'n': n})


class AsyncSender:
    def __init__(self, client, robot_id='robot-01', model_ver='unknown', run_id=0, auto_run=True,
                 max_queue=500, retry_s=2.0, log=None):
        self.client, self.robot_id, self.model_ver = client, robot_id, model_ver
        self.run_id = run_id or None           # 0이면 자동으로 새 순찰을 시작
        self.auto_run = auto_run and not run_id
        self.retry_s, self.max_queue = retry_s, max_queue
        self.log = log or (lambda level, msg: None)
        self._q = collections.deque()
        self._cv = threading.Condition()
        self._stop = False
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self.sent = self.dropped = 0
        self.last_error = ''

    @property
    def pending(self):
        return len(self._q)

    def start(self):
        self._thread.start()

    def _put(self, item):
        with self._cv:
            if len(self._q) >= self.max_queue:
                self._q.popleft()               # 서버가 오래 꺼져 있으면 가장 오래된 것부터 버림
                self.dropped += 1
            self._q.append(item)
            self._cv.notify()

    def submit_detection(self, x, y, conf=None, image_path=None, jpeg=None):
        """jpeg(탐지 사진 바이트)가 있으면, 서버가 이 탐지로 '새 지점'을 만든 경우에만 따로 올린다(병합이면 올리지 않음)."""
        self._put(('det', x, y, conf, image_path, jpeg))

    def submit_unlocalized(self, n=1):
        self._put(('unloc', n))

    def _ensure_run(self):
        if self.run_id or not self.auto_run:
            return bool(self.run_id)
        r = self.client.start_run(self.robot_id, self.model_ver)
        self.run_id = r['id']
        self.log('info', f'순찰 #{self.run_id} 시작 (robot={self.robot_id}, model={self.model_ver})')
        return True

    def _send(self, item):
        if not self._ensure_run():
            raise ServerError(None, '순찰이 없습니다 (run_id 파라미터 또는 auto_run 필요)')
        if item[0] == 'det':
            x, y, conf, img = item[1:5]
            jpeg = item[5] if len(item) > 5 else None
            res = self.client.detection(x, y, conf, self.run_id, img)
            self.log('debug', ('병합' if res.get('merged') else '새 지점') + f" P{res['point']['id']}")
            if jpeg and not res.get('merged'):
                # 사진은 별도 항목으로 올린다: 실패해도 탐지를 다시 보내(탐지 횟수가 늘어나) 일이 없도록.
                with self._cv:
                    self._q.insert(1, ('img', res['point']['id'], jpeg))
        elif item[0] == 'img':
            self.client.upload_image(item[1], item[2])
        else:
            self.client.unlocalized(self.run_id, item[1])

    def _loop(self):
        while True:
            with self._cv:
                while not self._q and not self._stop:
                    self._cv.wait()
                if self._stop and not self._q:
                    return
                item = self._q[0]
            try:
                self._send(item)
            except ServerError as e:
                self.last_error = str(e)
                if e.code is not None and 400 <= e.code < 500:
                    # 서버가 이 요청을 거절함: 다시 보내도 소용없으므로 버린다. 순찰이 사라진 경우엔 새로 시작.
                    self.log('warn', f'서버가 거절해 버립니다 ({e.code}: {e})')
                    if self.auto_run and '순찰' in str(e):
                        self.run_id = None
                    self._pop(item)
                else:
                    self.log('warn', f'전송 실패, {self.retry_s:.0f}초 뒤 재시도 (대기 {self.pending}건): {e}')
                    with self._cv:
                        if self._stop:
                            return
                        self._cv.wait(self.retry_s)
                continue
            self.sent += 1
            self._pop(item)

    def _pop(self, item):
        with self._cv:
            if self._q and self._q[0] is item:
                self._q.popleft()

    def stop(self, finish_status='완료', flush_s=3.0):
        """남은 것을 잠시 보낸 뒤 순찰을 끝냅니다 (이 노드가 시작한 순찰만)."""
        end = time.monotonic() + flush_s
        while self._q and time.monotonic() < end:
            time.sleep(0.05)
        with self._cv:
            self._stop = True
            self._cv.notify_all()
        if self._thread.is_alive():
            self._thread.join(timeout=2.0)
        if self.auto_run and self.run_id and finish_status:
            try:
                self.client.patch_run(self.run_id, status=finish_status)
            except ServerError as e:
                self.log('warn', f'순찰 종료 기록 실패: {e}')
