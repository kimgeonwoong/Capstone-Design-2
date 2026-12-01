#!/usr/bin/env python3
# WASD 키보드 조종기: w/s 전진·후진, a/d 제자리 회전, x 또는 스페이스 정지, +/- 속도. Ctrl+C 로 종료(정지 후).
# 키를 누르면 정지 키를 누를 때까지 그 동작이 유지된다. 실행: python3 ~/dbist_ws/scripts/wasd_teleop.py
import sys, termios, tty, select
import rclpy
from geometry_msgs.msg import Twist

LIN, ANG = 0.2, 0.6   # m/s, rad/s


def main():
    rclpy.init()
    node = rclpy.create_node('wasd_teleop')
    pub = node.create_publisher(Twist, '/cmd_vel', 10)
    lin, ang, v, w = LIN, ANG, 0.0, 0.0
    fd = sys.stdin.fileno(); old = termios.tcgetattr(fd)
    print(' w/s: 전진/후진   a/d: 좌/우 회전   x 또는 space: 정지   +/-: 속도   Ctrl+C: 종료')
    try:
        tty.setcbreak(fd)
        while rclpy.ok():
            r, _, _ = select.select([sys.stdin], [], [], 0.05)
            if r:
                k = sys.stdin.read(1).lower()
                if k == 'w': v, w = lin, 0.0
                elif k == 's': v, w = -lin, 0.0
                elif k == 'a': v, w = 0.0, ang
                elif k == 'd': v, w = 0.0, -ang
                elif k in ('x', ' '): v, w = 0.0, 0.0
                elif k in ('+', '='): lin, ang = min(lin + 0.05, 0.4), min(ang + 0.1, 1.2); print(f'speed lin={lin:.2f} ang={ang:.1f}')
                elif k in ('-', '_'): lin, ang = max(lin - 0.05, 0.1), max(ang - 0.1, 0.3); print(f'speed lin={lin:.2f} ang={ang:.1f}')
                if k in 'wsad x': print(f'cmd v={v:.2f} w={w:.2f}')
            m = Twist(); m.linear.x = v; m.angular.z = w
            pub.publish(m)
    except KeyboardInterrupt:
        pass
    finally:
        pub.publish(Twist())
        termios.tcsetattr(fd, termios.TCSADRAIN, old)
        node.destroy_node(); rclpy.shutdown(); print('stopped')


main()
