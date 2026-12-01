#!/usr/bin/env bash
# Claude Code나 새 터미널에서 ROS 환경을 한 번에 불러온다:  source ~/dbist_ws/scripts/env.sh
source /opt/ros/humble/setup.bash
[ -f "$HOME/ros2_ws/install/setup.bash" ] && source "$HOME/ros2_ws/install/setup.bash"   # 기존 구동 드라이버(cardrv0402_ros2)
[ -f "$HOME/dbist_ws/install/setup.bash" ] && source "$HOME/dbist_ws/install/setup.bash"  # 이 워크스페이스
