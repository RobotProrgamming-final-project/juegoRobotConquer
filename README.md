# CYBER DRONE: OVERDRIVE — ROS branch

Retro 8/16-bit aerial arcade game written in Python with Pygame. You fly a small
combat drone through 8 stages of mechanical enemies up to a final boss.

On this branch (`ROS`) the game is played **through ROS nodes**: one node asks who
the player is, another reads the keyboard, another runs the game and another shows
the result. A fifth node listens from ROS2 through `ros1_bridge`.
The original single-script game lives on the `game` branch.

Robot Programming — final assignment, part I (publishers, subscribers, custom
message) and part II (services, parameters, launcher, ROS2 bridge).

| Phase 1 · Welcome | Phase 2 · Game | Phase 3 · Final |
| :---: | :---: | :---: |
| ![Welcome screen greeting the player](docs/img/phase1_welcome.png) | ![The drone, tinted red, in stage 1](docs/img/phase2_game.png) | ![Final screen with score and player data](docs/img/phase3_final.png) |

## Contents

- [What is in the repository](#what-is-in-the-repository)
- [Requirements and installation](#requirements-and-installation)
- [Build](#build)
- [Run the game (ROS1)](#run-the-game-ros1)
- [How to play](#how-to-play)
- [How the nodes talk to each other](#how-the-nodes-talk-to-each-other)
- [Services](#services)
- [Parameters](#parameters)
- [ROS2: bridge, listener node and rosbag](#ros2-bridge-listener-node-and-rosbag)
- [Extra: bridging the custom message and services](#extra-bridging-the-custom-message-and-services)
- [Tests](#tests)
- [Troubleshooting](#troubleshooting)

## What is in the repository

```
catkin_ws/src/                      ROS1 (Noetic) workspace sources
├── robot_info/                     the game and its four nodes
│   ├── scripts/                    info_user_node.py, game_node.py, control_node.py, result_game_node.py
│   ├── src/robot_info/             Python package with the game engine (no ROS inside)
│   │   ├── engine.py               entities, rules, drawing
│   │   └── extract_assets.py       cuts the sprites out of the sheets on first run
│   ├── assets/                     backgrounds, sprite sheets, music and sounds
│   ├── launch/robot_info.launch    starts the complete game
│   ├── test/                       engine tests and the ROS integration test
│   ├── setup.py, CMakeLists.txt, package.xml
└── robotinfo_msgs/                 custom interfaces
    ├── msg/GameUserMsg.msg
    └── srv/GetUserScore.srv, SetGameDifficulty.srv

ros2_ws/                            ROS2 (Foxy) workspace
├── src/robot_info2/                listener node robot_info2_node.py and its launch file
├── src/robot_info_msgs/            ROS2 copy of the interfaces (extra)
└── bags/robot_info2.bag/           rosbag2 recording of /keyboard_control
```

The package layout is "Option 1" of the assignment: the nodes are thin files in
`scripts/` and the rendering code is an importable Python package in `src/robot_info/`,
declared in `setup.py`.

The assignment names the packages `game_pr`/`game_msgs` in part I and
`robot_info`/`robotinfo_msgs` in part II. The part II names are used everywhere,
since both parts are delivered together.

## Requirements and installation

- Ubuntu 20.04 (native or WSL2 with WSLg) with **ROS Noetic** and, for the ROS2 part, **ROS2 Foxy**.
- Python 3.8 with **pygame 2**, NumPy and Pillow.

```bash
sudo apt update
sudo apt install python3-pip python3-numpy python3-pil xterm
pip3 install --user "pygame>=2.1"     # the apt package of 20.04 is pygame 1.9, too old

# only for the ROS2 part
sudo apt install ros-foxy-ros1-bridge ros-foxy-ros2bag ros-foxy-rosbag2-storage-default-plugins \
                 python3-colcon-common-extensions
```

## Build

Clone the branch and build the ROS1 workspace:

```bash
git clone -b ROS https://github.com/luk4sk4/juegoRobotConquer.git
cd juegoRobotConquer/catkin_ws
source /opt/ros/noetic/setup.bash
catkin_make
source devel/setup.bash
```

`source devel/setup.bash` is needed in **every new terminal** that runs a node.

## Run the game (ROS1)

### Everything with the launcher

```bash
roslaunch robot_info robot_info.launch
```

It starts `roscore`, the four nodes and three windows: the game, the **control pad**
(keyboard) and an xterm where `info_user_node` asks for your data.
Options: `player_color:=1|2|3` (red, purple, blue) and `terminal_prefix:=""` to
answer the questions in the same terminal instead of an xterm.

### Node by node

One terminal each, all with `source devel/setup.bash` done:

```bash
roscore
rosrun robot_info game_node.py          # game window, waits for the player
rosrun robot_info result_game_node.py   # prints the result at the end
rosrun robot_info control_node.py       # control pad window
rosrun robot_info info_user_node.py     # asks name, username, age and difficulty
```

The start order does not matter: `/user_information` and `/result_information`
are latched, so a node that starts late still receives the last message.

## How to play

1. Answer the questions of `info_user_node`. The welcome screen greets you by name.
2. **Click the control pad window** so it has the keyboard focus, and press `ENTER`.
3. Play. When the drone is destroyed (or the boss is), the final screen shows your
   score and `result_game_node` prints it together with its percentage.
4. `ENTER` goes back to the welcome screen for another game.

| Key (in the control pad) | Command published | Effect |
| :--- | :--- | :--- |
| Arrow keys | `RIGHT` `LEFT` `UP` `DOWN` | Move the drone. In the welcome screen, left/right change the difficulty; in the pause menu, up/down move the selection |
| `SPACE` | `SHOOT` | Laser in the flight direction |
| `Q` | `SHOOT_BACK` | Turn around and shoot backwards |
| `SHIFT` | `DASH` | Fast dodge, costs 20 energy |
| `E` (hold 1 s) | `BEAM` | Mega beam, costs 45 energy |
| `ENTER` | `START` | Start the game / accept in menus / leave the final screen |
| `P` | `PAUSE` | Pause and resume |

In the game window, `F11` toggles full screen and `F12` saves a screenshot in
`~/cyber_drone_screenshots`. Energy does not recharge by itself:
pick up the blue canisters (green ones repair health).

## How the nodes talk to each other

```
                    /user_information (GameUserMsg)
 info_user_node ───────────────┬──────────────────────────► result_game_node
        │                      ▼                                  ▲      │
        │ srv /difficulty  ┌─────────┐  /result_information (Int64)      │
        └─────────────────►│game_node│───────────────────────────┘      │
                           │         │◄─────────────────────────────────┘
 control_node ────────────►│         │        srv /user_score
        │ /keyboard_control└─────────┘
        │   (String)
        ▼
   ros1_bridge ──► info_ros2_node (ROS2, package robot_info2)
```

| Link | Kind | Name | Type | From → to |
| :--- | :--- | :--- | :--- | :--- |
| Player data | topic | `/user_information` | `robotinfo_msgs/GameUserMsg` | `info_user_node` → `game_node`, `result_game_node` |
| Movement | topic | `/keyboard_control` | `std_msgs/String` | `control_node` → `game_node`, `info_ros2_node` (bridged) |
| Final score | topic | `/result_information` | `std_msgs/Int64` | `game_node` → `result_game_node` |
| Set difficulty | service | `/difficulty` | `robotinfo_msgs/SetGameDifficulty` | `info_user_node` (or anyone) → `game_node` |
| Get score | service | `/user_score` | `robotinfo_msgs/GetUserScore` | `result_game_node` → `game_node` |
| Game state | parameters | `user_name`, `change_player_color`, `screen_param` | string / int / string | stored in `game_node` |

`GameUserMsg`:

```
string name
string username
int64 age
```

What each node does:

- **`info_user_node`** asks for full name, username and age, rejecting invalid
  answers (digits in the name, username with spaces, age that is not a number...).
  It also asks for a difficulty and requests it through the `/difficulty` service.
  Then it publishes one `GameUserMsg`.
- **`control_node`** only reads the keyboard. While a key is held it publishes its
  command 30 times per second; when the key is released the messages stop.
  `START` and `PAUSE` are sent once per press.
- **`game_node`** runs the game in three phases, each one a method of the class:
  `welcome_phase` (waits for the player data and greets the player), `game_phase`
  (moves the drone with the commands received) and `final_phase` (computes the score
  and publishes it). A command stays active for 0.15 s after its last message, which
  is how a stream of messages becomes "the key is held". It logs every transition:
  `Welcome phase started.`, `Game phase started.`, `Final phase reached, calculating score.`
- **`result_game_node`** stores the player data, and when the score arrives prints
  username and score, then asks `/user_score` for the percentage and prints it.

No node uses global variables: publishers, subscribers, player data, score and
phase live inside each node's class.

## Services

Both are offered by `game_node`.

**`/user_score`** (`GetUserScore`) returns the score of a username as a percentage.

```
string username
---
int64 score
```

The percentage is measured against the arcade record shown in the game as
`HIGH SCORE` (50000 points): 12500 points → 25, the record or more → 100.
A username without a finished game gets `-1`.

```bash
rosservice call /user_score "username: 'luk4sk4'"
```

**`/difficulty`** (`SetGameDifficulty`) changes the difficulty, only on the welcome
screen (phase 1).

```
string change_difficulty
---
bool success
```

Accepts `easy`, `medium` or `hard`. Answers `True` if the game is in phase 1 and the
level is one of those three; `False` in any other phase (and the difficulty does not change).

```bash
rosservice call /difficulty "change_difficulty: 'hard'"
```

## Parameters

Private parameters of `game_node`, so their full names start with `/game_node/`.

| Parameter | Type | What it does |
| :--- | :--- | :--- |
| `user_name` | string | Name of the player; `game_node` writes it when the data arrives |
| `change_player_color` | int | Drone colour: `1` red, `2` purple, `3` blue. Can be changed while playing |
| `screen_param` | string | Current phase: `phase1` (welcome), `phase2` (game), `phase3` (final) |

```bash
rosparam get /game_node/screen_param
rosparam get /game_node/user_name
rosparam set /game_node/change_player_color 1     # the drone turns red within a quarter of a second
```

## ROS2: bridge, listener node and rosbag

`ros1_bridge` copies the `std_msgs/String` commands of `/keyboard_control` from ROS1
to ROS2, where the node `info_ros2_node` (file `robot_info2/robot_info2_node.py`,
package `robot_info2`) receives them.

Build the ROS2 workspace (a terminal with only ROS2 sourced):

```bash
cd juegoRobotConquer/ros2_ws
source /opt/ros/foxy/setup.bash
colcon build --packages-select robot_info2
```

With the game running in ROS1, open three more terminals:

```bash
# Terminal A - the bridge needs both environments, ROS1 first
source /opt/ros/noetic/setup.bash
source /opt/ros/foxy/setup.bash
ros2 run ros1_bridge dynamic_bridge

# Terminal B - the ROS2 listener
source /opt/ros/foxy/setup.bash
source ros2_ws/install/setup.bash
ros2 run robot_info2 robot_info2_node

# Terminal C - record the bag from ROS2
source /opt/ros/foxy/setup.bash
ros2 bag record -o robot_info2.bag /keyboard_control
```

Terminals B and C can be replaced by one launch file:

```bash
ros2 launch robot_info2 robot_info2.launch.py record:=true
```

`dynamic_bridge` only bridges a topic when there is a publisher on one side and a
subscriber on the other, so start the listener (or the recording) and press some keys.
In ROS2 a bag is a folder; the recorded one is in `ros2_ws/bags/robot_info2.bag/`
(a whole game: 1533 commands in 28 seconds):

```bash
ros2 bag info ros2_ws/bags/robot_info2.bag
ros2 bag play ros2_ws/bags/robot_info2.bag     # replays the commands for the listener
```

## Extra: bridging the custom message and services

The binary `ros1_bridge` only knows the standard interfaces. To bridge
`/user_information` (`GameUserMsg`) and the services `/user_score` and `/difficulty`,
the bridge is **built from source** with our interfaces visible on both sides:

- ROS1: `robotinfo_msgs` (in `catkin_ws`).
- ROS2: `robot_info_msgs` (in `ros2_ws`), with the same definitions and a
  `mapping_rules.yaml` that pairs the two package names, because they are different.

```bash
# 1. ROS2 interfaces (terminal with only ROS2)
cd juegoRobotConquer/ros2_ws
source /opt/ros/foxy/setup.bash
colcon build --packages-select robot_info_msgs robot_info2

# 2. The bridge (new terminal; ROS1 first, then ROS2, then both workspaces)
mkdir -p ~/bridge_ws/src && cd ~/bridge_ws/src
git clone -b foxy https://github.com/ros2/ros1_bridge.git
cd ~/bridge_ws
source /opt/ros/noetic/setup.bash
source /opt/ros/foxy/setup.bash
source ~/juegoRobotConquer/catkin_ws/devel/setup.bash
source ~/juegoRobotConquer/ros2_ws/install/local_setup.bash
MAKEFLAGS=-j4 colcon build --symlink-install --packages-select ros1_bridge --cmake-force-configure
```

The build takes about 10 minutes and a lot of memory (hence `-j4`). Check that the
pairs were found, then run it with the game started:

```bash
source ~/bridge_ws/install/local_setup.bash        # in the same terminal as the build
ros2 run ros1_bridge dynamic_bridge --print-pairs | grep robot_info
ros2 run ros1_bridge dynamic_bridge --bridge-all-topics
```

```
- 'robot_info_msgs/msg/GameUserMsg' (ROS 2) <=> 'robotinfo_msgs/GameUserMsg' (ROS 1)
- 'robot_info_msgs/srv/GetUserScore' (ROS 2) <=> 'robotinfo_msgs/GetUserScore' (ROS 1)
- 'robot_info_msgs/srv/SetGameDifficulty' (ROS 2) <=> 'robotinfo_msgs/SetGameDifficulty' (ROS 1)
```

From a ROS2 terminal (`source /opt/ros/foxy/setup.bash; source ros2_ws/install/setup.bash`):

```bash
ros2 topic echo /user_information robot_info_msgs/msg/GameUserMsg
ros2 service call /difficulty robot_info_msgs/srv/SetGameDifficulty "{change_difficulty: 'hard'}"
ros2 service call /user_score robot_info_msgs/srv/GetUserScore "{username: 'luk4sk4'}"
```

The player data published in ROS1 appears in ROS2, and the two services of
`game_node` (ROS1) answer calls made from ROS2.

## Tests

```bash
# Game engine and input validation, no ROS master and no window needed
cd catkin_ws/src/robot_info
python3 -m pytest test/test_engine.py

# The whole ROS1 graph without windows: phases, services, parameters and result
rosrun robot_info ros_integration_test.sh
```

The integration test starts its own `roscore`, registers a player, plays through
`/keyboard_control` until the drone is destroyed and prints one line per check.

## Troubleshooting

- **The drone does not move.** The control pad window does not have the focus
  (it shows an orange warning). Click on it.
- **`ModuleNotFoundError: No module named 'pygame'`** or errors about `border_radius`:
  pygame is missing or is version 1.9. Run `pip3 install --user "pygame>=2.1"`.
- **`roslaunch` fails with `xterm: not found`.** Install it (`sudo apt install xterm`)
  or launch with `terminal_prefix:=""`.
- **`/usr/bin/env: 'python3\r': No such file`.** The files were checked out with
  Windows line endings. Clone again inside Linux/WSL; `.gitattributes` forces LF.
- **The bridge prints `ROS_DISTRO was set to 'noetic' before`.** It is only a warning
  of having both ROS versions sourced in one terminal, which the bridge needs.
- **No sound in WSL.** The game keeps working; audio depends on WSLg's PulseAudio.
