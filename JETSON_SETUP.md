# Run on Jetson

Not yet verified on a Jetson.

## Requirements

- JetPack, ZED SDK with the AI module, `pyzed`
- PyTorch with CUDA matching your JetPack version, `ultralytics`, OpenCV
- ROS 2 Humble (ROS node only)
- ZED 2 camera

## 1. Get the branch

`lane_detector.py` expects this exact path.

```bash
git clone --depth 1 --recurse-submodules -b zed2-sdk-test https://github.com/ParadigmEngineering/aks-2026-software.git /home/paradigm/Code/GitHub/aks-2026-software
```

If that folder already holds the team repository, do not switch it to this
branch (other files would disappear from the working copy). Clone elsewhere and
change `WEIGHTS` in `src/vision/vision/lane_detector.py`.

## 2. Maximum performance

```bash
sudo nvpmodel -m 0
sudo jetson_clocks
```

## 3. Export to TensorRT (once)

```bash
cd /home/paradigm/Code/GitHub/aks-2026-software/computer_vision/zed2-photobooth/zed2-sdk-test
yolo export model=../../datasets/Grass-Lane_v1/runs/segment/train5/weights/best.pt format=engine half=True imgsz=416 device=0
```

Both scripts use `best.engine` automatically when it exists.

## 4. Benchmark both models

From the same folder:

```bash
python3 benchmark_models.py --mode both --headless
```

Remove `--headless` to see the preview.

## 5. ROS node

```bash
cd /home/paradigm/Code/GitHub/aks-2026-software
source /opt/ros/humble/setup.bash
rosdep install --from-paths src --ignore-src -r -y
colcon build --symlink-install --packages-up-to vision zed_wrapper
source install/setup.bash
ros2 launch vision vision_launch.py
```

In a second terminal (after both `source` commands):

```bash
ros2 topic echo /lane_center
```

`lane_center` (`geometry_msgs/Point`): `x` cross-track error in inches
(positive: track center is to the right), `y` confidence (0: track not found),
`z` turn ahead (-1 right, 1 left, 0 straight).

Do not run the benchmark and the node together: only one can open the camera.

## Depth model

Depth uses the ZED SDK `NEURAL` mode. No model file is stored in the repository;
the SDK may download and optimize it on first use, which needs internet.
If it is too slow, change `NEURAL` to `NEURAL_LIGHT` in `benchmark_models.py`
(the ROS node gets depth settings from the ZED wrapper).
