# 쓰레기 지도 뷰어 (React + Express)

순찰 로봇이 찾은 쓰레기 지점을 카카오맵에 표시하는 웹 화면입니다. 서버가 화면과 API를 한 포트(8080)에서 제공하며, 같은 Wi-Fi/공유기에 연결된 다른 PC·휴대폰에서도 열립니다.

## 실행 (Node.js 18 이상)

    npm install          # SQLite 모듈(better-sqlite3)이 함께 설치됩니다
    npm run serve        # 화면을 빌드하고 서버를 켭니다

터미널에 접속 주소가 출력됩니다.

    이 컴퓨터:  http://localhost:8080
    다른 기기:  http://192.168.x.x:8080

휴대폰·다른 PC에서는 "다른 기기" 주소로 접속합니다. 같은 네트워크여야 하고, 접속이 안 되면 서버 컴퓨터의 방화벽에서 8080 포트를 허용하세요.
화면을 고치지 않았다면 이후에는 `npm start`만 하면 됩니다. 개발 중에는 `npm run dev`(화면 http://localhost:5173, 코드 저장 시 자동 반영).

## 카카오맵 연결

1. `.env`의 `VITE_KAKAO_JS_KEY`에 JavaScript 키를 넣습니다. (키를 바꾸면 `npm run build` 다시)
2. 카카오 디벨로퍼스 > 앱 > 플랫폼 > Web > **사이트 도메인에 접속 주소를 모두 등록**합니다.
   `http://localhost:8080`, `http://192.168.x.x:8080`(다른 기기에서 쓰는 주소), 개발 모드면 `:5173` 도 포함.
   등록하지 않은 주소에서는 카카오 지도가 뜨지 않고 대체 지도(격자)로 전환됩니다.
3. 카카오맵 > 사용 설정 ON.
4. 서버 컴퓨터의 IP가 바뀌면 주소도 바뀌므로 공유기에서 IP를 고정하는 것을 권장합니다.

## 데이터 (SQLite)

- 저장 위치: `server/data/trashmap.db` (처음 실행하면 샘플 데이터로 만들어집니다). 이 파일을 지우면 샘플 상태로 돌아갑니다. 백업은 이 파일(`-wal`, `-shm` 포함)을 서버를 끈 뒤 복사하면 됩니다.
- 테이블 3개(`server/schema.sql`): `WAYPOINT`(순찰 경로 점), `PATROL_RUN`(순찰 회차), `TRASH_POINT`(쓰레기 지점, 중복 제거됨). 필드는 테이블 정의서(ERD 최종안)와 같고, 좌표는 SLAM 지도 좌표(m)만 저장하며 위경도는 화면에서 변환합니다.
- 제약: `TRASH_POINT.run_id`는 `PATROL_RUN`을 참조(FK), `status`는 `미수거`/`수거`만, `hit_count`는 1 이상, `conf`는 0~1, 웨이포인트 순서는 지도 버전별로 유일합니다.
- 예전 버전의 `server/data/db.json`이 있으면 처음 실행할 때 SQLite로 자동으로 가져오고 `db.json.imported`로 보관합니다.
- 화면은 5초마다 서버에서 새 데이터를 가져옵니다. 로봇이 올린 지점이 자동으로 나타납니다.
- "편집 모드"로 지점·웨이포인트를 직접 추가·이동·삭제하면 서버에 저장되어 모든 기기에 반영됩니다.

### 중복 병합 규칙

로봇이 `POST /api/detections`로 탐지를 보고하면, 그 위치에서 **반경 `DEDUP_RADIUS_M`(기본 2 m) 안의 미수거 지점**이 있을 때 새 행을 만들지 않고 가장 가까운 지점의 `hit_count`를 1 올리고 `last_seen_at`을 갱신합니다(신뢰도는 큰 값 유지, 사진은 최초 것 유지). 없으면 새 지점을 만듭니다. 이미 **수거 완료**된 지점과는 병합하지 않습니다(같은 자리에 다시 버려진 것으로 봅니다). 반경은 가칭이므로 실험으로 조정하세요: `DEDUP_RADIUS_M=1.5 npm start`.

## API (로봇·탐지 노드도 같은 API 사용)

| 요청 | 설명 |
|---|---|
| `GET /api/overview` | `{waypoints, runs, points}` 전체 |
| `POST /api/runs` | 순찰 시작 `{robot_id?, model_ver?, map_ver?}` → 새 순찰(상태 `진행 중`) |
| `PATCH /api/runs/:id` | `{status?: "진행 중"\|"완료"\|"중단", reached_wp?}` (끝나면 종료 시각 자동 기록) |
| `POST /api/detections` | 탐지 보고 `{x, y, conf?, image_path?, run_id?}` → `{merged, point}` (중복 병합) |
| `POST /api/points/:id/image` | 탐지 사진 올리기. 본문은 JPEG 원본(`Content-Type: image/jpeg`, 3 MB 이하). 대표 사진이 이미 있으면 바꾸지 않음 → `{kept, point}`. 저장 위치 `server/data/uploads/`, 화면 주소 `/uploads/파일명.jpg` |
| `POST /api/runs/:id/unlocalized` | 위치 변환에 실패한 탐지 횟수 +n `{n?}` (행은 만들지 않음) |
| `PUT /api/waypoints` | 경로 전체 교체 `{map_ver?, points: [{x, y}, ...]}` (방문 순서대로) |
| `POST /api/points` | 지점을 직접 추가 (편집 모드용, 병합 없음) |
| `PATCH /api/points/:id` | `{status?, x?, y?, hit_count?}` |
| `DELETE /api/points/:id` | 지점 삭제 |
| `POST /api/waypoints`, `DELETE /api/waypoints/last` | 웨이포인트 추가 / 마지막 삭제 |
| `POST /api/reset` | 샘플 상태로 되돌리기 |

로봇 쪽 사용 순서 예:

    curl -X POST localhost:8080/api/runs -H "Content-Type: application/json" -d '{"model_ver":"yolo11s-s2"}'
    curl -X POST localhost:8080/api/detections -H "Content-Type: application/json" -d '{"x":12.5,"y":3.0,"conf":0.82}'
    curl -X PATCH localhost:8080/api/runs/13 -H "Content-Type: application/json" -d '{"status":"완료"}'

이 API에는 인증이 없습니다. 학교·공용 네트워크에 그대로 열어 두지 말고 로봇과 같은 사설 네트워크(Tailscale 등)에서만 쓰세요.

## 좌표 기준 맞추기

로봇 위치는 SLAM 지도 좌표(m)이고 카카오맵은 위경도입니다. 변환 기준은 `src/config.js`의 `GEOREF`입니다. 지금은 임시 값이라 캠퍼스에서 위치를 아는 지점 2곳 이상을 측정해 맞춰야 핀이 실제 위치에 찍힙니다.

## 구조

- `server/schema.sql` 테이블 정의, `server/store.js` 저장소(SQL은 여기에만), `server/index.js` API + 정적 서빙
- `src/App.jsx` 상태·흐름, `src/components/*` 화면, `src/map/*` 카카오/대체 지도 어댑터, `src/lib/*` API·좌표 변환
- `npm run test:api` API·DB(제약·중복 병합·외래키) 동작 확인
