# Tells catkin that src/robot_info is a Python package, so the nodes can do
# "from robot_info.engine import ...". Never run this file by hand: catkin_make does it.
from setuptools import setup
from catkin_pkg.python_setup import generate_distutils_setup

setup_args = generate_distutils_setup(
    packages=["robot_info"],
    package_dir={"": "src"},
)

setup(**setup_args)
