#!/usr/bin/env python3
"""control_node: reads the keyboard and publishes movement commands.

Publishes: /keyboard_control (std_msgs/String) with RIGHT, LEFT, UP, DOWN and the
extra commands SHOOT, SHOOT_BACK, DASH, BEAM, START and PAUSE.

The keyboard is read from a small pygame window (the "control pad") instead of the
terminal because a terminal only reports key presses, never releases, and the game
needs to know for how long a key is held. While a key is held its command is
published 30 times per second; when it is released the messages simply stop.
START and PAUSE are published once per key press.
"""

import pygame
import rospy
from std_msgs.msg import String


class ControlNode:
    PUBLISH_RATE_HZ = 30

    # Keys that repeat while held
    HELD_KEYS = {
        pygame.K_RIGHT: "RIGHT",
        pygame.K_LEFT: "LEFT",
        pygame.K_UP: "UP",
        pygame.K_DOWN: "DOWN",
        pygame.K_SPACE: "SHOOT",
        pygame.K_q: "SHOOT_BACK",
        pygame.K_LSHIFT: "DASH",
        pygame.K_RSHIFT: "DASH",
        pygame.K_e: "BEAM",
    }
    # Keys that send one message per press
    PRESS_KEYS = {
        pygame.K_RETURN: "START",
        pygame.K_KP_ENTER: "START",
        pygame.K_p: "PAUSE",
    }
    # (label, command, column, row) of each key drawn on the pad
    PAD_LAYOUT = [
        ("UP", "UP", 1, 0), ("LEFT", "LEFT", 0, 1), ("DOWN", "DOWN", 1, 1), ("RIGHT", "RIGHT", 2, 1),
        ("SPACE", "SHOOT", 3.4, 0), ("Q", "SHOOT_BACK", 4.4, 0),
        ("SHIFT", "DASH", 3.4, 1), ("E", "BEAM", 4.4, 1),
        ("ENTER", "START", 5.8, 0), ("P", "PAUSE", 5.8, 1),
    ]

    def __init__(self):
        rospy.init_node("control_node")
        self.publisher = rospy.Publisher("/keyboard_control", String, queue_size=10)
        self.held_commands = set()
        self.last_logged = None

        pygame.display.init()
        pygame.font.init()
        pygame.display.set_caption("CONTROL PAD - keep this window focused")
        self.window = pygame.display.set_mode((640, 230))
        self.font = pygame.font.SysFont("Consolas", 16, bold=True)
        self.small_font = pygame.font.SysFont("Consolas", 14)
        rospy.loginfo("control_node started. Click the CONTROL PAD window and use the arrow keys.")

    def publish_command(self, command):
        self.publisher.publish(String(data=command))

    def read_keyboard(self):
        """Update the held commands and publish the one-shot ones. False = window closed."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.KEYDOWN:
                if event.key in self.HELD_KEYS:
                    self.held_commands.add(self.HELD_KEYS[event.key])
                elif event.key in self.PRESS_KEYS:
                    command = self.PRESS_KEYS[event.key]
                    self.publish_command(command)
                    rospy.loginfo("Command sent: %s", command)
            elif event.type == pygame.KEYUP:
                self.held_commands.discard(self.HELD_KEYS.get(event.key))
            elif event.type == pygame.ACTIVEEVENT and getattr(event, "gain", 1) == 0:
                # Focus lost: we would never see the key release, so drop everything
                self.held_commands.clear()
        return True

    def publish_held_commands(self):
        for command in sorted(self.held_commands):
            self.publish_command(command)
        # Log only when the combination changes, not 30 times per second
        current = tuple(sorted(self.held_commands))
        if current != self.last_logged:
            if current:
                rospy.loginfo("Publishing while held: %s", " + ".join(current))
            self.last_logged = current

    def draw_pad(self):
        self.window.fill((12, 16, 28))
        title = self.font.render("CONTROL PAD  ->  /keyboard_control (std_msgs/String)", True, (0, 245, 255))
        self.window.blit(title, (20, 14))
        for label, command, column, row in self.PAD_LAYOUT:
            rect = pygame.Rect(20 + int(column * 88), 50 + row * 70, 80, 60)
            active = command in self.held_commands
            pygame.draw.rect(self.window, (185, 80, 255) if active else (30, 34, 52), rect, border_radius=8)
            pygame.draw.rect(self.window, (235, 175, 255), rect, 2, border_radius=8)
            key_text = self.font.render(label, True, (255, 255, 255))
            self.window.blit(key_text, key_text.get_rect(center=(rect.centerx, rect.centery - 9)))
            command_text = self.small_font.render(command, True, (255, 215, 0))
            if command_text.get_width() > rect.w - 6:
                command_text = pygame.transform.smoothscale(command_text, (rect.w - 6, command_text.get_height()))
            self.window.blit(command_text, command_text.get_rect(center=(rect.centerx, rect.centery + 12)))
        if not pygame.key.get_focused():
            warning = self.font.render("CLICK HERE: this window needs the keyboard focus", True, (255, 130, 20))
            self.window.blit(warning, (20, 196))
        pygame.display.flip()

    def run(self):
        rate = rospy.Rate(self.PUBLISH_RATE_HZ)
        while not rospy.is_shutdown():
            if not self.read_keyboard():
                rospy.loginfo("Control pad closed, shutting down control_node.")
                break
            self.publish_held_commands()
            self.draw_pad()
            rate.sleep()
        pygame.quit()


if __name__ == "__main__":
    try:
        ControlNode().run()
    except rospy.ROSInterruptException:
        pass
