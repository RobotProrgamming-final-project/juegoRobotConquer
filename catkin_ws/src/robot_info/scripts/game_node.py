#!/usr/bin/env python3
"""game_node: main node, owns the game logic and its three phases.

Subscribes: /user_information (robotinfo_msgs/GameUserMsg), /keyboard_control (std_msgs/String).
Publishes:  /result_information (std_msgs/Int64), latched.
Services:   /user_score (robotinfo_msgs/GetUserScore): username -> % of the score.
            /difficulty (robotinfo_msgs/SetGameDifficulty): easy, medium or hard, only in phase 1.
Parameters: ~user_name (string), ~change_player_color (int: 1 red, 2 purple, 3 blue),
            ~screen_param (string: phase1, phase2 or phase3).

Phase 1 (welcome_phase): waits for the player data and greets the player.
Phase 2 (game_phase):    runs the game, moving the drone with the received commands.
Phase 3 (final_phase):   computes the final score and publishes it.
"""

import os
import threading

import rospkg
import rospy
from std_msgs.msg import Int64, String
from robotinfo_msgs.msg import GameUserMsg
from robotinfo_msgs.srv import (GetUserScore, GetUserScoreResponse,
                                SetGameDifficulty, SetGameDifficultyResponse)

from robot_info.engine import ALL_COMMANDS, CommandKeys, CyberDroneGame


class GameNode:
    # A held key arrives as a stream of messages (30 per second). The command stays
    # active for this long after its last message, so a lost message is harmless
    # and the drone stops by itself when the key is released.
    COMMAND_TIMEOUT = 0.15  # seconds

    # /difficulty accepts these three levels and maps them to the game's own names
    DIFFICULTY_LEVELS = {"easy": "EASY", "medium": "MEDIUM", "hard": "HARD"}

    # /user_score returns the score as a percentage of this reference: the arcade
    # record shown on screen as HIGH SCORE. Reaching it or beating it gives 100 %.
    SCORE_FOR_100_PERCENT = 50000

    COLOR_NAMES = {1: "red", 2: "purple", 3: "blue"}
    COLOR_CHECK_EVERY = 15  # frames between two reads of ~change_player_color

    def __init__(self):
        rospy.init_node("game_node")

        # State shared with the subscriber callbacks, which run in other threads
        self.lock = threading.Lock()
        self.pending_user = None      # GameUserMsg received but not processed yet
        self.last_seen = {}           # command -> time of its last message
        self.pressed_queue = []       # commands that have just become active

        self.pending_difficulty = None  # level requested through /difficulty

        self.user = None              # player data in use
        self.phase = "phase1"         # the node is born on the welcome screen
        self.scores = {}              # username -> last final score
        self.frame_count = 0

        # Parameters, private to this node: /game_node/user_name, etc.
        # A value given in the launch file wins; otherwise these defaults are created.
        self.player_color = rospy.get_param("~change_player_color", 2)
        rospy.set_param("~change_player_color", self.player_color)
        rospy.set_param("~user_name", rospy.get_param("~user_name", ""))
        rospy.set_param("~screen_param", "phase1")

        # The engine loads images with paths relative to the working directory
        assets_dir = os.path.join(rospkg.RosPack().get_path("robot_info"), "assets")
        os.chdir(assets_dir)
        self.game = CyberDroneGame()
        self.game.can_start = False
        if not self.game.set_player_color(self.player_color):
            rospy.logwarn("change_player_color=%s is not valid (1 red, 2 purple, 3 blue). Using 2.",
                          self.player_color)
            self.player_color = 2
            rospy.set_param("~change_player_color", 2)

        self.result_publisher = rospy.Publisher("/result_information", Int64, queue_size=1, latch=True)
        rospy.Subscriber("/user_information", GameUserMsg, self.user_callback)
        rospy.Subscriber("/keyboard_control", String, self.keyboard_callback)
        rospy.Service("/user_score", GetUserScore, self.handle_user_score)
        rospy.Service("/difficulty", SetGameDifficulty, self.handle_difficulty)
        rospy.loginfo("game_node started. Services /user_score and /difficulty ready.")

    # ------------------------------------------------------------------
    # Callbacks (ROS threads): they only store data, the main loop uses it
    # ------------------------------------------------------------------
    def user_callback(self, message):
        with self.lock:
            self.pending_user = message

    def keyboard_callback(self, message):
        command = message.data
        if command not in ALL_COMMANDS:
            rospy.logwarn("Unknown command on /keyboard_control: '%s'", command)
            return
        now = rospy.get_time()
        with self.lock:
            was_active = now - self.last_seen.get(command, 0.0) < self.COMMAND_TIMEOUT
            self.last_seen[command] = now
            if not was_active:
                self.pressed_queue.append(command)

    def handle_user_score(self, request):
        """Service /user_score: percentage of the score of the given username."""
        with self.lock:
            score = self.scores.get(request.username)
        if score is None:
            rospy.logwarn("/user_score: no finished game for username '%s', returning -1.", request.username)
            return GetUserScoreResponse(score=-1)
        percentage = min(100, round(100.0 * score / self.SCORE_FOR_100_PERCENT))
        rospy.loginfo("/user_score: '%s' has %d points = %d %% of %d.",
                      request.username, score, percentage, self.SCORE_FOR_100_PERCENT)
        return GetUserScoreResponse(score=percentage)

    def handle_difficulty(self, request):
        """Service /difficulty: only accepted on the welcome screen (phase 1)."""
        level = request.change_difficulty.strip().lower()
        with self.lock:
            in_phase1 = self.phase == "phase1"
            accepted = in_phase1 and level in self.DIFFICULTY_LEVELS
            if accepted:
                # The main loop applies it: the engine is only touched from one thread
                self.pending_difficulty = self.DIFFICULTY_LEVELS[level]
        if accepted:
            rospy.loginfo("/difficulty: changed to '%s'.", level)
        elif not in_phase1:
            rospy.logwarn("/difficulty: rejected, the game is in %s and it can only change in phase1.", self.phase)
        else:
            rospy.logwarn("/difficulty: rejected, '%s' is not easy, medium or hard.", request.change_difficulty)
        return SetGameDifficultyResponse(success=accepted)

    # ------------------------------------------------------------------
    # Helpers used by the three phases
    # ------------------------------------------------------------------
    def set_phase(self, phase):
        with self.lock:
            self.phase = phase
        rospy.set_param("~screen_param", phase)

    def apply_pending_difficulty(self):
        with self.lock:
            difficulty, self.pending_difficulty = self.pending_difficulty, None
        if difficulty and self.game.state == "WELCOME":
            self.game.set_difficulty(difficulty)

    def check_color_parameter(self):
        """Repaint the drone when someone changes ~change_player_color (rosparam set)."""
        self.frame_count += 1
        if self.frame_count % self.COLOR_CHECK_EVERY:
            return
        color = rospy.get_param("~change_player_color", self.player_color)
        if color == self.player_color:
            return
        if self.game.set_player_color(color):
            self.player_color = color
            rospy.loginfo("Player color changed to %d (%s).", color, self.COLOR_NAMES[color])
        else:
            rospy.logwarn("change_player_color=%s is not valid (1 red, 2 purple, 3 blue). Keeping %d.",
                          color, self.player_color)
            rospy.set_param("~change_player_color", self.player_color)

    def take_input(self):
        """Returns (commands held right now, commands pressed since the last frame)."""
        now = rospy.get_time()
        with self.lock:
            held = {c for c, t in self.last_seen.items() if now - t < self.COMMAND_TIMEOUT}
            pressed = self.pressed_queue
            self.pressed_queue = []
        return held, pressed

    def apply_new_user(self):
        """Store the player data if a new message has arrived. Returns True if it did."""
        with self.lock:
            message, self.pending_user = self.pending_user, None
        if message is None:
            return False
        self.user = message
        self.game.player_info = {"name": message.name, "username": message.username, "age": message.age}
        self.game.can_start = True
        rospy.set_param("~user_name", message.name)
        return True

    def step(self):
        """One frame: window events, input and drawing. Returns False if the node must stop."""
        if rospy.is_shutdown() or not self.game.poll_window():
            return False
        if self.game.last_screenshot:
            rospy.loginfo("Screenshot saved: %s", self.game.last_screenshot)
            self.game.last_screenshot = None
        self.apply_new_user()
        self.apply_pending_difficulty()
        self.check_color_parameter()
        held, pressed = self.take_input()
        for command in pressed:
            self.game.command(command)
        self.game.frame(CommandKeys(held))
        return True

    # ------------------------------------------------------------------
    # The three phases. Each one returns False when the node must stop.
    # ------------------------------------------------------------------
    def welcome_phase(self):
        self.set_phase("phase1")
        rospy.loginfo("Welcome phase started.")
        greeted_user = None
        if self.user is None:
            rospy.loginfo("Waiting for the player data on /user_information...")

        while self.game.state == "WELCOME":
            if not self.step():
                return False
            if self.user is not None and self.user is not greeted_user:
                greeted_user = self.user
                rospy.loginfo("Welcome, %s! (username '%s', age %d). Press ENTER in the control pad to start.",
                              self.user.name, self.user.username, self.user.age)
        return True

    def game_phase(self):
        self.set_phase("phase2")
        rospy.loginfo("Game phase started.")
        rospy.loginfo("Difficulty: %s", self.game.current_difficulty)
        level = self.game.current_level

        while self.game.state in ("PLAYING", "PAUSED", "LEVEL_CLEAR"):
            if not self.step():
                return False
            if self.game.current_level != level:
                level = self.game.current_level
                rospy.loginfo("Stage %d reached, score so far: %d", level, self.game.score)
        return True

    def final_phase(self):
        self.set_phase("phase3")
        rospy.loginfo("Final phase reached, calculating score.")
        outcome = "victory" if self.game.state == "VICTORY" else "game over"
        final_score = int(self.game.score)
        rospy.loginfo("Result: %s on stage %d with %d enemies destroyed. Final score: %d",
                      outcome, self.game.current_level, self.game.enemies_killed, final_score)

        # Store it before publishing: result_game_node asks /user_score as soon as
        # it receives the result.
        if self.user is not None:
            with self.lock:
                self.scores[self.user.username] = final_score
        self.result_publisher.publish(Int64(data=final_score))
        self.game.result_published = True
        rospy.loginfo("Final score published on /result_information.")

        while self.game.state in ("GAME_OVER", "VICTORY"):
            if not self.step():
                return False
        return True

    def run(self):
        while True:
            if not self.welcome_phase():
                break
            if not self.game_phase():
                break
            # "MAIN MENU" in the pause menu goes back to phase 1 without a result
            if self.game.state == "WELCOME":
                rospy.loginfo("Game abandoned from the pause menu, no score published.")
                continue
            if not self.final_phase():
                break
        rospy.loginfo("game_node shutting down.")
        self.game.close()


if __name__ == "__main__":
    try:
        GameNode().run()
    except rospy.ROSInterruptException:
        pass
