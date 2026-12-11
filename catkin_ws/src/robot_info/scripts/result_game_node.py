#!/usr/bin/env python3
"""result_game_node: shows the final result of each game.

Subscribes: /user_information (robotinfo_msgs/GameUserMsg) and
            /result_information (std_msgs/Int64).
"""

import rospy
from std_msgs.msg import Int64
from robotinfo_msgs.msg import GameUserMsg


class ResultGameNode:
    def __init__(self):
        rospy.init_node("result_game_node")
        self.user = None          # last GameUserMsg received
        self.final_score = None   # last score received
        rospy.Subscriber("/user_information", GameUserMsg, self.user_callback)
        rospy.Subscriber("/result_information", Int64, self.result_callback)
        rospy.loginfo("result_game_node started, waiting for player data and final score.")

    def user_callback(self, message):
        self.user = message
        rospy.loginfo("Player data received: name='%s', username='%s', age=%d",
                      message.name, message.username, message.age)

    def result_callback(self, message):
        self.final_score = message.data
        rospy.loginfo("Final score received: %d", self.final_score)
        self.show_final_message()

    def show_final_message(self):
        username = self.user.username if self.user else "unknown player"
        if self.user is None:
            rospy.logwarn("The score arrived before the player data.")
        line = "=" * 46
        rospy.loginfo("\n%s\n  GAME OVER\n  Player: %s\n  Final score: %d\n%s",
                      line, username, self.final_score, line)

    def run(self):
        rospy.spin()


if __name__ == "__main__":
    try:
        ResultGameNode().run()
    except rospy.ROSInterruptException:
        pass
