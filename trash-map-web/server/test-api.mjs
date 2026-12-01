// API·DB 동작 확인: 임시 DB로 서버를 띄워 요청을 보내 봅니다. (npm run test:api)
import { spawn } from "node:child_process";
import os from "node:os";
import path from "node:path";
import fs from "node:fs";
import assert from "node:assert/strict";
import Database from "better-sqlite3";

const PORT = 18080, base = `http://127.0.0.1:${PORT}/api`;
const dbPath = path.join(os.tmpdir(), `trashmap-test-${Date.now()}.db`);
const uploadDir = fs.mkdtempSync(path.join(os.tmpdir(), "trashmap-up-"));
const srv = spawn("node", ["server/index.js"], { env: { ...process.env, PORT: String(PORT), DB_PATH: dbPath, DEDUP_RADIUS_M: "2", UPLOAD_DIR: uploadDir }, stdio: "ignore" });
const call = async (m, p, b) => {
  const r = await fetch(base + p, { method: m, headers: { "Content-Type": "application/json" }, body: b !== undefined ? JSON.stringify(b) : undefined });
  return { s: r.status, j: await r.json().catch(() => null) };
};
const ok = (r, code = 200) => { assert.equal(r.s, code, JSON.stringify(r.j)); return r.j; };

try {
  for (let i = 0; i < 50; i++) { try { await fetch(base + "/overview"); break; } catch { await new Promise((r) => setTimeout(r, 100)); } }

  // 1) 시드와 기본 조회
  let o = ok(await call("GET", "/overview"));
  assert.ok(o.waypoints.length >= 2 && o.points.length >= 1 && o.runs.length >= 1);
  assert.match(o.points[0].last_seen_at, /^\d{4}-\d\d-\d\dT/);
  const n0 = o.points.length, run = o.runs[0].id; // runs는 최신순

  // 2) 직접 추가·수정·삭제 (편집 모드)
  let p = ok(await call("POST", "/points", { x: 10.26, y: -3 }));
  assert.equal(p.x, 10.3); assert.equal(p.status, "미수거"); assert.equal(p.hit_count, 1); assert.equal(p.run_id, run);
  p = ok(await call("PATCH", `/points/${p.id}`, { status: "수거", hit_count: 4, x: 1, y: 2 }));
  assert.deepEqual([p.status, p.hit_count, p.x], ["수거", 4, 1]);
  for (const bad of [{ status: "엉뚱" }, { hit_count: 0 }, { x: 1 }]) assert.equal((await call("PATCH", `/points/${p.id}`, bad)).s, 400);
  assert.equal((await call("PATCH", "/points/9999", { status: "수거" })).s, 404);
  assert.equal((await call("POST", "/points", { x: "a" })).s, 400);
  assert.equal((await call("POST", "/points", { x: 1, y: 1, run_id: 9999 })).s, 400);
  ok(await call("DELETE", `/points/${p.id}`));
  assert.equal((await call("DELETE", `/points/${p.id}`)).s, 404);

  // 3) 순찰 시작·갱신
  const r = ok(await call("POST", "/runs", { robot_id: "robot-01", model_ver: "yolo11s-s2" }));
  assert.equal(r.status, "진행 중"); assert.equal(r.ended_at, null); assert.equal(r.reached_wp, 0); assert.equal(r.model_ver, "yolo11s-s2");
  assert.equal(ok(await call("PATCH", `/runs/${r.id}`, { reached_wp: 3 })).reached_wp, 3);
  assert.equal((await call("PATCH", `/runs/${r.id}`, { status: "엉뚱" })).s, 400);
  assert.equal((await call("PATCH", `/runs/${r.id}`, { reached_wp: -1 })).s, 400);
  assert.equal((await call("PATCH", "/runs/9999", { reached_wp: 1 })).s, 404);

  // 4) 탐지 중복 병합: 반경 2 m 안이면 합치고 밖이면 새 지점
  const far = { x: 500, y: 500 }; // 기존 지점과 멀리 떨어진 자리
  let d = ok(await call("POST", "/detections", { ...far, conf: 0.6, run_id: r.id }));
  assert.equal(d.merged, false); assert.equal(d.point.hit_count, 1); assert.equal(d.point.run_id, r.id);
  const pid = d.point.id;
  d = ok(await call("POST", "/detections", { x: 500.9, y: 500.9, conf: 0.8, run_id: r.id }));   // 거리 약 1.27 m → 병합
  assert.equal(d.merged, true); assert.equal(d.point.id, pid); assert.equal(d.point.hit_count, 2); assert.equal(d.point.conf, 0.8);
  assert.ok(d.distance_m >= 1.2 && d.distance_m <= 1.3);
  d = ok(await call("POST", "/detections", { x: 503, y: 500, run_id: r.id }));                   // 3 m → 새 지점
  assert.equal(d.merged, false); assert.notEqual(d.point.id, pid);
  // 수거된 지점과는 병합하지 않는다 (같은 자리에 다시 버려진 것)
  ok(await call("PATCH", `/points/${pid}`, { status: "수거" }));
  d = ok(await call("POST", "/detections", { ...far, run_id: r.id }));
  assert.equal(d.merged, false); assert.notEqual(d.point.id, pid);
  assert.equal((await call("POST", "/detections", { x: 1, y: 1, conf: 2 })).s, 400);
  assert.equal((await call("POST", "/detections", { x: 1 })).s, 400);

  // 5) 위치 미확정 카운트
  const before = ok(await call("GET", "/overview")).runs.find((q) => q.id === r.id).unlocalized_cnt;
  assert.equal(ok(await call("POST", `/runs/${r.id}/unlocalized`, { n: 2 })).unlocalized_cnt, before + 2);
  assert.equal(ok(await call("POST", `/runs/${r.id}/unlocalized`)).unlocalized_cnt, before + 3);
  assert.equal((await call("POST", `/runs/${r.id}/unlocalized`, { n: 0 })).s, 400);
  assert.equal((await call("POST", "/runs/9999/unlocalized")).s, 404);

  // 6) 순찰 종료 시 종료 시각이 찍힌다
  const fin = ok(await call("PATCH", `/runs/${r.id}`, { status: "완료" }));
  assert.equal(fin.status, "완료"); assert.match(fin.ended_at, /^\d{4}-/);

  // 7) 웨이포인트 추가·삭제·전체 교체
  o = ok(await call("GET", "/overview")); const w0 = o.waypoints.length;
  assert.equal(ok(await call("POST", "/waypoints", { x: 5, y: 5 })).seq, w0 + 1);
  ok(await call("DELETE", "/waypoints/last"));
  const wps = ok(await call("PUT", "/waypoints", { map_ver: "map-v2", points: [{ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 10, y: 10 }] }));
  assert.deepEqual(wps.map((w) => [w.seq, w.map_ver]), [[1, "map-v2"], [2, "map-v2"], [3, "map-v2"]]);
  assert.equal((await call("PUT", "/waypoints", { points: [{ x: 1, y: 1 }] })).s, 400);

  // 8) DB 파일 직접 확인: 제약 조건과 외래키
  const raw = new Database(dbPath, { readonly: true });
  assert.equal(raw.prepare("SELECT COUNT(*) c FROM TRASH_POINT").get().c, ok(await call("GET", "/overview")).points.length);
  assert.deepEqual(raw.prepare("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name").all().map((t) => t.name), ["PATROL_RUN", "TRASH_POINT", "WAYPOINT"]);
  raw.close();
  const rw = new Database(dbPath); rw.pragma("foreign_keys = ON");
  assert.throws(() => rw.prepare("INSERT INTO TRASH_POINT (run_id,x,y,first_seen_at,last_seen_at) VALUES (9999,0,0,'t','t')").run(), /FOREIGN KEY/);
  assert.throws(() => rw.prepare("INSERT INTO TRASH_POINT (run_id,x,y,first_seen_at,last_seen_at,status) VALUES (12,0,0,'t','t','x')").run(), /CHECK/);
  assert.throws(() => rw.prepare("INSERT INTO WAYPOINT (map_ver,seq,x,y) VALUES ('map-v2',1,0,0)").run(), /UNIQUE/);
  rw.close();

  // 8-2) 탐지 사진 업로드: 새 지점에 한 번 올리면 /uploads 로 열리고, 이미 있으면 바꾸지 않는다
  const jpg = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.from("fake-jpeg-body"), Buffer.from([0xff, 0xd9])]);
  const up = (id, body, type = "image/jpeg") => fetch(`${base}/points/${id}/image`, { method: "POST", headers: { "Content-Type": type }, body });
  d = ok(await call("POST", "/detections", { x: 700, y: 700, conf: 0.7, run_id: r.id }));
  assert.equal(d.point.image_path, null);
  let u = await up(d.point.id, jpg); assert.equal(u.status, 200);
  let uj = await u.json(); assert.equal(uj.kept, false); assert.match(uj.point.image_path, /^\/uploads\/p\d+-\d+\.jpg$/);
  const img = await fetch(`http://127.0.0.1:${PORT}${uj.point.image_path}`);
  assert.equal(img.status, 200); assert.match(img.headers.get("content-type"), /image\/jpeg/);
  assert.deepEqual(Buffer.from(await img.arrayBuffer()), jpg);
  assert.equal(ok(await call("GET", "/overview")).points.find((q) => q.id === d.point.id).image_path, uj.point.image_path);
  uj = await (await up(d.point.id, jpg)).json(); assert.equal(uj.kept, true);                 // 두 번째는 유지
  assert.equal(fs.readdirSync(uploadDir).length, 1);
  assert.equal((await up(d.point.id, Buffer.from("not a jpeg"))).status, 400);                // JPEG가 아님
  assert.equal((await up(d.point.id, jpg, "text/plain")).status, 400);                        // 형식 틀림
  assert.equal((await up(999999, jpg)).status, 404);                                          // 없는 지점
  ok(await call("DELETE", `/points/${d.point.id}`));                                          // 지점을 지우면 사진 파일도 삭제
  assert.equal(fs.readdirSync(uploadDir).length, 0);

  // 9) 초기화
  await call("POST", "/points", { x: 0, y: 0 });
  ok(await call("POST", "/reset"));
  o = ok(await call("GET", "/overview")); assert.equal(o.points.length, n0);
  console.log("API·DB 테스트 통과");
} catch (e) { console.error("실패:", e); process.exitCode = 1; }
finally { srv.kill(); await new Promise((r) => setTimeout(r, 300)); for (const f of [dbPath, dbPath + "-wal", dbPath + "-shm"]) fs.rmSync(f, { force: true }); fs.rmSync(uploadDir, { recursive: true, force: true }); }
