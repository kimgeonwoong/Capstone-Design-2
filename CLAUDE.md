# DBIST 캡스톤디자인2 — Claude Code 작업 지침

팀 DBIST(김건웅 팀장, 고운별, 황수호, 오창석), 국립군산대학교 소프트웨어학과. 사용자는 **김건웅**이고 한국어로 소통한다. 직접적이고 단계별인 안내를 선호하며, 구체적인 수정 지시를 준다.

## 프로젝트
캠퍼스 순찰 로봇이 쓰레기를 YOLO로 탐지하고 위치를 지도에 표시한다.
`OR-Tools 경로 → Nav2 순찰 → YOLO 탐지(1클래스) → 좌표 변환 + 중복 병합 → SQLite → 카카오맵 웹 뷰어`
DB는 WAYPOINT · PATROL_RUN · TRASH_POINT 3테이블(ERD 최종안). 좌표는 SLAM 지도 좌표(m)만 저장하고 위경도는 화면에서 변환한다.
일정: 작품 요약서 PDF 제출 11/18, 제17회 테크노마켓(캡스톤디자인 경진대회) 12/2 군산대.

## 저장소 구조
- `trash-map-web/` 지도 서버 + React 화면 (Windows PC에서 실행). `server/store.js`(SQLite, SQL은 여기에만), `server/schema.sql`, `server/index.js`(API), `src/`(React). `npm run test:api` 로 API·DB 검증.
- `dbist_ws/src/` ROS2 Humble 패키지 (Jetson에서 빌드)
  - `dbist_msgs` TrashBox/TrashDetections 메시지
  - `dbist_detector` YOLO 탐지 노드 (`/image_raw` → `/detections`)
  - `dbist_base` 기존 구동 드라이버 어댑터 (`/cmd_vel` ↔ `/ioelec/carcmd`, `/odom`, TF). 런치: `launch/robot.launch.py`(드라이버+어댑터+라이다+정적 TF)
  - `dbist_mapper` 탐지 박스 → 지도 좌표 변환 → 서버 `POST /api/detections` (`trash_mapper`), 보정 확인 도구 `ground_probe`
- `dbist-train/` 맥북에서 YOLO 학습 (Jetson에는 없음)

## 환경
**Jetson Orin Nano** (호스트 meta1-desktop, 사용자 meta1, JetPack 6.0, Ubuntu 22.04, ROS2 Humble, Python 3.10, aarch64)
- ROS 환경은 항상 `source ~/dbist_ws/scripts/env.sh` 를 먼저 한다 (ROS + 드라이버 + 이 워크스페이스).
- 장치 고정 이름: 구동 `/dev/ttyDev_CarDrv`, 라이다 `/dev/ttyDev_Lidar_C1`, IMU `/dev/ttyDev_IMU` (ttyUSB 번호는 바뀔 수 있으니 번호를 쓰지 않는다). 카메라 `/dev/video0` (YUYV만, MJPG 불가).
- 기존 드라이버 패키지는 `~/ros2_ws/src/cardrv0402_ros2` — **수정하지 않는다.** 실행 파일 이름은 `driver_node.py`(`.py` 포함), 메시지 CarCmd/CarSys, 토픽 `/ioelec/carcmd`·`/ioelec/carsys`.
- 로봇 기동: `ros2 launch ~/dbist_ws/src/dbist_base/launch/robot.launch.py` — **사용자가 별도 터미널에서 켜 둔다.** 이미 켜져 있으면 중복 실행하지 않는다(`ros2 node list` 로 확인).
- 키보드 조종: `python3 ~/dbist_ws/scripts/wasd_teleop.py` (w/s 전진·후진, a/d 회전, x 정지)
- SLAM 설정 `~/slam_params.yaml` (slam_toolbox mapping), 지도 저장 폴더 `~/maps`

**Windows PC**: 작업 폴더 `D:\캡스톤디자인2`, Node.js, PowerShell(실행 정책 때문에 `npm.cmd` 또는 `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`).
**지도 서버**: PC에서 `npm start`(포트 8080). 다른 기기는 Tailscale 주소 `http://100.93.153.55:8080` 으로 접속. 로봇이 보낼 주소는 `trash_mapper` 의 `server_url`.

## 확정된 값 (바꾸기 전에 사용자에게 확인)
- 구동: 차동 구동, `drive_mode 1`(좌우 모터 RPM), `gear_ratio 100`, `ticks_per_motor_rev 52`, `wheel_radius 0.065`, `wheel_base 0.205`, `trim_left = trim_right = 1.0`, `max_motor_rpm 4500`. 주행 시험에서 직선 쏠림 1 cm 이내 확인. **/odom x 와 줄자 거리 비교는 아직 미완료.**
- 라이다 RPLIDAR C1: `frame_id laser`, 10 Hz, 정면이 0도(회전 보정 없음), 위치는 base_link 기준 앞 0·옆 0·높이 0.22 m. SLAM에서는 `min_laser_range 0.3`, `max_laser_range 12`를 쓴다(후방 본체가 0.17 m에 찍힘).
- 모델: YOLO11s 1클래스 "trash", stage2(TACO + PlastOPol) 채택. 캠퍼스 실측 성능은 아직 모른다.
- 중복 병합 반경 2 m(`DEDUP_RADIUS_M`)는 **가칭** — 실험으로 정한다. `conf_thr 0.25`, `d_max 4 m`도 가칭.
- 카메라 보정값과 장착 위치(높이·각도)는 **미측정** — `dbist_mapper/config/mapper.yaml`에 `[측정 필요]`로 표시돼 있다. 임의로 채우지 않는다.

## 작업 규칙
1. **로봇이 움직이는 모든 명령은 실행 전에 사용자에게 확인받는다.** `/cmd_vel` 발행(`ros2 topic pub`), 주행 시험, Nav2 목표 전송, 팔·모터 제어가 해당한다. 허락받더라도 `--times`로 횟수를 제한하고 끝에 정지 명령(0 속도)을 보낸다. 주변이 비어 있고 사용자가 로봇 옆에 있는지 먼저 묻는다.
2. 읽기 전용 점검(`ros2 topic list/echo/hz/info`, `ros2 node list`, `ros2 param get`, 로그, `git status`)은 바로 해도 된다.
3. `sudo`, 패키지 설치, 파일 삭제, `git push`/`reset --hard`, 시스템 설정 변경은 사용자 확인 후에만 한다.
4. 측정이 필요한 값(줄자, 카메라 높이, 캠퍼스 위치)을 추측해서 넣지 않는다. 필요한 측정 방법을 알려 주고 값을 받는다.
5. 코드를 바꾸면 테스트를 실행한다: `pytest dbist_ws/src/<패키지>/test`, `npm run test:api`. 결과가 실패면 성공이라고 말하지 않는다.
6. 사용자가 터미널 출력을 붙여 주면 그 출력을 근거로 판단한다. 짐작이 틀렸으면 바로 인정하고 고친다.
7. 설명은 짧게. 명령은 그대로 복사해 쓸 수 있게 코드 블록으로 준다. 결과 보고에는 무엇이 바뀌었고 무엇이 아직 미확인인지를 구분한다.

## 현재 상태와 남은 일 (2026-11-10 기준)
완료: Nav2/slam_toolbox 설치, 구동 어댑터(gear 100), 라이다 `/scan`·TF, 키보드 조종, 지도 서버(React + Express + SQLite), 좌표 변환 코어와 서버 전송(`dbist_mapper`, 단위 테스트 통과 — **Jetson에서 아직 빌드·실행 안 함**).
남은 순서: ① `/odom` 줄자 검증 ② SLAM으로 짧은 실내/캠퍼스 구간 지도 작성·저장 ③ Nav2 목표 주행 시험 ④ OR-Tools 경로 연동 ⑤ 카메라 장착값 측정·보정 → `mapper.yaml` 입력 ⑥ stage2 모델 TensorRT 변환 후 탐지 노드 실행 ⑦ 캠퍼스 `GEOREF`(지도 좌표 ↔ 위경도) 측정 ⑧ 실증 시험 후 병합 반경·임계값 확정.
열린 위험: 캠퍼스 야외 탐지 품질 미측정, 라이다 야외 SLAM 범위, HDMI 모니터 노이즈 재발 가능.
