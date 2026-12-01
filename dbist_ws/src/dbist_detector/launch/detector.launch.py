from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    cfg = PathJoinSubstitution([FindPackageShare('dbist_detector'), 'config', 'detector.yaml'])
    return LaunchDescription([
        DeclareLaunchArgument('use_camera', default_value='true'),
        DeclareLaunchArgument('video_device', default_value='/dev/video0'),
        Node(package='v4l2_camera', executable='v4l2_camera_node', name='camera',
             parameters=[{'video_device': LaunchConfiguration('video_device'), 'image_size': [640, 480]}],
             condition=IfCondition(LaunchConfiguration('use_camera'))),
        Node(package='dbist_detector', executable='trash_detector', name='trash_detector',
             parameters=[cfg], output='screen'),
    ])
