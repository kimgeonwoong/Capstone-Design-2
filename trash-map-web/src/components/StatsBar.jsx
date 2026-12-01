export default function StatsBar({ wpCount, open, done, unlocalized, progress }) {
  return (
    <footer className="stats" aria-label="요약">
      <div className="stat"><b>{wpCount}곳</b><span>순찰 경로 지점</span></div>
      <div className="stat"><b>{open} · {done}</b><span>미수거 · 수거 완료</span></div>
      <div className="stat"><b>{unlocalized}건</b><span>위치 미확정 탐지 <em>(지도 핀에서 제외)</em></span></div>
      <div className="stat"><b>{progress}</b><span>순찰 진행</span></div>
    </footer>
  );
}
