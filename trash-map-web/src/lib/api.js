// 서버 API. 원본은 테이블 정의서의 필드 이름을 그대로 쓰고, 시각은 ISO 문자열입니다.
//   waypoints: WAYPOINT(id, map_ver, seq, x, y)
//   runs:      PATROL_RUN(id, robot_id, map_ver, model_ver, started_at, ended_at, status, reached_wp, unlocalized_cnt)
//   points:    TRASH_POINT(id, run_id, x, y, image_path, conf, first_seen_at, last_seen_at, hit_count, status)
const BASE = "/api";

async function req(method, path, body) {
  const res = await fetch(BASE + path, {
    method,
    cache: "no-store",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined
  });
  const json = await res.json().catch(() => null);
  if (!res.ok) throw new Error(json?.error || `서버 응답 오류 (${res.status})`);
  return json;
}

export const api = {
  overview: () => req("GET", "/overview"),
  addPoint: (b) => req("POST", "/points", b),
  patchPoint: (id, b) => req("PATCH", `/points/${id}`, b),
  deletePoint: (id) => req("DELETE", `/points/${id}`),
  addWaypoint: (b) => req("POST", "/waypoints", b),
  deleteLastWaypoint: () => req("DELETE", "/waypoints/last"),
  reset: () => req("POST", "/reset")
};

// 화면용으로 시각을 Date로 바꾸고 label, first_seen, last_seen, image를 덧붙입니다.
export function normalize(raw) {
  return {
    waypoints: raw.waypoints.map((w) => ({ ...w })).sort((a, b) => a.seq - b.seq),
    runs: raw.runs.map((r) => ({ ...r, label: `순찰 #${r.id}`, started: new Date(r.started_at), ended: r.ended_at ? new Date(r.ended_at) : null })),
    points: raw.points.map((p) => ({ ...p, image: p.image_path || null, first_seen: new Date(p.first_seen_at), last_seen: new Date(p.last_seen_at) }))
  };
}
