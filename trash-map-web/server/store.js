// 저장소 계층 (SQLite). 테이블은 schema.sql 참고: WAYPOINT · PATROL_RUN · TRASH_POINT.
// 서버(index.js)는 이 파일의 함수만 부르고, SQL은 여기에만 있습니다.
import Database from "better-sqlite3";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const DB_PATH = process.env.DB_PATH || path.join(here, "data", "trashmap.db");
const LEGACY_JSON = path.join(here, "data", "db.json"); // 예전 JSON 저장 파일이 있으면 처음 한 번 가져옵니다
const SEED_PATH = path.join(here, "seed", "sample.json");
// 중복 병합 반경(m). 새 탐지가 기존 미수거 지점에서 이 거리 안이면 같은 쓰레기로 봅니다. (기준값은 가칭 — 실험으로 조정)
export const DEDUP_RADIUS_M = Number(process.env.DEDUP_RADIUS_M || 2.0);

export class HttpError extends Error {
  constructor(code, message) { super(message); this.code = code; }
}

let db = null;
const now = () => new Date().toISOString();
const finite = (v) => typeof v === "number" && Number.isFinite(v);
const round1 = (v) => Math.round(v * 10) / 10;

// ---------- 시작·초기 데이터
function loadSeedJson() {
  const raw = JSON.parse(fs.readFileSync(SEED_PATH, "utf8"));
  const iso = (v, ago) => (v ? new Date(v).toISOString() : new Date(Date.now() - (ago || 0) * 60000).toISOString());
  const maybe = (v, ago) => (v || ago != null ? iso(v, ago) : null);
  return {
    waypoints: raw.waypoints,
    runs: raw.runs.map((r) => ({ ...r, started_at: iso(r.started_at, r.started_ago_min), ended_at: maybe(r.ended_at, r.ended_ago_min) })),
    points: raw.points.map((p) => ({ ...p, first_seen_at: iso(p.first_seen_at, p.first_seen_ago_min), last_seen_at: iso(p.last_seen_at, p.last_seen_ago_min) }))
  };
}

function insertAll(data) {
  const w = db.prepare("INSERT INTO WAYPOINT (id, map_ver, seq, x, y) VALUES (@id, @map_ver, @seq, @x, @y)");
  const r = db.prepare(`INSERT INTO PATROL_RUN (id, robot_id, map_ver, model_ver, started_at, ended_at, status, reached_wp, unlocalized_cnt)
    VALUES (@id, @robot_id, @map_ver, @model_ver, @started_at, @ended_at, @status, @reached_wp, @unlocalized_cnt)`);
  const p = db.prepare(`INSERT INTO TRASH_POINT (id, run_id, x, y, image_path, conf, first_seen_at, last_seen_at, hit_count, status)
    VALUES (@id, @run_id, @x, @y, @image_path, @conf, @first_seen_at, @last_seen_at, @hit_count, @status)`);
  data.waypoints.forEach((x) => w.run({ ...x }));
  data.runs.forEach((x) => r.run({ ended_at: null, reached_wp: 0, unlocalized_cnt: 0, ...x }));
  data.points.forEach((x) => p.run({ image_path: null, conf: null, ...x }));
}

export function init() {
  fs.mkdirSync(path.dirname(DB_PATH), { recursive: true });
  db = new Database(DB_PATH);
  db.pragma("journal_mode = WAL");
  db.pragma("foreign_keys = ON");
  db.exec(fs.readFileSync(path.join(here, "schema.sql"), "utf8"));
  const empty = ["WAYPOINT", "PATROL_RUN", "TRASH_POINT"].every((t) => db.prepare(`SELECT COUNT(*) c FROM ${t}`).get().c === 0);
  if (!empty) return;
  if (fs.existsSync(LEGACY_JSON)) {
    try {
      db.transaction(() => insertAll(JSON.parse(fs.readFileSync(LEGACY_JSON, "utf8"))))();
      fs.renameSync(LEGACY_JSON, `${LEGACY_JSON}.imported`);
      console.log("예전 db.json의 데이터를 SQLite로 가져왔습니다 (원본은 db.json.imported 로 보관).");
      return;
    } catch (e) {
      console.error("db.json 가져오기에 실패해 샘플 데이터로 시작합니다:", e.message);
    }
  }
  db.transaction(() => insertAll(loadSeedJson()))();
}

export function close() { db?.close(); }

// ---------- 읽기
export function overview() {
  return {
    waypoints: db.prepare("SELECT id, map_ver, seq, x, y FROM WAYPOINT ORDER BY seq").all(),
    runs: db.prepare("SELECT * FROM PATROL_RUN ORDER BY id DESC").all(),
    points: db.prepare("SELECT * FROM TRASH_POINT ORDER BY id").all()
  };
}
const getPoint = (id) => db.prepare("SELECT * FROM TRASH_POINT WHERE id = ?").get(id);
export const pointById = getPoint;
const getRun = (id) => db.prepare("SELECT * FROM PATROL_RUN WHERE id = ?").get(id);
const latestRunId = () => db.prepare("SELECT MAX(id) id FROM PATROL_RUN").get().id;

// ---------- 쓰레기 지점
// 화면의 "편집 모드"에서 직접 추가할 때 쓰는 함수입니다. (중복 병합 없음)
export function addPoint(b) {
  if (!finite(b.x) || !finite(b.y)) throw new HttpError(400, "x, y(m)가 필요합니다");
  const runId = b.run_id ?? latestRunId();
  if (!runId) throw new HttpError(400, "순찰 회차가 없습니다. 먼저 순찰을 시작하세요");
  if (!getRun(runId)) throw new HttpError(400, "없는 순찰입니다");
  const t = now();
  const info = db.prepare(`INSERT INTO TRASH_POINT (run_id, x, y, image_path, conf, first_seen_at, last_seen_at, hit_count, status)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, '미수거')`)
    .run(runId, round1(b.x), round1(b.y), b.image_path ?? null, finite(b.conf) ? b.conf : null, t, t,
      Number.isInteger(b.hit_count) && b.hit_count > 0 ? b.hit_count : 1);
  return getPoint(info.lastInsertRowid);
}

export function patchPoint(id, b) {
  const p = getPoint(id);
  if (!p) throw new HttpError(404, "없는 지점입니다");
  const next = { ...p };
  if (b.status !== undefined) {
    if (!["미수거", "수거"].includes(b.status)) throw new HttpError(400, "status는 미수거 또는 수거");
    next.status = b.status;
  }
  if (b.x !== undefined || b.y !== undefined) {
    if (!finite(b.x) || !finite(b.y)) throw new HttpError(400, "x, y(m)가 필요합니다");
    next.x = round1(b.x); next.y = round1(b.y);
  }
  if (b.hit_count !== undefined) {
    if (!Number.isInteger(b.hit_count) || b.hit_count < 1) throw new HttpError(400, "hit_count는 1 이상의 정수");
    next.hit_count = b.hit_count;
  }
  db.prepare("UPDATE TRASH_POINT SET status = ?, x = ?, y = ?, hit_count = ? WHERE id = ?").run(next.status, next.x, next.y, next.hit_count, id);
  return getPoint(id);
}

// 탐지 사진 경로 기록. 대표 사진은 최초 탐지 것을 유지하므로 이미 있으면 바꾸지 않습니다.
export function setPointImage(id, imagePath) {
  const p = getPoint(id);
  if (!p) throw new HttpError(404, "없는 지점입니다");
  if (p.image_path) return { kept: true, point: p };
  db.prepare("UPDATE TRASH_POINT SET image_path = ? WHERE id = ?").run(imagePath, id);
  return { kept: false, point: getPoint(id) };
}

export function deletePoint(id) {
  if (db.prepare("DELETE FROM TRASH_POINT WHERE id = ?").run(id).changes === 0) throw new HttpError(404, "없는 지점입니다");
}

// ---------- 로봇: 탐지 보고 (중복 병합)
// 위치 변환을 마친 탐지 1건을 받습니다. 기존 미수거 지점 반경 안이면 hit_count와 last_seen_at만 갱신하고,
// 아니면 새 지점을 만듭니다. 수거 완료된 지점과는 병합하지 않습니다(같은 자리에 다시 버려진 것으로 봄).
export function reportDetection(b) {
  if (!finite(b.x) || !finite(b.y)) throw new HttpError(400, "x, y(m)가 필요합니다");
  if (b.conf !== undefined && b.conf !== null && (!finite(b.conf) || b.conf < 0 || b.conf > 1)) throw new HttpError(400, "conf는 0~1");
  const runId = b.run_id ?? latestRunId();
  if (!runId || !getRun(runId)) throw new HttpError(400, "없는 순찰입니다. 먼저 POST /api/runs 로 순찰을 시작하세요");
  const R = DEDUP_RADIUS_M;
  return db.transaction(() => {
    const near = db.prepare("SELECT * FROM TRASH_POINT WHERE status = '미수거' AND x BETWEEN ? AND ? AND y BETWEEN ? AND ?")
      .all(b.x - R, b.x + R, b.y - R, b.y + R)
      .map((p) => ({ p, d: Math.hypot(p.x - b.x, p.y - b.y) }))
      .filter((c) => c.d <= R)
      .sort((a, c) => a.d - c.d)[0];
    if (near) {
      const conf = finite(b.conf) ? Math.max(near.p.conf ?? 0, b.conf) : near.p.conf;
      db.prepare("UPDATE TRASH_POINT SET hit_count = hit_count + 1, last_seen_at = ?, conf = ? WHERE id = ?").run(now(), conf, near.p.id);
      return { merged: true, distance_m: round1(near.d), point: getPoint(near.p.id) };
    }
    return { merged: false, point: addPoint({ ...b, run_id: runId, hit_count: 1 }) };
  })();
}

// ---------- 순찰 회차
const RUN_STATUSES = ["진행 중", "완료", "중단"];

export function startRun(b) {
  const first = db.prepare("SELECT map_ver FROM WAYPOINT ORDER BY id LIMIT 1").get();
  const str = (v, d) => (typeof v === "string" && v.trim() ? v.trim() : d);
  const info = db.prepare(`INSERT INTO PATROL_RUN (robot_id, map_ver, model_ver, started_at, ended_at, status, reached_wp, unlocalized_cnt)
    VALUES (?, ?, ?, ?, NULL, '진행 중', 0, 0)`)
    .run(str(b.robot_id, "robot-01"), str(b.map_ver, first?.map_ver || "map-v1"), str(b.model_ver, "unknown"), now());
  return getRun(info.lastInsertRowid);
}

export function patchRun(id, b) {
  const r = getRun(id);
  if (!r) throw new HttpError(404, "없는 순찰입니다");
  const next = { ...r };
  if (b.status !== undefined) {
    if (!RUN_STATUSES.includes(b.status)) throw new HttpError(400, `status는 ${RUN_STATUSES.join(" / ")}`);
    next.status = b.status;
    if (b.status !== "진행 중" && !next.ended_at) next.ended_at = now(); // 끝난 순찰은 종료 시각 기록
    if (b.status === "진행 중") next.ended_at = null;
  }
  if (b.reached_wp !== undefined) {
    if (!Number.isInteger(b.reached_wp) || b.reached_wp < 0) throw new HttpError(400, "reached_wp는 0 이상의 정수");
    next.reached_wp = b.reached_wp;
  }
  db.prepare("UPDATE PATROL_RUN SET status = ?, ended_at = ?, reached_wp = ? WHERE id = ?").run(next.status, next.ended_at, next.reached_wp, id);
  return getRun(id);
}

// 위치 변환에 실패한 탐지: 행은 만들지 않고 횟수만 올립니다.
export function addUnlocalized(id, n = 1) {
  if (!Number.isInteger(n) || n < 1) throw new HttpError(400, "n은 1 이상의 정수");
  if (db.prepare("UPDATE PATROL_RUN SET unlocalized_cnt = unlocalized_cnt + ? WHERE id = ?").run(n, id).changes === 0) throw new HttpError(404, "없는 순찰입니다");
  return getRun(id);
}

// ---------- 웨이포인트
const currentMapVer = () => db.prepare("SELECT map_ver FROM WAYPOINT ORDER BY id DESC LIMIT 1").get()?.map_ver || "map-v1";

export function addWaypoint(b) {
  if (!finite(b.x) || !finite(b.y)) throw new HttpError(400, "x, y(m)가 필요합니다");
  const ver = currentMapVer();
  const seq = (db.prepare("SELECT MAX(seq) s FROM WAYPOINT WHERE map_ver = ?").get(ver).s || 0) + 1;
  const info = db.prepare("INSERT INTO WAYPOINT (map_ver, seq, x, y) VALUES (?, ?, ?, ?)").run(ver, seq, round1(b.x), round1(b.y));
  return db.prepare("SELECT id, map_ver, seq, x, y FROM WAYPOINT WHERE id = ?").get(info.lastInsertRowid);
}

export function deleteLastWaypoint() {
  const last = db.prepare("SELECT id FROM WAYPOINT ORDER BY seq DESC, id DESC LIMIT 1").get();
  if (!last) throw new HttpError(404, "웨이포인트가 없습니다");
  db.transaction(() => {
    db.prepare("DELETE FROM WAYPOINT WHERE id = ?").run(last.id);
    const n = db.prepare("SELECT COUNT(*) c FROM WAYPOINT").get().c;
    db.prepare("UPDATE PATROL_RUN SET reached_wp = MIN(reached_wp, ?)").run(n);
  })();
}

// 경로 최적화 결과로 웨이포인트 전체 교체 (새 map_ver로 올릴 수 있음). points: [{x, y}, ...] 방문 순서대로
export function replaceWaypoints(b) {
  if (!Array.isArray(b.points) || b.points.length < 2) throw new HttpError(400, "points는 2개 이상의 {x, y} 배열");
  if (!b.points.every((q) => q && finite(q.x) && finite(q.y))) throw new HttpError(400, "각 점은 숫자 x, y(m)가 필요합니다");
  const ver = typeof b.map_ver === "string" && b.map_ver.trim() ? b.map_ver.trim() : currentMapVer();
  db.transaction(() => {
    db.prepare("DELETE FROM WAYPOINT").run();
    const ins = db.prepare("INSERT INTO WAYPOINT (map_ver, seq, x, y) VALUES (?, ?, ?, ?)");
    b.points.forEach((q, i) => ins.run(ver, i + 1, round1(q.x), round1(q.y)));
  })();
  return overview().waypoints;
}

// ---------- 초기화
export function reset() {
  db.transaction(() => {
    db.prepare("DELETE FROM TRASH_POINT").run();
    db.prepare("DELETE FROM PATROL_RUN").run();
    db.prepare("DELETE FROM WAYPOINT").run();
    db.prepare("DELETE FROM sqlite_sequence").run(); // AUTOINCREMENT 번호도 처음부터
    insertAll(loadSeedJson());
  })();
}

