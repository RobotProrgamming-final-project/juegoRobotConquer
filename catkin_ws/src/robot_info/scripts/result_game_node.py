#!/usr/bin/env python3
"""result_game_node: shows the final result of each game.

Subscribes: /user_information (robotinfo_msgs/GameUserMsg) and
            /result_information (std_msgs/Int64).
Client of:  /user_score (robotinfo_msgs/GetUserScore).
"""

import rospy
from std_msgs.msg import Int64
from robotinfo_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import GetUserScore


class ResultGameNode:
    def __init__(self):
        rospy.init_node("result_game_node")
        self.user = None          # last GameUserMsg received
        self.final_score = None   # last score received
        self.score_client = rospy.ServiceProxy("/user_score", GetUserScore)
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
        self.request_score_percentage()

    def show_final_message(self):
        username = self.user.username if self.user else "unknown player"
        if self.user is None:
            rospy.logwarn("The score arrived before the player data.")
        line = "=" * 46
        rospy.loginfo("\n%s\n  GAME OVER\n  Player: %s\n  Final score: %d\n%s",
                      line, username, self.final_score, line)

    def request_score_percentage(self):
        """Ask game_node (service /user_score) which percentage this player reached."""
        if self.user is None:
            rospy.logwarn("Cannot call /user_score without a username.")
            return
        try:
            self.score_client.wait_for_service(timeout=3.0)
            response = self.score_client(username=self.user.username)
        except (rospy.ServiceException, rospy.ROSException) as error:
            rospy.logerr("Call to /user_score failed: %s", error)
            return
        if response.score < 0:
            rospy.logwarn("game_node has no score stored for '%s'.", self.user.username)
        else:
            rospy.loginfo("Score percentage of '%s' from /user_score: %d %%",
                          self.user.username, response.score)

    def run(self):
        rospy.spin()


if __name__ == "__main__":
    try:
        ResultGameNode().run()
    except rospy.ROSInterruptException:
        pass
