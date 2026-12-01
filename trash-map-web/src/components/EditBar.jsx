const HINT = {
  addPoint: () => "지도를 클릭(터치)하면 그 위치에 쓰레기 지점이 추가됩니다.",
  move: (sel) => (sel ? `지도를 클릭하면 P${sel}을(를) 그 위치로 옮깁니다.` : "먼저 옮길 지점을 선택한 뒤 지도를 클릭하세요."),
  addWp: () => "지도를 클릭하면 순찰 경로 끝에 웨이포인트가 추가됩니다."
};

export default function EditBar({ tool, onTool, selectedId, onDelPoint, onDelWp, onExport, onReset }) {
  return (
    <div className="editbar">
      <div className="editbar__row">
        <div className="seg">
          {[["addPoint", "쓰레기 지점 추가"], ["move", "선택 지점 이동"], ["addWp", "웨이포인트 추가"]].map(([k, label]) => (
            <button key={k} type="button" className={tool === k ? "is-on" : ""} onClick={() => onTool(k)}>{label}</button>
          ))}
        </div>
        <button type="button" className="btn btn--sm" onClick={onDelPoint} disabled={!selectedId}>선택 지점 삭제</button>
        <button type="button" className="btn btn--sm" onClick={onDelWp}>마지막 웨이포인트 삭제</button>
        <button type="button" className="btn btn--sm" onClick={onExport}>JSON 내려받기</button>
        <button type="button" className="btn btn--sm" onClick={onReset}>처음 상태로</button>
      </div>
      <p className="editbar__hint">{HINT[tool](selectedId)}</p>
    </div>
  );
}
