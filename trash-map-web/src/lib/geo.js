// SLAM 지도 좌표(m, x 동쪽·y 북쪽 기준을 rotation_deg만큼 회전) ↔ 위경도 변환.
// 짧은 거리(수 km 이내)에서 쓰는 평면 근사입니다.
const M_PER_DEG_LAT = 111320;

export function mapToLatLng(x, y, origin, rotationDeg = 0) {
  const t = (rotationDeg * Math.PI) / 180;
  const east = x * Math.cos(t) - y * Math.sin(t);
  const north = x * Math.sin(t) + y * Math.cos(t);
  const lat = origin.lat + north / M_PER_DEG_LAT;
  const lng = origin.lng + east / (M_PER_DEG_LAT * Math.cos((origin.lat * Math.PI) / 180));
  return { lat, lng };
}

export function latLngToMap(lat, lng, origin, rotationDeg = 0) {
  const north = (lat - origin.lat) * M_PER_DEG_LAT;
  const east = (lng - origin.lng) * M_PER_DEG_LAT * Math.cos((origin.lat * Math.PI) / 180);
  const t = (rotationDeg * Math.PI) / 180;
  return { x: east * Math.cos(t) + north * Math.sin(t), y: -east * Math.sin(t) + north * Math.cos(t) };
}

// 대체 지도용: 기준점 대비 동쪽·북쪽 거리(m)
export function toLocalMeters(lat, lng, origin) {
  return {
    e: (lng - origin.lng) * M_PER_DEG_LAT * Math.cos((origin.lat * Math.PI) / 180),
    n: (lat - origin.lat) * M_PER_DEG_LAT
  };
}
