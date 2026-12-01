from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    cfg = PathJoinSubstitution([FindPackageShare('dbist_mapper'), 'config', 'mapper.yaml'])
    return LaunchDescription([
        DeclareLaunchArgument('server_url', default_value='http://localhost:8080'),
        Node(package='dbist_mapper', executable='trash_mapper', name='trash_mapper', output='screen',
             parameters=[cfg, {'server_url': LaunchConfiguration('server_url')}]),
    ])
