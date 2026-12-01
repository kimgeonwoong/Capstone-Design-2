-- 쓰레기 위치 지도 DB (ERD 최종안 / 테이블 정의서)
-- 좌표(x, y)는 SLAM 지도 좌표(m)만 저장합니다. 위경도는 저장하지 않고 화면에서 georef로 변환합니다.
-- 시각은 UTC ISO 8601 문자열(TEXT)로 저장합니다.

-- 순찰 경로 점. 노선이 하나라 FK는 없고, 지도를 다시 그리면 map_ver를 올립니다.
CREATE TABLE IF NOT EXISTS WAYPOINT (
  id      INTEGER PRIMARY KEY AUTOINCREMENT,
  map_ver TEXT    NOT NULL,                 -- 지도 버전
  seq     INTEGER NOT NULL CHECK (seq >= 1),-- 방문 순서
  x       REAL    NOT NULL,                 -- m
  y       REAL    NOT NULL,                 -- m
  UNIQUE (map_ver, seq)
);

-- 순찰 회차
CREATE TABLE IF NOT EXISTS PATROL_RUN (
  id              INTEGER PRIMARY KEY AUTOINCREMENT,
  robot_id        TEXT    NOT NULL,                   -- 예: robot-01 (다중 로봇이면 ROBOT 테이블 FK로 확장)
  map_ver         TEXT    NOT NULL,                   -- 지도 버전
  model_ver       TEXT    NOT NULL,                   -- 탐지 모델 버전
  started_at      TEXT    NOT NULL,
  ended_at        TEXT,                               -- 진행 중이면 NULL
  status          TEXT    NOT NULL,                   -- 진행 중 / 완료 / 중단 ...
  reached_wp      INTEGER NOT NULL DEFAULT 0 CHECK (reached_wp >= 0),       -- 도달한 웨이포인트 수
  unlocalized_cnt INTEGER NOT NULL DEFAULT 0 CHECK (unlocalized_cnt >= 0)   -- 위치 변환에 실패한 탐지 수
);

-- 쓰레기 지점 (중복 제거됨). 새 탐지가 기존 미수거 지점 반경 안이면 행을 늘리지 않고
-- hit_count와 last_seen_at만 갱신합니다. 사진은 최초 탐지 것을 대표로 유지합니다.
CREATE TABLE IF NOT EXISTS TRASH_POINT (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        INTEGER NOT NULL REFERENCES PATROL_RUN(id),   -- 최초 발견 순찰
  x             REAL    NOT NULL,
  y             REAL    NOT NULL,
  image_path    TEXT,                                          -- 대표 사진 (서버 기준 경로 /uploads/파일명.jpg)
  conf          REAL    CHECK (conf IS NULL OR (conf >= 0 AND conf <= 1)),
  first_seen_at TEXT    NOT NULL,
  last_seen_at  TEXT    NOT NULL,
  hit_count     INTEGER NOT NULL DEFAULT 1 CHECK (hit_count >= 1),
  status        TEXT    NOT NULL DEFAULT '미수거' CHECK (status IN ('미수거', '수거'))
);

CREATE INDEX IF NOT EXISTS idx_point_run    ON TRASH_POINT (run_id);
CREATE INDEX IF NOT EXISTS idx_point_seen   ON TRASH_POINT (last_seen_at);
CREATE INDEX IF NOT EXISTS idx_point_status ON TRASH_POINT (status, x, y);  -- 중복 병합 후보 조회
