#!/usr/bin/env python3
"""info_ros2_node: ROS2 listener of the movement commands of the game.

The game runs in ROS1. ros1_bridge copies every std_msgs/String published on
/keyboard_control by control_node (ROS1) into ROS2, and this node receives them.

Subscribes: /keyboard_control (std_msgs/msg/String).
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String


class InfoRos2Node(Node):
    def __init__(self):
        super().__init__("info_ros2_node")
        self.command_counts = {}   # command -> messages received
        self.last_command = None
        self.subscription = self.create_subscription(
            String, "/keyboard_control", self.keyboard_callback, 10)
        self.get_logger().info("info_ros2_node started, listening to /keyboard_control through ros1_bridge.")

    def keyboard_callback(self, message):
        command = message.data
        self.command_counts[command] = self.command_counts.get(command, 0) + 1
        # A held key sends 30 messages per second: log only when the command changes
        if command != self.last_command:
            self.get_logger().info(
                "Command received from ROS1: %s (%d so far)" % (command, self.command_counts[command]))
            self.last_command = command


def main(args=None):
    rclpy.init(args=args)
    node = InfoRos2Node()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.get_logger().info("Totals per command: %s" % node.command_counts)
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
