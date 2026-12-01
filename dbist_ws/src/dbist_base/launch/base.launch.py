import os
from launch import LaunchDescription
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory


def generate_launch_description():
    cfg = os.path.join(get_package_share_directory('dbist_base'), 'config', 'base.yaml')
    return LaunchDescription([
        Node(package='dbist_base', executable='base_bridge', name='base_bridge',
             parameters=[cfg], output='screen'),
    ])
