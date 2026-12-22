# Jetson commands

Copy each block and paste it into the terminal.

## Install (once)

```bash
git clone --depth 1 --recurse-submodules -b zed2-sdk-test https://github.com/ParadigmEngineering/aks-2026-software.git /home/paradigm/Code/GitHub/aks-model-test
```

```bash
sed -i 's#GitHub/aks-2026-software/#GitHub/aks-model-test/#' /home/paradigm/Code/GitHub/aks-model-test/src/vision/vision/lane_detector.py
```

```bash
python3 -m pip install "numpy<2" "opencv-python<4.11"
```

Check (should print `OK ... True`):

```bash
python3 -c "import numpy, torch, pyzed.sl; print('OK', numpy.__version__, torch.cuda.is_available())"
```

## Export to TensorRT (once)

```bash
cd /home/paradigm/Code/GitHub/aks-model-test/computer_vision/zed2-photobooth/zed2-sdk-test && yolo export model=../../datasets/Grass-Lane_v1/runs/segment/train5/weights/best.pt format=engine half=True imgsz=416 device=0
```

## Test both models

```bash
sudo nvpmodel -m 0 && sudo jetson_clocks
```

```bash
cd /home/paradigm/Code/GitHub/aks-model-test/computer_vision/zed2-photobooth/zed2-sdk-test && python3 benchmark_models.py --mode both
```

## ROS node

Build (once):

```bash
cd /home/paradigm/Code/GitHub/aks-model-test && source /opt/ros/humble/setup.bash && rosdep install --from-paths src --ignore-src -r -y && colcon build --symlink-install --packages-up-to vision zed_wrapper
```

Run:

```bash
cd /home/paradigm/Code/GitHub/aks-model-test && source /opt/ros/humble/setup.bash && source install/setup.bash && ros2 launch vision vision_launch.py
```

Output (second terminal):

```bash
cd /home/paradigm/Code/GitHub/aks-model-test && source /opt/ros/humble/setup.bash && source install/setup.bash && ros2 topic echo /lane_center
```

## Update the code

```bash
cd /home/paradigm/Code/GitHub/aks-model-test && git pull
```
