// 카카오맵 JavaScript SDK 어댑터.
// 필요한 설정: 카카오 디벨로퍼스에서 (1) JavaScript 키 사용, (2) 플랫폼 > Web에 사이트 도메인 등록,
// (3) 카카오맵 > 사용 설정 ON.
const SDK_URL = "https://dapi.kakao.com/v2/maps/sdk.js";

function loadSdk(key, timeoutMs = 8000) {
  return new Promise((resolve, reject) => {
    if (window.kakao && window.kakao.maps && window.kakao.maps.Map) return resolve();
    const s = document.createElement("script");
    s.src = `${SDK_URL}?appkey=${encodeURIComponent(key)}&autoload=false&libraries=services`;
    const timer = setTimeout(() => reject(new Error("카카오 지도 SDK 응답 시간 초과")), timeoutMs);
    s.onload = () => {
      clearTimeout(timer);
      if (!window.kakao || !window.kakao.maps) {
        return reject(new Error("SDK는 받았지만 초기화에 실패했습니다 (키·도메인·카카오맵 사용 설정 확인)"));
      }
      window.kakao.maps.load(() => resolve());
    };
    s.onerror = () => {
      clearTimeout(timer);
      reject(new Error("카카오 지도 SDK를 불러오지 못했습니다 (네트워크·키·도메인 확인)"));
    };
    document.head.appendChild(s);
  });
}

function pinElement(p, selected, onSelect) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = `pin ${p.status === "수거" ? "pin--done" : "pin--open"}${selected ? " is-selected" : ""}`;
  b.textContent = String(p.hit);
  b.title = `지점 P${p.id} · 탐지 ${p.hit}회`;
  b.setAttribute("aria-label", b.title);
  b.addEventListener("click", (e) => { e.stopPropagation(); onSelect(p.id); });
  return b;
}

function waypointElement(w) {
  const d = document.createElement("div");
  d.className = "wp";
  d.innerHTML = `<i></i><span>${w.name}</span>`;
  return d;
}

export async function createKakaoMap({ el, key, center, level }) {
  await loadSdk(key);
  const { maps } = window.kakao;
  const map = new maps.Map(el, { center: new maps.LatLng(center.lat, center.lng), level });
  map.addControl(new maps.ZoomControl(), maps.ControlPosition.RIGHT);

  let overlays = [];
  let line = null;
  const clear = () => {
    overlays.forEach((o) => o.setMap(null));
    overlays = [];
    if (line) { line.setMap(null); line = null; }
  };
  const ll = (p) => new maps.LatLng(p.lat, p.lng);

  return {
    kind: "kakao",
    setCenter(lat, lng) { map.setCenter(new maps.LatLng(lat, lng)); },
    panTo(lat, lng) { map.panTo(new maps.LatLng(lat, lng)); },
    setMapType(type) { map.setMapTypeId(type === "sky" ? maps.MapTypeId.HYBRID : maps.MapTypeId.ROADMAP); },
    resize() { map.relayout(); },
    onMapClick(handler) {
      maps.event.addListener(map, "click", (e) => handler({ lat: e.latLng.getLat(), lng: e.latLng.getLng() }));
    },
    geocode(address) {
      return new Promise((resolve) => {
        if (!maps.services) return resolve(null);
        new maps.services.Geocoder().addressSearch(address, (result, status) => {
          if (status === maps.services.Status.OK && result[0]) resolve({ lat: Number(result[0].y), lng: Number(result[0].x) });
          else resolve(null);
        });
      });
    },
    fit(points) {
      if (!points.length) return;
      const bounds = new maps.LatLngBounds();
      points.forEach((p) => bounds.extend(ll(p)));
      map.setBounds(bounds, 70, 70, 70, 70);
    },
    draw({ waypoints, route, pins, selectedId, onSelect }) {
      clear();
      if (route.length > 1) {
        line = new maps.Polyline({
          path: route.map(ll), strokeWeight: 3, strokeColor: "#4F81BD", strokeOpacity: 0.9, strokeStyle: "shortdash"
        });
        line.setMap(map);
      }
      waypoints.forEach((w) => {
        const o = new maps.CustomOverlay({ position: ll(w), content: waypointElement(w), xAnchor: 0, yAnchor: 0, zIndex: 1 });
        o.setMap(map); overlays.push(o);
      });
      pins.forEach((p) => {
        const sel = p.id === selectedId;
        const o = new maps.CustomOverlay({
          position: ll(p), content: pinElement(p, sel, onSelect), xAnchor: 0.5, yAnchor: 0.5, zIndex: sel ? 10 : 5
        });
        o.setMap(map); overlays.push(o);
      });
    }
  };
}
