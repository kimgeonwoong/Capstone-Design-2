"""캠퍼스 보행/도로 그래프(OSM 캐시) 기반 최단경로.
- 지점을 가장 가까운 도로 선분에 스냅한 뒤 Dijkstra로 실제 이동 경로(polyline)와 거리를 계산
- 건물을 가로지르는 직선 대신 도로를 따라가는 경로를 반환
"""
import heapq, json, math, os
from functools import lru_cache

_HERE = os.path.dirname(os.path.abspath(__file__))
_CACHE = os.path.join(_HERE, "osm_cache_campus.json")
K = 111320.0

_coords = {}   # node_id -> (lat, lng)
_adj = {}      # node_id -> {node_id: meters}
_edges = []    # (a, b)
_ready = False


def _dist(a, b):
    dy = (b[0] - a[0]) * K
    dx = (b[1] - a[1]) * K * math.cos(math.radians(a[0]))
    return math.hypot(dx, dy)


def _load():
    global _ready
    if _ready:
        return bool(_adj)
    _ready = True
    try:
        with open(_CACHE, encoding="utf-8") as f:
            els = json.load(f)
        els = els["elements"] if isinstance(els, dict) else els
    except Exception:
        return False
    coords, adj = {}, {}
    for w in els:
        if w.get("type") != "way" or "nodes" not in w or "geometry" not in w:
            continue
        ids = w["nodes"]
        for nid, g in zip(ids, w["geometry"]):
            coords[nid] = (g["lat"], g["lon"])
        for a, b in zip(ids, ids[1:]):
            if a == b:
                continue
            d = _dist(coords[a], coords[b])
            adj.setdefault(a, {})[b] = d
            adj.setdefault(b, {})[a] = d
    # 가장 큰 연결 요소만 사용 (스냅 후 경로 없음 방지)
    seen, best = set(), []
    for s in adj:
        if s in seen:
            continue
        comp, st = [], [s]
        seen.add(s)
        while st:
            u = st.pop()
            comp.append(u)
            for v in adj[u]:
                if v not in seen:
                    seen.add(v)
                    st.append(v)
        if len(comp) > len(best):
            best = comp
    keep = set(best)
    for n in list(adj):
        if n not in keep:
            del adj[n]
    _coords.update({n: coords[n] for n in keep})
    _adj.update(adj)
    seen_e = set()
    for a in _adj:
        for b in _adj[a]:
            if (b, a) not in seen_e:
                seen_e.add((a, b))
                _edges.append((a, b))
    return bool(_adj)


def available() -> bool:
    return _load()


@lru_cache(maxsize=4096)
def _snap(lat, lng):
    """가장 가까운 선분 위 점 -> (edge(a,b), t, (lat,lng), offset_m)"""
    best = None
    cl = math.cos(math.radians(lat))
    for a, b in _edges:
        ay, ax = _coords[a]
        by, bx = _coords[b]
        # 지역 평면(m)
        abx, aby = (bx - ax) * K * cl, (by - ay) * K
        apx, apy = (lng - ax) * K * cl, (lat - ay) * K
        L2 = abx * abx + aby * aby
        t = 0.0 if L2 == 0 else max(0.0, min(1.0, (apx * abx + apy * aby) / L2))
        px, py = abx * t, aby * t
        d = math.hypot(apx - px, apy - py)
        if best is None or d < best[0]:
            best = (d, a, b, t, (ay + (by - ay) * t, ax + (bx - ax) * t))
    d, a, b, t, pt = best
    return (a, b), t, pt, d


@lru_cache(maxsize=4096)
def _route(lat1, lng1, lat2, lng2):
    (e1, t1, p1, o1) = _snap(lat1, lng1)
    (e2, t2, p2, o2) = _snap(lat2, lng2)
    S, T = -1, -2
    virt = {S: p1, T: p2}
    extra = {S: {}, T: {}}      # 가상 노드 간선
    patch = {}                  # 기존 노드에 추가되는 간선

    def attach(v, edge, t, p):
        a, b = edge
        da, db = _dist(_coords[a], p), _dist(_coords[b], p)
        extra[v][a] = da
        extra[v][b] = db
        patch.setdefault(a, {})[v] = da
        patch.setdefault(b, {})[v] = db

    attach(S, e1, t1, p1)
    attach(T, e2, t2, p2)
    if e1 == e2 or set(e1) == set(e2):
        d = _dist(p1, p2)
        extra[S][T] = d
        extra[T][S] = d

    def nbrs(u):
        if u in extra:
            return extra[u].items()
        base = _adj.get(u, {})
        add = patch.get(u)
        if not add:
            return base.items()
        return list(base.items()) + list(add.items())

    dist, prev = {S: 0.0}, {}
    pq = [(0.0, S)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist.get(u, 1e18):
            continue
        if u == T:
            break
        for v, w in nbrs(u):
            nd = d + w
            if nd < dist.get(v, 1e18):
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))
    if T not in dist:
        return None
    path, u = [], T
    while u != S:
        path.append(virt[u] if u in virt else _coords[u])
        u = prev[u]
    path.append(p1)
    path.reverse()
    poly = [(lat1, lng1)] + path + [(lat2, lng2)]
    return dist[T] + o1 + o2, tuple(poly)


def walk_distance(lat1, lng1, lat2, lng2):
    """도로를 따른 이동 거리(m). 그래프 없으면 None"""
    if not _load():
        return None
    r = _route(round(lat1, 6), round(lng1, 6), round(lat2, 6), round(lng2, 6))
    return None if r is None else r[0]


def walk_path(lat1, lng1, lat2, lng2):
    """도로를 따른 경로 [[lat,lng],...]. 그래프 없으면 None"""
    if not _load():
        return None
    r = _route(round(lat1, 6), round(lng1, 6), round(lat2, 6), round(lng2, 6))
    return None if r is None else [list(p) for p in r[1]]
