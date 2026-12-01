// 카카오맵을 쓸 수 없을 때(키 없음·네트워크·도메인 오류)의 대체 지도.
// 위경도를 기준점 대비 미터 좌표로 바꿔 SVG에 그립니다. 지도 타일은 없고 격자만 보입니다.
import { toLocalMeters } from "../lib/geo.js";

const M_PER_DEG_LAT = 111320;

const NS = "http://www.w3.org/2000/svg";
const el = (tag, attrs = {}, text) => {
  const n = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) n.setAttribute(k, v);
  if (text !== undefined) n.textContent = text;
  return n;
};

export function createFallbackMap({ container, origin }) {
  container.innerHTML = "";
  container.classList.add("fallback-map");
  const svg = el("svg", { class: "fb-svg", role: "img", "aria-label": "대체 지도 (카카오맵 미연결)" });
  container.appendChild(svg);

  const ctl = document.createElement("div");
  ctl.className = "fb-zoom";
  ctl.innerHTML = '<button type="button" data-z="1" aria-label="확대">+</button><button type="button" data-z="-1" aria-label="축소">−</button>';
  container.appendChild(ctl);

  let scale = 3, tx = 0, ty = 0; // 1m당 px, 화면 중심 대비 이동(px)
  let data = { waypoints: [], route: [], pins: [], selectedId: null, onSelect: () => {} };
  const size = () => ({ w: container.clientWidth || 800, h: container.clientHeight || 500 });
  const m = (p) => toLocalMeters(p.lat, p.lng, origin);
  const toScreen = (p) => {
    const { w, h } = size(); const { e, n } = m(p);
    return [w / 2 + tx + e * scale, h / 2 + ty - n * scale];
  };

  function render() {
    const { w, h } = size();
    svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
    svg.replaceChildren();
    // 격자
    const steps = [5, 10, 20, 50, 100, 200, 500];
    const step = steps.find((s) => s * scale >= 70) || 500;
    const e0 = (-w / 2 - tx) / scale, e1 = (w / 2 - tx) / scale;
    const nBottom = (-h / 2 + ty) / scale, nTop = (h / 2 + ty) / scale;
    const gx = (e) => w / 2 + tx + e * scale, gy = (n) => h / 2 + ty - n * scale;
    for (let e = Math.ceil(e0 / step) * step; e <= e1; e += step) {
      svg.appendChild(el("line", { x1: gx(e), y1: 0, x2: gx(e), y2: h, class: "fb-grid" }));
      svg.appendChild(el("text", { x: gx(e) + 4, y: 14, class: "fb-gl" }, `${e} m`));
    }
    for (let n = Math.ceil(nBottom / step) * step; n <= nTop; n += step) {
      svg.appendChild(el("line", { x1: 0, y1: gy(n), x2: w, y2: gy(n), class: "fb-grid" }));
      svg.appendChild(el("text", { x: 4, y: gy(n) - 4, class: "fb-gl" }, `${n} m`));
    }
    // 순찰 경로
    if (data.route.length > 1) {
      svg.appendChild(el("polyline", { points: data.route.map((p) => toScreen(p).join(",")).join(" "), class: "fb-route" }));
    }
    // 웨이포인트
    data.waypoints.forEach((wp) => {
      const [x, y] = toScreen(wp);
      svg.appendChild(el("rect", { x: x - 6, y: y - 6, width: 12, height: 12, class: "fb-wp" }));
      svg.appendChild(el("text", { x: x + 9, y: y + 20, class: "fb-wpl" }, wp.name));
    });
    // 지점 핀
    data.pins.forEach((p) => {
      const sel = p.id === data.selectedId;
      const [x, y] = toScreen(p);
      const g = el("g", { "data-pin": p.id, class: `fb-pin ${p.status === "수거" ? "done" : "open"}${sel ? " sel" : ""}`, tabindex: 0, role: "button", "aria-label": `지점 P${p.id} · 탐지 ${p.hit}회` });
      if (sel) g.appendChild(el("circle", { cx: x, cy: y, r: 20, class: "fb-ring" }));
      g.appendChild(el("circle", { cx: x, cy: y, r: 13, class: "fb-dot" }));
      g.appendChild(el("text", { x, y: y + 4, class: "fb-n" }, String(p.hit)));
      const pick = () => data.onSelect(p.id);
      g.addEventListener("click", (e) => { e.stopPropagation(); pick(); });
      g.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); pick(); } });
      svg.appendChild(g);
    });
    // 축척 막대
    const barM = steps.find((s) => s * scale >= 60) || 500;
    svg.appendChild(el("rect", { x: 14, y: h - 26, width: barM * scale, height: 4, class: "fb-bar" }));
    svg.appendChild(el("text", { x: 14, y: h - 32, class: "fb-gl" }, `${barM} m`));
  }

  // 이동·확대
  let drag = null;
  svg.addEventListener("pointerdown", (e) => {
    if (e.target.closest("[data-pin]")) return;
    drag = { x: e.clientX, y: e.clientY, tx, ty };
    svg.setPointerCapture(e.pointerId);
  });
  svg.addEventListener("pointermove", (e) => {
    if (!drag) return;
    tx = drag.tx + (e.clientX - drag.x); ty = drag.ty + (e.clientY - drag.y); render();
  });
  let clickHandler = null;
  svg.addEventListener("pointerup", (e) => {
    const moved = drag ? Math.hypot(e.clientX - drag.x, e.clientY - drag.y) : 99;
    drag = null;
    if (clickHandler && moved < 4 && !e.target.closest("[data-pin]")) {
      const r = svg.getBoundingClientRect(); const { w, h } = size();
      const east = (e.clientX - r.left - w / 2 - tx) / scale, north = -(e.clientY - r.top - h / 2 - ty) / scale;
      clickHandler({ lat: origin.lat + north / M_PER_DEG_LAT, lng: origin.lng + east / (M_PER_DEG_LAT * Math.cos((origin.lat * Math.PI) / 180)) });
    }
  });
  svg.addEventListener("pointercancel", () => { drag = null; });
  const zoomAt = (factor, px, py) => {
    const { w, h } = size();
    const next = Math.min(30, Math.max(0.4, scale * factor));
    const k = next / scale;
    const cx = px - w / 2, cy = py - h / 2;
    tx = cx - (cx - tx) * k; ty = cy - (cy - ty) * k; scale = next; render();
  };
  svg.addEventListener("wheel", (e) => {
    e.preventDefault();
    const r = svg.getBoundingClientRect();
    zoomAt(e.deltaY < 0 ? 1.2 : 1 / 1.2, e.clientX - r.left, e.clientY - r.top);
  }, { passive: false });
  ctl.addEventListener("click", (e) => {
    const z = Number(e.target.closest("button")?.dataset.z || 0);
    if (z) { const { w, h } = size(); zoomAt(z > 0 ? 1.4 : 1 / 1.4, w / 2, h / 2); }
  });
  if (window.ResizeObserver) new ResizeObserver(render).observe(container);

  return {
    kind: "fallback",
    setCenter() { tx = 0; ty = 0; render(); },
    panTo(lat, lng) { const { e, n } = toLocalMeters(lat, lng, origin); tx = -e * scale; ty = n * scale; render(); },
    setMapType() {},
    resize: render,
    onMapClick(h) { clickHandler = h; },
    async geocode() { return null; },
    fit(points) {
      if (!points.length) return;
      const ms = points.map(m);
      const es = ms.map((q) => q.e), ns = ms.map((q) => q.n);
      const { w, h } = size();
      const spanE = Math.max(...es) - Math.min(...es) || 1, spanN = Math.max(...ns) - Math.min(...ns) || 1;
      scale = Math.min(30, Math.max(0.4, Math.min((w - 160) / spanE, (h - 160) / spanN)));
      tx = -((Math.max(...es) + Math.min(...es)) / 2) * scale;
      ty = ((Math.max(...ns) + Math.min(...ns)) / 2) * scale;
      render();
    },
    draw(d) { data = d; render(); }
  };
}
