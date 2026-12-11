#!/usr/bin/env python3
"""info_user_node: asks the player for their data in the terminal and publishes it.

Publishes: /user_information (robotinfo_msgs/GameUserMsg), latched.
"""

import re

import rospy
from robotinfo_msgs.msg import GameUserMsg


class InfoUserNode:
    def __init__(self):
        rospy.init_node("info_user_node")
        # latch=True keeps the last message for subscribers that connect later, so it
        # does not matter whether game_node or result_game_node start before or after us.
        self.publisher = rospy.Publisher("/user_information", GameUserMsg, queue_size=1, latch=True)
        self.name = ""
        self.username = ""
        self.age = 0
        rospy.loginfo("info_user_node started.")

    # --- validation: each function returns the clean value or raises ValueError ---
    @staticmethod
    def _valid_name(text):
        text = " ".join(text.split())
        if len(text) < 2 or not all(ch.isalpha() or ch in " -'" for ch in text):
            raise ValueError("the full name needs at least 2 letters and no digits or symbols")
        return text

    @staticmethod
    def _valid_username(text):
        text = text.strip()
        if not re.fullmatch(r"[A-Za-z0-9_]{3,16}", text):
            raise ValueError("the username must be 3 to 16 letters, digits or '_' (no spaces)")
        return text

    @staticmethod
    def _valid_age(text):
        try:
            age = int(text.strip())
        except ValueError:
            raise ValueError("the age must be a whole number")
        if not 3 <= age <= 120:
            raise ValueError("the age must be between 3 and 120")
        return age

    def _ask(self, prompt, validate):
        """Repeat the question until the answer passes its validation."""
        while not rospy.is_shutdown():
            try:
                answer = input(prompt)
            except EOFError:
                raise rospy.ROSInterruptException("terminal closed before the data was complete")
            try:
                return validate(answer)
            except ValueError as error:
                rospy.logwarn("Invalid value: %s. Try again.", error)
        raise rospy.ROSInterruptException("shutdown requested")

    def request_user_information(self):
        print("\n=== CYBER DRONE: OVERDRIVE - PILOT REGISTRATION ===")
        self.name = self._ask("Full name: ", self._valid_name)
        self.username = self._ask("Username: ", self._valid_username)
        self.age = self._ask("Age: ", self._valid_age)
        rospy.loginfo("User information stored: name='%s', username='%s', age=%d",
                      self.name, self.username, self.age)

    def publish_user_information(self):
        message = GameUserMsg(name=self.name, username=self.username, age=self.age)
        self.publisher.publish(message)
        rospy.loginfo("User information published on /user_information.")

    def run(self):
        self.request_user_information()
        self.publish_user_information()
        rospy.loginfo("Keeping the node alive so the latched message stays available. Ctrl+C to exit.")
        rospy.spin()


if __name__ == "__main__":
    try:
        InfoUserNode().run()
    except rospy.ROSInterruptException:
        pass
