import { fmtAgo, fmtTime } from "../lib/format.js";

export default function PointDetail({ point: p, latlng, edit, hint, onToggle, onHits }) {
  if (!p) {
    return (
      <section className="card" aria-labelledby="h-detail" aria-live="polite">
        <h2 id="h-detail">선택한 지점</h2>
        <p className="empty">지도의 핀이나 목록에서 지점을 선택하세요.</p>
      </section>
    );
  }
  const done = p.status === "수거";
  return (
    <section className="card" aria-labelledby="h-detail" aria-live="polite">
      <h2 id="h-detail">선택한 지점 P{p.id}</h2>
      <div className="detail">
        <div className="photo">{p.image ? <img src={p.image} alt="탐지 이미지" /> : <>탐지 이미지<br />(연동 전)</>}</div>
        <dl>
          <dt>지도 좌표</dt><dd>x {p.x.toFixed(1)} m · y {p.y.toFixed(1)} m</dd>
          <dt>위경도</dt><dd>{latlng ? `${latlng.lat.toFixed(6)}, ${latlng.lng.toFixed(6)}` : "–"}</dd>
          <dt>최초 확인</dt><dd>{fmtTime(p.first_seen)} <em>({fmtAgo(p.first_seen)})</em></dd>
          <dt>마지막 확인</dt><dd>{fmtTime(p.last_seen)} <em>({fmtAgo(p.last_seen)})</em></dd>
          <dt>탐지 횟수</dt><dd>{p.hit_count}회</dd>
          <dt>신뢰도</dt><dd>{p.conf == null ? "–" : p.conf.toFixed(2)}</dd>
          <dt>최초 발견</dt><dd>순찰 #{p.run_id}</dd>
          <dt>상태</dt><dd>{p.status}</dd>
        </dl>
      </div>
      {edit && (
        <div className="stepper">탐지 횟수
          <button type="button" aria-label="횟수 줄이기" onClick={() => onHits(-1)}>−</button>
          <b>{p.hit_count}</b>
          <button type="button" aria-label="횟수 늘리기" onClick={() => onHits(1)}>+</button>
        </div>
      )}
      <button type="button" className="btn btn--primary" onClick={onToggle}>{done ? "미수거로 되돌리기" : "수거 완료로 표시"}</button>
      <p className="hint">{hint}</p>
    </section>
  );
}
