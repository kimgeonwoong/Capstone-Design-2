"""경로 비교 측정: 같은 5개 지점으로 OR-Tools vs Nearest Neighbor (도로망 기준)
사용: docker compose exec api python bench5.py"""
import json, random, os
from vrp_solver import WayPoint, solve_ortools, solve_nearest_neighbor
DEPOT = WayPoint(0, 35.945149, 126.682853, "depot")
routes = json.load(open(os.path.join(os.path.dirname(__file__), "patrol_routes.json")))
pts = [p for r in routes.values() for p in r["points"]]
import sys
N = int(sys.argv[1]) if len(sys.argv) > 1 else 5
tot_o = tot_n = 0
t_o = t_n = 0
for seed in (1, 2, 3, 4, 5):
    random.seed(seed)
    wps = [WayPoint(i + 1, *random.choice(pts), "can") for i in range(N)]
    o = solve_ortools(wps, DEPOT, time_limit_sec=5, use_kakao=True)
    n = solve_nearest_neighbor(wps, DEPOT, use_kakao=True)
    gain = (n.total_distance - o.total_distance) / n.total_distance * 100
    tot_o += o.total_distance; tot_n += n.total_distance
    t_o += o.elapsed_ms; t_n += n.elapsed_ms
    print(f"[{N}지점] 세트{seed}: OR-Tools {o.total_distance:.0f}m / NN {n.total_distance:.0f}m / 절감 {gain:.1f}%")
print(f"[{N}지점] 5세트 합계: OR-Tools {tot_o:.0f}m / NN {tot_n:.0f}m / 평균 절감 {(tot_n-tot_o)/tot_n*100:.1f}%")
print(f"[{N}지점] 평균 연산시간: OR-Tools {t_o/5:.0f}ms / NN {t_n/5:.1f}ms (도로망 거리행렬 생성 포함)")
