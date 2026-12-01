#!/usr/bin/env python3
"""/cmd_vel -> CarCmd (mode 1: motor rpm, default / mode 0: FR+TURN), hall ticks -> /odom + TF.

Scale factors (fr_per_mps, turn_per_radps) and signs MUST be calibrated on the
real robot (wheels lifted first) - see README.
"""
import math
import rclpy
from rclpy.node import Node
from geometry_msgs.msg import Twist, TransformStamped
from nav_msgs.msg import Odometry
from tf2_ros import TransformBroadcaster
from cardrv0402_ros2.msg import CarCmd, CarSys
from dbist_base.kinematics import (twist_to_fr_turn, twist_to_motor_rpm,
                                   OdomIntegrator, yaw_to_quat)


class BaseBridge(Node):
    def __init__(self):
        super().__init__('base_bridge')
        p = lambda n, d: self.declare_parameter(n, d).value
        self.drive_mode = p('drive_mode', 1)
        self.wheel_base = p('wheel_base', 0.205)
        self.wheel_radius = p('wheel_radius', 0.065)
        self.gear_ratio = p('gear_ratio', 100.0)         # measured: ~101.6 on this robot (vendor default 50 was wrong)
        self.ticks_per_motor_rev = p('ticks_per_motor_rev', 52.0)  # 13 pulses x 4 edges
        self.rpm_scale = p('rpm_scale', 1.0)              # CALIBRATE (measured/commanded)
        self.trim_l = p('trim_left', 1.0)    # per-side speed trim (straight-line fix)
        self.trim_r = p('trim_right', 1.0)
        self.sign_l = p('sign_left', 1)
        self.sign_r = p('sign_right', 1)
        self.max_motor_rpm = p('max_motor_rpm', 1800.0)   # ~0.24 m/s; raise after floor test
        self.fr_per_mps = p('fr_per_mps', 100.0)          # CALIBRATE
        self.turn_per_radps = p('turn_per_radps', 20.0)   # CALIBRATE
        self.sign_fr = p('sign_fr', 1)
        self.sign_turn = p('sign_turn', 1)
        self.max_fr = p('max_fr', 40.0)       # raise only after checking the real range
        self.max_turn = p('max_turn', 40.0)
        self.enc_sign_l = p('enc_sign_left', 1)
        self.enc_sign_r = p('enc_sign_right', 1)
        self.cmd_timeout = p('cmd_timeout', 0.5)
        self.odom_frame = p('odom_frame', 'odom')
        self.base_frame = p('base_frame', 'base_link')
        self.publish_tf = p('publish_tf', True)
        self.send_rate = p('send_rate', 20.0)

        self.fr = 0
        self.turn = 0
        self.rl = 0
        self.rr = 0
        self.last_cmd = self.get_clock().now()
        self.odom = None
        self.prev = None          # (t, x, y, th) for velocity estimate
        self.v_f = 0.0
        self.w_f = 0.0

        self.pub_cmd = self.create_publisher(CarCmd, '/ioelec/carcmd', 10)
        self.pub_odom = self.create_publisher(Odometry, '/odom', 10)
        self.tf = TransformBroadcaster(self)
        self.create_subscription(Twist, '/cmd_vel', self.on_cmd_vel, 10)
        self.create_subscription(CarSys, '/ioelec/carsys', self.on_carsys, 10)
        self.create_timer(1.0 / self.send_rate, self.send_cmd)
        self.get_logger().info(
            f'base_bridge mode={self.drive_mode} gear={self.gear_ratio} max_motor_rpm={self.max_motor_rpm} '
            f'sign=({self.sign_l},{self.sign_r}) rpm_scale={self.rpm_scale} '
            f'trim=({self.trim_l},{self.trim_r})')

    def on_cmd_vel(self, m: Twist):
        if self.drive_mode == 1:
            self.rl, self.rr = twist_to_motor_rpm(
                m.linear.x, m.angular.z, self.wheel_base, self.wheel_radius,
                self.gear_ratio, self.rpm_scale, self.sign_l, self.sign_r, self.max_motor_rpm)
            self.rl = int(round(self.rl * self.trim_l))
            self.rr = int(round(self.rr * self.trim_r))
        else:
            self.fr, self.turn = twist_to_fr_turn(
                m.linear.x, m.angular.z, self.fr_per_mps, self.turn_per_radps,
                self.sign_fr, self.sign_turn, self.max_fr, self.max_turn)
        self.last_cmd = self.get_clock().now()

    def send_cmd(self):
        age = (self.get_clock().now() - self.last_cmd).nanoseconds * 1e-9
        live = age <= self.cmd_timeout
        c = CarCmd()
        c.set_drvmode = int(self.drive_mode)
        if self.drive_mode == 1:
            c.set_drv_fr = 0
            c.set_drv_turn = 0
            c.set_drv_drpml = self.rl if live else 0
            c.set_drv_drpmr = self.rr if live else 0
        else:
            c.set_drv_fr = self.fr if live else 0
            c.set_drv_turn = self.turn if live else 0
            c.set_drv_drpml = 0
            c.set_drv_drpmr = 0
        self.pub_cmd.publish(c)

    def on_carsys(self, s: CarSys):
        if self.odom is None:
            # meters per tick from OUR parameters, not the driver's vendor default
            tick_m = 2.0 * math.pi * self.wheel_radius / (self.ticks_per_motor_rev * self.gear_ratio)
            self.odom = OdomIntegrator(tick_m, self.wheel_base,
                                       self.enc_sign_l, self.enc_sign_r)
        self.odom.update(s.get_hall_l, s.get_hall_r)
        x, y, th = self.odom.x, self.odom.y, self.odom.th
        now_t = self.get_clock().now()
        t = now_t.nanoseconds * 1e-9
        if self.prev is not None:
            dt = t - self.prev[0]
            if dt > 1e-3:
                dxy = math.hypot(x - self.prev[1], y - self.prev[2])
                fwd = math.cos(self.prev[3]) * (x - self.prev[1]) + math.sin(self.prev[3]) * (y - self.prev[2])
                v = math.copysign(dxy, fwd) / dt
                w = (th - self.prev[3]) / dt
                self.v_f += 0.5 * (v - self.v_f)
                self.w_f += 0.5 * (w - self.w_f)
        self.prev = (t, x, y, th)

        stamp = now_t.to_msg()
        qx, qy, qz, qw = yaw_to_quat(th)
        o = Odometry()
        o.header.stamp = stamp
        o.header.frame_id = self.odom_frame
        o.child_frame_id = self.base_frame
        o.pose.pose.position.x, o.pose.pose.position.y = x, y
        o.pose.pose.orientation.z, o.pose.pose.orientation.w = qz, qw
        o.twist.twist.linear.x, o.twist.twist.angular.z = self.v_f, self.w_f
        cov = [0.0] * 36
        cov[0] = cov[7] = 0.05
        cov[35] = 0.1
        o.pose.covariance = cov
        o.twist.covariance = cov
        self.pub_odom.publish(o)

        if self.publish_tf:
            tf = TransformStamped()
            tf.header.stamp = stamp
            tf.header.frame_id = self.odom_frame
            tf.child_frame_id = self.base_frame
            tf.transform.translation.x, tf.transform.translation.y = x, y
            tf.transform.rotation.z, tf.transform.rotation.w = qz, qw
            self.tf.sendTransform(tf)


def main(args=None):
    rclpy.init(args=args)
    n = BaseBridge()
    try:
        rclpy.spin(n)
    except KeyboardInterrupt:
        pass
    finally:
        z = CarCmd()
        z.set_drvmode = int(n.drive_mode)
        n.pub_cmd.publish(z)   # last-gasp stop
        n.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
