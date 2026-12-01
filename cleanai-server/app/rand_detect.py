"""자문용: 순찰 경로 주변에 가상 쓰레기 탐지를 무작위로 찍는다 (시뮬레이션).
사용: python rand_detect.py [개수=10]   환경변수 SIM_BASE (기본 http://localhost:8000)"""
import json, math, os, random, sys, urllib.request
BASE = os.environ.get("SIM_BASE", "http://localhost:8000")
N = int(sys.argv[1]) if len(sys.argv) > 1 else 10
CATS = ["plastic_bottle", "can", "paper", "vinyl", "general_trash", "cigarette_butt"]
routes = json.load(open(os.path.join(os.path.dirname(__file__), "patrol_routes.json")))
pts = [p for r in routes.values() for p in r["points"]]
for i in range(N):
    lat, lng = random.choice(pts)
    lat += random.uniform(-8, 8) / 111320
    lng += random.uniform(-8, 8) / (111320 * math.cos(math.radians(lat)))
    body = {"robot_id": f"sim_0{random.randint(1,3)}", "lat": round(lat, 6), "lng": round(lng, 6),
            "category": random.choice(CATS), "confidence": round(random.uniform(0.6, 0.95), 2)}
    req = urllib.request.Request(BASE + "/detections", json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json"})
    print(i + 1, body["category"], body["lat"], body["lng"], urllib.request.urlopen(req, timeout=5).status)
