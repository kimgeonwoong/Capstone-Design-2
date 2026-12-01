from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription, DeclareLaunchArgument
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from ament_index_python.packages import get_package_share_directory
import os


def generate_launch_description():
    lidar_launch = os.path.join(
        get_package_share_directory('sllidar_ros2'), 'launch', 'sllidar_c1_launch.py')
    base_launch = os.path.join(
        get_package_share_directory('dbist_base'), 'launch', 'base.launch.py')
    return LaunchDescription([
        DeclareLaunchArgument('lidar_port', default_value='/dev/ttyDev_Lidar_C1'),
        Node(package='cardrv0402_ros2', executable='driver_node.py',
             name='ioelec_cardrv', output='screen'),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(base_launch)),
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(lidar_launch),
            launch_arguments={'serial_port': LaunchConfiguration('lidar_port')}.items()),
        Node(package='tf2_ros', executable='static_transform_publisher',
             arguments=['--x', '0', '--y', '0', '--z', '0.22',
                        '--yaw', '0', '--pitch', '0', '--roll', '0',
                        '--frame-id', 'base_link', '--child-frame-id', 'laser']),
    ])
