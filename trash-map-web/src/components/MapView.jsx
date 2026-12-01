import { useEffect, useRef, useState } from "react";
import { CONFIG } from "../config.js";
import { mapToLatLng } from "../lib/geo.js";
import { createKakaoMap } from "../map/kakao.js";
import { createFallbackMap } from "../map/fallback.js";

// 지도 어댑터(카카오맵 또는 대체 지도)를 한 번 만들고, 데이터가 바뀔 때마다 다시 그립니다.
// 지도 안쪽 DOM은 어댑터가 직접 관리하므로 지도 div에는 React 자식을 넣지 않습니다.
export default function MapView({ waypoints, points, selectedPoint, onSelect, onMapClick, fitToken, mapType, onReady }) {
  const elRef = useRef(null);
  const [adapter, setAdapter] = useState(null);
  const [origin, setOrigin] = useState(null);
  const live = useRef({});
  live.current = { onSelect, onMapClick, onReady, waypoints, points, selectedPoint };

  // 시작: 카카오맵을 시도하고, 안 되면 대체 지도로 전환합니다.
  useEffect(() => {
    let dead = false;
    (async () => {
      const el = elRef.current;
      const { KAKAO_JS_KEY, CAMPUS, GEOREF } = CONFIG;
      let ad = null, reason = "", org = GEOREF.origin;
      if (KAKAO_JS_KEY) {
        try { ad = await createKakaoMap({ el, key: KAKAO_JS_KEY, center: CAMPUS.fallback, level: CAMPUS.level }); }
        catch (e) { reason = e.message; }
      } else {
        reason = "카카오 JavaScript 키가 비어 있습니다 (.env 의 VITE_KAKAO_JS_KEY).";
      }
      if (dead) return;
      if (ad) {
        if (!org) org = (await ad.geocode(CAMPUS.address)) || CAMPUS.fallback;
        if (dead) return;
        ad.setCenter(org.lat, org.lng);
      } else {
        org = org || CAMPUS.fallback;
        ad = createFallbackMap({ container: el, origin: org });
      }
      ad.onMapClick((g) => live.current.onMapClick?.(g));
      setOrigin(org);
      setAdapter(ad);
      live.current.onReady?.({ kind: ad.kind, origin: org, reason });
    })();
    return () => { dead = true; };
  }, []);

  const toLL = (p) => mapToLatLng(p.x, p.y, origin, CONFIG.GEOREF.rotation_deg || 0);

  // 그리기 (경로·웨이포인트·핀)
  useEffect(() => {
    if (!adapter || !origin) return;
    const route = waypoints.map(toLL);
    const wps = waypoints.map((w) => ({ ...w, name: `W${w.seq}`, ...toLL(w) }));
    const pins = points.map((p) => ({ id: p.id, hit: p.hit_count, status: p.status, ...toLL(p) }));
    adapter.draw({ waypoints: wps, route, pins, selectedId: selectedPoint?.id ?? null, onSelect: (id) => live.current.onSelect(id) });
  }, [adapter, origin, waypoints, points, selectedPoint?.id]);

  // 전체 보기 (순찰·필터가 바뀌었거나 "전체 보기"를 눌렀을 때)
  useEffect(() => {
    if (!adapter || !origin) return;
    const { waypoints: w, points: p } = live.current;
    adapter.fit([...w.map(toLL), ...p.map(toLL)]);
  }, [adapter, origin, fitToken]);

  // 선택한 지점으로 이동
  useEffect(() => {
    const p = live.current.selectedPoint;
    if (!adapter || !origin || !p) return;
    const g = toLL(p);
    adapter.panTo(g.lat, g.lng);
  }, [adapter, origin, selectedPoint?.id]);

  useEffect(() => { adapter?.setMapType(mapType); }, [adapter, mapType]);

  // 창 크기가 바뀌면(폰 회전 포함) 지도 크기를 다시 맞춥니다.
  useEffect(() => {
    if (!adapter) return;
    const fn = () => adapter.resize();
    window.addEventListener("resize", fn);
    const ro = window.ResizeObserver ? new ResizeObserver(fn) : null;
    ro?.observe(elRef.current);
    return () => { window.removeEventListener("resize", fn); ro?.disconnect(); };
  }, [adapter]);

  return <div id="map" ref={elRef} />;
}
