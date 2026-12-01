import { useEffect, useRef } from "react";
import { fmtTime } from "../lib/format.js";

export default function PointList({ list, selectedId, onSelect }) {
  const selRef = useRef(null);
  useEffect(() => { selRef.current?.scrollIntoView({ block: "nearest" }); }, [selectedId]);
  return (
    <section className="card card--list" aria-labelledby="h-list">
      <h2 id="h-list">지점 목록 <small>최근 확인순 · {list.length}곳</small></h2>
      <ul className="plist">
        {list.length === 0 && <li className="empty">조건에 맞는 지점이 없습니다.</li>}
        {list.map((p) => (
          <li key={p.id}>
            <button type="button" ref={p.id === selectedId ? selRef : null} className={`prow${p.id === selectedId ? " is-sel" : ""}`} onClick={() => onSelect(p.id)}>
              <i className={`dot ${p.status === "수거" ? "dot--done" : "dot--open"}`} />
              <b>P{p.id}</b><span>{p.status} · {p.hit_count}회</span><time>{fmtTime(p.last_seen)}</time>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
