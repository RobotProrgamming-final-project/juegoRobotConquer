from setuptools import setup

package_name = "robot_info2"

setup(
    name=package_name,
    version="1.0.0",
    packages=[package_name],
    data_files=[
        ("share/ament_index/resource_index/packages", ["resource/" + package_name]),
        ("share/" + package_name, ["package.xml"]),
        ("share/" + package_name + "/launch", ["launch/robot_info2.launch.py"]),
    ],
    install_requires=["setuptools"],
    zip_safe=True,
    maintainer="luk4sk4",
    maintainer_email="user@todo.todo",
    description="ROS2 listener of the Cyber Drone game commands bridged from ROS1.",
    license="MIT",
    entry_points={
        "console_scripts": [
            # ros2 run robot_info2 robot_info2_node
            "robot_info2_node = robot_info2.robot_info2_node:main",
        ],
    },
)
