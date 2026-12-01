export default function Filters({ value, onChange }) {
  const set = (k, v) => onChange({ ...value, [k]: v });
  return (
    <section className="card" aria-labelledby="h-filter">
      <h2 id="h-filter">필터</h2>
      <div className="filters">
        <label>상태
          <select value={value.status} onChange={(e) => set("status", e.target.value)}>
            <option value="all">전체</option><option value="미수거">미수거</option><option value="수거">수거 완료</option>
          </select>
        </label>
        <label>기간
          <select value={value.period} onChange={(e) => set("period", e.target.value)}>
            <option value="all">전체</option><option value="day">최근 24시간</option><option value="week">최근 7일</option>
          </select>
        </label>
        <label>최소 탐지 횟수
          <select value={value.hits} onChange={(e) => set("hits", Number(e.target.value))}>
            <option value={1}>1회 이상</option><option value={2}>2회 이상</option><option value={3}>3회 이상</option>
          </select>
        </label>
      </div>
    </section>
  );
}
