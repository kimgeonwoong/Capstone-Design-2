# capston2 — DBIST 캠퍼스 자율 순찰 로봇 (캡스톤디자인2)

국립군산대학교 소프트웨어학과 팀 DBIST. 로봇이 캠퍼스 도로를 순찰하며 YOLO로 쓰레기를 탐지하고, 위치를 카카오맵 웹 뷰어에 기록한다.

`OR-Tools 경로 → Nav2 순찰 → YOLO 탐지(1클래스) → 좌표 변환 + 중복 병합 → SQLite → 카카오맵 웹 뷰어`

## 구성
| 폴더 | 내용 |
|---|---|
| `dbist_ws/` | ROS2 Humble 패키지(Jetson Orin Nano): `dbist_base` 구동, `dbist_detector` YOLO 탐지, `dbist_mapper` 좌표 변환·서버 전송, `dbist_msgs` |
| `trash-map-web/` | 지도 서버(Express + SQLite)와 React 웹 뷰어. `npm install` → `npm start` (포트 8080) |
| `cleanai-server/` | 순찰 경로 최적화(OR-Tools VRP) 서버 |
| `docs/` | 설계도, ERD, 결과보고서 그림 |

## 실행 메모
- 웹 뷰어: `trash-map-web/.env.example`을 `.env`로 복사하고 카카오 JavaScript 키를 넣는다.
- 로봇: `source ~/dbist_ws/scripts/env.sh` 후 `ros2 launch dbist_base robot.launch.py`
- 자세한 환경과 규칙은 `CLAUDE.md`, `SETUP.md` 참고.

## 주의
- `.env`, DB 파일(`server/data`), 학습 모델 파일은 저장소에 올리지 않는다.
- 로봇 설정은 2026-12-01에 Jetson 최신본으로 맞췄다(탐지 신뢰도 0.6·입력 960, 왼쪽 바퀴 보정 1.10, `config/slam.yaml`, `config/nav2.yaml`, `maps/campus_road_map.*`). 로봇에서 값을 바꾸면 이 저장소에도 반영한다.
