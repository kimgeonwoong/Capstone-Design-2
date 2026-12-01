export default function Topbar({ runs, runId, onRun, mapKind, updatedAt, onRefresh }) {
  const chip = mapKind === "kakao" ? "카카오맵" : mapKind === "fallback" ? "대체 지도" : "불러오는 중";
  return (
    <header className="topbar">
      <h1>쓰레기 지도 뷰어<small>군산대학교 캠퍼스 자율 순찰</small></h1>
      <div className="topbar__right">
        <label className="field-inline">순찰
          <select value={runId} onChange={(e) => onRun(e.target.value)}>
            <option value="all">전체 순찰 (누적)</option>
            {runs.map((r) => <option key={r.id} value={r.id}>{r.label} · {r.status}</option>)}
          </select>
        </label>
        <span className="chip" data-kind={mapKind || "loading"} aria-live="polite">{chip}</span>
        {updatedAt && <span className="updated" title="자동 갱신">갱신 {updatedAt.toLocaleTimeString("ko-KR", { hour12: false })}</span>}
        <button type="button" className="btn" onClick={onRefresh}>새로고침</button>
      </div>
    </header>
  );
}
