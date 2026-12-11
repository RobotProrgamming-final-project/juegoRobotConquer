#!/usr/bin/env bash
# End-to-end test of the ROS1 graph without windows: starts roscore and the nodes,
# registers a player, plays through /keyboard_control and checks topics, services
# and parameters. Run after catkin_make and "source devel/setup.bash":
#     rosrun robot_info ros_integration_test.sh
export SDL_VIDEODRIVER=dummy SDL_AUDIODRIVER=dummy
export PYTHONUNBUFFERED=1  # the checks read the node logs while the nodes are still running
LOGS=$(mktemp -d); FAILED=0
check() {  # check "description" "expected" "actual"
  if [ "$2" = "$3" ]; then echo "  ok    $1"; else echo "  FAIL  $1 (expected '$2', got '$3')"; FAILED=1; fi
}
send() { rostopic pub -1 /keyboard_control std_msgs/String "data: '$1'" >/dev/null; }
phase() { rosparam get /game_node/screen_param; }
cleanup() { rosnode kill -a >/dev/null 2>&1; sleep 1; kill $CORE 2>/dev/null; wait 2>/dev/null; }
trap cleanup EXIT

roscore >"$LOGS/core.log" 2>&1 & CORE=$!
sleep 3
rosrun robot_info game_node.py _change_player_color:=3 >"$LOGS/game.log" 2>&1 &
rosrun robot_info result_game_node.py >"$LOGS/result.log" 2>&1 &
sleep 6

echo "Phase 1 (welcome)"
check "screen_param starts in phase1" phase1 "$(phase)"
check "change_player_color taken from the command line" 3 "$(rosparam get /game_node/change_player_color)"
send START; sleep 1
check "START is ignored without player data" phase1 "$(phase)"
printf 'X1\nLucas Kowalski\nab\nluk4sk4\nabc\n21\nultra\nmedium\n' | rosrun robot_info info_user_node.py >"$LOGS/info.log" 2>&1 &
sleep 4
check "info_user_node rejected 4 invalid answers" 4 "$(grep -c 'Invalid value' "$LOGS/info.log")"
check "user_name parameter" "Lucas Kowalski" "$(rosparam get /game_node/user_name)"
check "/difficulty hard accepted in phase1" "success: True" "$(rosservice call /difficulty hard)"
check "/difficulty with an unknown level rejected" "success: False" "$(rosservice call /difficulty bogus)"
check "/user_score before any game" "score: -1" "$(rosservice call /user_score luk4sk4)"

echo "Phase 2 (game)"
send START; sleep 1
check "START begins the game" phase2 "$(phase)"
check "/difficulty rejected in phase2" "success: False" "$(rosservice call /difficulty easy)"
rosparam set /game_node/change_player_color 1; sleep 1
check "colour change logged by game_node" 1 "$(grep -c 'Player color changed to 1 (red)' "$LOGS/game.log")"
rosparam set /game_node/change_player_color 7; sleep 1
check "invalid colour is reverted" 1 "$(rosparam get /game_node/change_player_color)"
send PAUSE; sleep 0.5; send DOWN; sleep 0.5; send DOWN; sleep 0.5; send START; sleep 1
check "pause menu -> MAIN MENU goes back to phase1" phase1 "$(phase)"
send START; sleep 1
echo "  ...flying into the enemies until the drone is destroyed (up to 3 minutes)"
for _ in $(seq 1 90); do
  [ "$(phase)" = phase3 ] && break
  timeout 1.5 rostopic pub -r 30 /keyboard_control std_msgs/String "data: 'RIGHT'" >/dev/null
done

echo "Phase 3 (final)"
check "the game reaches phase3" phase3 "$(phase)"
sleep 2
SCORE=$(timeout 3 rostopic echo -n1 /result_information | head -1)
check "score published on /result_information" 1 "$(echo "$SCORE" | grep -c '^data: [0-9]')"
check "result_game_node printed the final message" 1 "$(grep -c 'Player: luk4sk4' "$LOGS/result.log")"
check "result_game_node got the percentage from /user_score" 1 "$(grep -c 'Score percentage of' "$LOGS/result.log")"
check "/user_score answers a percentage" 1 "$(rosservice call /user_score luk4sk4 | grep -cE '^score: (100|[0-9]{1,2})$')"
send START; sleep 1
check "START goes back to phase1" phase1 "$(phase)"
check "three phase transitions logged" 3 "$(grep -cE 'Welcome phase started|Game phase started|Final phase reached, calculating score' "$LOGS/game.log" | awk '{print ($1>=3)?3:$1}')"

if [ $FAILED = 0 ]; then echo "ALL CHECKS PASSED"; else echo "SOME CHECKS FAILED, logs in $LOGS"; fi
exit $FAILED
