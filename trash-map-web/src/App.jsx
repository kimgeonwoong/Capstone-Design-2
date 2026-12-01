import { useEffect, useMemo, useRef, useState } from "react";
import { CONFIG } from "./config.js";
import { api } from "./lib/api.js";
import { latLngToMap, mapToLatLng } from "./lib/geo.js";
import { useData } from "./hooks/useData.js";
import Topbar from "./components/Topbar.jsx";
import Filters from "./components/Filters.jsx";
import PointList from "./components/PointList.jsx";
import PointDetail from "./components/PointDetail.jsx";
import StatsBar from "./components/StatsBar.jsx";
import EditBar from "./components/EditBar.jsx";
import MapView from "./components/MapView.jsx";

const ALL = "all";
const rot = CONFIG.GEOREF.rotation_deg || 0;

export default function App() {
  const { data, error, updatedAt, refresh } = useData();
  const [runId, setRunId] = useState(ALL);
  const [selectedId, setSelectedId] = useState(null);
  const [filters, setFilters] = useState({ status: "all", period: "all", hits: 1 });
  const [edit, setEdit] = useState(false);
  const [tool, setTool] = useState("addPoint");
  const [mapType, setMapType] = useState("road");
  const [fitToken, setFitToken] = useState(0);
  const [map, setMap] = useState({ kind: null, origin: null, reason: "" });
  const [notice, setNotice] = useState("");
  const lastPinAt = useRef(0); // 핀 클릭이 지도 클릭으로 중복 처리되는 것을 막는 용도
  const refit = () => setFitToken((t) => t + 1);

  // 순찰 하나를 고르면 그 순찰이 처음 발견한 지점만 보입니다 (TRASH_POINT.run_id).
  const inRun = (p) => runId === ALL || p.run_id === runId;
  const visible = useMemo(() => {
    if (!data) return [];
    const now = Date.now();
    const lim = filters.period === "day" ? 86400000 : filters.period === "week" ? 7 * 86400000 : Infinity;
    return data.points
      .filter((p) => runId === ALL || p.run_id === runId)
      .filter((p) => filters.status === "all" || p.status === filters.status)
      .filter((p) => p.hit_count >= filters.hits)
      .filter((p) => now - p.last_seen.getTime() <= lim)
      .sort((a, b) => b.last_seen - a.last_seen);
  }, [data, runId, filters]);
  const selected = visible.find((p) => p.id === selectedId) || null;
  const latlng = selected && map.origin ? mapToLatLng(selected.x, selected.y, map.origin, rot) : null;

  // 지도와 데이터가 처음 모두 준비되면 한 번 전체 보기
  const ready = !!data && !!map.origin;
  useEffect(() => { if (ready) refit(); }, [ready]);

  const run = runId === ALL || !data ? null : data.runs.find((r) => r.id === runId);
  const stats = useMemo(() => {
    if (!data) return { wpCount: "–", open: "–", done: "–", unlocalized: "–", progress: "–" };
    const pts = data.points.filter((p) => runId === ALL || p.run_id === runId);
    const open = pts.filter((p) => p.status === "미수거").length;
    return {
      wpCount: data.waypoints.length, open, done: pts.length - open,
      unlocalized: run ? run.unlocalized_cnt : data.runs.reduce((a, r) => a + r.unlocalized_cnt, 0),
      progress: run ? `${run.reached_wp} / ${data.waypoints.length}` : "–"
    };
  }, [data, runId, run]);

  // 서버에 쓰고 다시 불러오기. 실패하면 안내 문구를 보여 줍니다.
  const act = async (fn) => {
    try { setNotice(""); const r = await fn(); await refresh(); return r; }
    catch (e) { setNotice(e.message); }
  };

  const select = (id) => { lastPinAt.current = Date.now(); setSelectedId(id); };
  const changeFilters = (f) => { setFilters(f); refit(); };
  const changeRun = (v) => { setRunId(v === ALL ? ALL : Number(v)); setSelectedId(null); refit(); };

  const onMapClick = (g) => {
    if (!edit || Date.now() - lastPinAt.current < 300) return;
    const { x, y } = latLngToMap(g.lat, g.lng, map.origin, rot);
    if (tool === "addPoint") {
      act(async () => { const p = await api.addPoint({ x, y, run_id: runId === ALL ? undefined : runId }); setSelectedId(p.id); });
    } else if (tool === "move") {
      if (selectedId) act(() => api.patchPoint(selectedId, { x, y }));
    } else {
      act(() => api.addWaypoint({ x, y }));
    }
  };

  const exportJson = async () => {
    try {
      const blob = new Blob([JSON.stringify(await api.overview(), null, 2)], { type: "application/json" });
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob); a.download = "trash-map.json"; a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    } catch (e) { setNotice(e.message); }
  };
  const resetAll = async () => {
    if (!window.confirm("서버에 저장된 모든 변경을 지우고 처음 샘플 상태로 되돌릴까요? (모든 기기에 적용됩니다)")) return;
    await act(() => api.reset());
    setRunId(ALL); setSelectedId(null); refit();
  };

  const banners = [];
  if (map.kind === "fallback") banners.push(`대체 지도로 표시 중 — ${map.reason}`);
  if (error) banners.push(data ? `서버에 연결할 수 없습니다 (${error}). 마지막으로 받은 데이터를 보여 줍니다.` : `데이터를 불러오지 못했습니다: ${error}`);
  if (notice) banners.push(notice);

  return (
    <div className={`app${edit ? " is-editing" : ""}`}>
      <Topbar runs={data?.runs || []} runId={runId} onRun={changeRun} mapKind={map.kind} updatedAt={updatedAt} onRefresh={refresh} />

      <main className="layout">
        <section className="mapwrap" aria-label="지도">
          <MapView
            waypoints={data?.waypoints || []} points={visible} selectedPoint={selected}
            onSelect={select} onMapClick={onMapClick} fitToken={fitToken} mapType={mapType}
            onReady={(m) => setMap(m)}
          />
          {banners.length > 0 && <div className="banner" role="status">{banners.map((b, i) => <div key={i}>{b}</div>)}</div>}
          <div className="maptools">
            {map.kind === "kakao" && (
              <div className="seg">
                <button type="button" className={mapType === "road" ? "is-on" : ""} onClick={() => setMapType("road")}>지도</button>
                <button type="button" className={mapType === "sky" ? "is-on" : ""} onClick={() => setMapType("sky")}>스카이뷰</button>
              </div>
            )}
            <button type="button" className="btn btn--sm" onClick={refit}>전체 보기</button>
            <button type="button" className="btn btn--sm" aria-pressed={edit} onClick={() => setEdit((v) => !v)}>편집 모드</button>
          </div>
          {edit && (
            <EditBar
              tool={tool} onTool={setTool} selectedId={selectedId}
              onDelPoint={() => selectedId && act(async () => { await api.deletePoint(selectedId); setSelectedId(null); })}
              onDelWp={() => act(() => api.deleteLastWaypoint())}
              onExport={exportJson} onReset={resetAll}
            />
          )}
          <div className="legend" aria-label="범례">
            <span><i className="dot dot--open" />미수거 <em>(숫자 = 탐지 횟수)</em></span>
            <span><i className="dot dot--done" />수거 완료</span>
            <span><i className="sq" />웨이포인트</span>
            <span><i className="dash" />순찰 경로</span>
          </div>
        </section>

        <aside className="panel">
          <Filters value={filters} onChange={changeFilters} />
          <PointList list={visible} selectedId={selectedId} onSelect={select} />
          <PointDetail
            point={selected} latlng={latlng} edit={edit}
            hint={edit ? "편집 내용은 서버에 저장되어 모든 기기에 반영됩니다." : ""}
            onToggle={() => selected && act(() => api.patchPoint(selected.id, { status: selected.status === "수거" ? "미수거" : "수거" }))}
            onHits={(d) => selected && act(() => api.patchPoint(selected.id, { hit_count: Math.max(1, selected.hit_count + d) }))}
          />
        </aside>
      </main>

      <StatsBar {...stats} />
    </div>
  );
}
