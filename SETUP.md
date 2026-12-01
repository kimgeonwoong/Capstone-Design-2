# 설치 순서 (VS Code + Claude Code)

## A. Windows PC (지도 서버·뷰어 작업)
1. VS Code(1.94 이상)에서 확장 `Claude Code`(게시자 Anthropic, ID `anthropic.claude-code`) 설치: `Ctrl+Shift+X` → 검색 → Install. 안 보이면 Ctrl+Shift+P → "Developer: Reload Window".
2. 이 압축 안의 `CLAUDE.md`, `.claude/`, `dbist_ws/` 를 `D:\캡스톤디자인2\` 에 풀어 `trash-map-web` 폴더와 나란히 둔다.
3. VS Code → 파일 → 폴더 열기 → `D:\캡스톤디자인2`. 처음 열면 "작업 영역을 신뢰" 를 허용한다 (제한 모드에서는 확장이 동작하지 않는다).
4. Claude Code 패널을 열고 Claude 계정(유료 구독)으로 로그인한다.

## B. Jetson (로봇 작업) — VS Code에서 원격(SSH)으로 접속
1. Jetson에서 Tailscale 설치 후 PC·휴대폰과 같은 계정으로 로그인:
   `curl -fsSL https://tailscale.com/install.sh | sh` → `sudo tailscale up`. 주소 확인: `tailscale ip -4`
2. PC의 VS Code에 확장 `Remote - SSH`(Microsoft)를 설치한다.
3. Ctrl+Shift+P → "Remote-SSH: Connect to Host…" → `meta1@<Jetson Tailscale 주소>` (같은 공유기면 `meta1@192.168.0.13`). 비밀번호 입력. 처음에는 VS Code 서버가 자동 설치된다.
4. 연결된 창에서 Extensions 에 `Claude Code` 를 **SSH 호스트에도 설치**(Install in SSH) 하고 로그인한다.
5. 폴더 열기 → `/home/meta1/dbist_ws`.
6. 이 압축의 `dbist_ws/src/` 안의 **`dbist_msgs`, `dbist_detector`, `dbist_mapper`** 폴더와 `dbist_ws/scripts/`(env.sh, wasd_teleop.py)를 Jetson의 `~/dbist_ws/` 아래 같은 위치에 복사하고(VS Code 탐색기에 드래그), `CLAUDE.md` 와 `.claude/` 는 `~/dbist_ws/` 바로 아래에 둔다. `dbist_base` 는 이미 Jetson에 있는 것이 최신이니 **덮어쓰지 않는다** (압축 안의 `dbist_base/launch/robot.launch.py` 는 보관용 사본).
7. Claude Code 에게 첫 지시: "CLAUDE.md 를 읽고, dbist_mapper 를 빌드해서 테스트를 실행해 줘".

## C. 자동으로 일하게 하는 권한 설정
- 패널 아래의 권한 모드에서 파일 수정은 자동 허용 모드(편집 자동 수락)를 쓰면 코드 수정은 묻지 않고 진행한다.
- `.claude/settings.json` 에 읽기 전용 ROS 점검, 빌드, 테스트는 미리 허용해 두었고, **로봇이 움직이는 명령(`ros2 topic pub`, `ros2 action send_goal`), `ros2 launch`, `sudo`, `git push` 는 항상 확인**을 받도록 해 두었다. 권한 우회(Bypass) 모드는 쓰지 않는다.
