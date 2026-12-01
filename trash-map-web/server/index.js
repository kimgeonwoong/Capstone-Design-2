// 쓰레기 지도 서버: 빌드된 화면(dist)과 API를 한 포트에서 제공합니다.
// 0.0.0.0으로 열기 때문에 같은 네트워크의 다른 PC·휴대폰에서 http://<이 컴퓨터 IP>:8080 으로 접속할 수 있습니다.
import express from "express";
import os from "node:os";
import path from "node:path";
import fs from "node:fs";
import { fileURLToPath } from "node:url";
import * as store from "./store.js";

const here = path.dirname(fileURLToPath(import.meta.url));
const DIST = path.join(here, "..", "dist");
const PORT = Number(process.env.PORT || 8080);
const HOST = process.env.HOST || "0.0.0.0";
// 탐지 사진 저장 폴더 (서버 data 폴더 안, git에는 올리지 않음). 화면에는 /uploads/파일명 으로 나갑니다.
const UPLOAD_DIR = process.env.UPLOAD_DIR || path.join(here, "data", "uploads");
fs.mkdirSync(UPLOAD_DIR, { recursive: true });
const removeUpload = (imagePath) => {
  // DB에 적힌 경로가 폴더 밖을 가리키지 못하도록 파일 이름만 씁니다.
  if (typeof imagePath !== "string" || !imagePath.startsWith("/uploads/")) return;
  fs.rmSync(path.join(UPLOAD_DIR, path.basename(imagePath)), { force: true });
};
const isJpeg = (b) => Buffer.isBuffer(b) && b.length > 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff;

store.init();
process.on("SIGINT", () => { store.close(); process.exit(0); });
process.on("SIGTERM", () => { store.close(); process.exit(0); });
const app = express();
app.use(express.json({ limit: "1mb" }));

const wrap = (fn) => (req, res) => {
  try {
    res.json(fn(req) ?? { ok: true });
  } catch (e) {
    if (e instanceof store.HttpError) return res.status(e.code).json({ error: e.message });
    console.error(e);
    res.status(500).json({ error: "서버 오류" });
  }
};
const idOf = (req) => {
  const id = Number(req.params.id);
  if (!Number.isInteger(id)) throw new store.HttpError(400, "잘못된 id");
  return id;
};

// 화면이 쓰는 API. 로봇(탐지 노드)도 같은 POST /api/points 로 지점을 올릴 수 있습니다.
app.get("/api/overview", (req, res) => { res.set("Cache-Control", "no-store"); res.json(store.overview()); });
app.post("/api/points", wrap((req) => store.addPoint(req.body || {})));
app.patch("/api/points/:id", wrap((req) => store.patchPoint(idOf(req), req.body || {})));
app.delete("/api/points/:id", wrap((req) => {
  const id = idOf(req);
  const img = store.pointById(id)?.image_path;
  store.deletePoint(id);
  removeUpload(img);
}));
// 로봇이 올리는 탐지 사진(JPEG 원본 바이트). 새 지점을 만든 직후 그 지점 id로 한 번 올립니다.
app.post("/api/points/:id/image", express.raw({ type: "image/jpeg", limit: "3mb" }), wrap((req) => {
  const id = idOf(req);
  const p = store.pointById(id);
  if (!p) throw new store.HttpError(404, "없는 지점입니다");
  if (!isJpeg(req.body)) throw new store.HttpError(400, "image/jpeg 본문(JPEG 파일)이 필요합니다");
  if (p.image_path) return { kept: true, point: p };          // 대표 사진은 최초 탐지 것을 유지
  const name = `p${id}-${Date.now()}.jpg`;
  fs.writeFileSync(path.join(UPLOAD_DIR, name), req.body);
  return store.setPointImage(id, `/uploads/${name}`);
}));
app.post("/api/waypoints", wrap((req) => store.addWaypoint(req.body || {})));
app.put("/api/waypoints", wrap((req) => store.replaceWaypoints(req.body || {})));
app.delete("/api/waypoints/last", wrap(() => store.deleteLastWaypoint()));
// 로봇용: 순찰 시작·갱신, 탐지 보고(반경 안이면 기존 지점에 병합), 위치 미확정 탐지 횟수
app.post("/api/runs", wrap((req) => store.startRun(req.body || {})));
app.patch("/api/runs/:id", wrap((req) => store.patchRun(idOf(req), req.body || {})));
app.post("/api/runs/:id/unlocalized", wrap((req) => store.addUnlocalized(idOf(req), req.body?.n ?? 1)));
app.post("/api/detections", wrap((req) => store.reportDetection(req.body || {})));
app.post("/api/reset", wrap(() => {
  store.reset();
  for (const f of fs.readdirSync(UPLOAD_DIR)) fs.rmSync(path.join(UPLOAD_DIR, f), { force: true });
}));
app.use("/api", (req, res) => res.status(404).json({ error: "없는 API입니다" }));

app.use("/uploads", express.static(UPLOAD_DIR, { maxAge: "1h" }));

if (fs.existsSync(DIST)) {
  app.use(express.static(DIST));
  app.get("*", (req, res) => res.sendFile(path.join(DIST, "index.html")));
} else {
  app.get("*", (req, res) => res.status(503).send("화면이 아직 빌드되지 않았습니다. 먼저 npm run build 를 실행하세요 (개발 중이면 npm run dev)."));
}

app.listen(PORT, HOST, () => {
  console.log(`\n쓰레기 지도 서버가 켜졌습니다 (포트 ${PORT}, 중복 병합 반경 ${store.DEDUP_RADIUS_M} m)`);
  console.log(`  이 컴퓨터:  http://localhost:${PORT}`);
  const nets = Object.values(os.networkInterfaces()).flat().filter((n) => n && n.family === "IPv4" && !n.internal);
  nets.forEach((n) => console.log(`  다른 기기:  http://${n.address}:${PORT}   (같은 Wi-Fi/공유기에 연결된 PC·휴대폰)`));
  console.log("  종료: Ctrl+C\n");
});
