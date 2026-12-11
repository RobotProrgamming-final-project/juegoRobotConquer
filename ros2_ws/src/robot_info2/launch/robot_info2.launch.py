"""Starts the ROS2 side: the listener node and, optionally, the bag recording.

    ros2 launch robot_info2 robot_info2.launch.py
    ros2 launch robot_info2 robot_info2.launch.py record:=true

ros1_bridge is not started here: it needs ROS1 sourced too, so it runs in its own terminal.
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument("record", default_value="false",
                              description="Record /keyboard_control into robot_info2.bag"),
        Node(package="robot_info2", executable="robot_info2_node", name="info_ros2_node", output="screen"),
        ExecuteProcess(
            cmd=["ros2", "bag", "record", "-o", "robot_info2.bag", "/keyboard_control"],
            output="screen",
            condition=IfCondition(LaunchConfiguration("record")),
        ),
    ])
