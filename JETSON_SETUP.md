## Setup (once)

```bash
git clone --depth 1 --recurse-submodules -b zed2-sdk-test https://github.com/ParadigmEngineering/aks-2026-software.git /home/paradigm/Code/GitHub/aks-model-test
```

```bash
python3 -m pip install "numpy<2" "opencv-python<4.11"
```

## Run

```bash
cd /home/paradigm/Code/GitHub/aks-model-test && git pull
```

```bash
cd /home/paradigm/Code/GitHub/aks-model-test/computer_vision/datasets/Grass-Lane_v1/runs/segment/train5/weights && cp best.pt best_640.pt && yolo export model=best_640.pt format=engine half=True imgsz=384,640 device=0
```

```bash
sudo nvpmodel -m 0 && sudo jetson_clocks
```

```bash
cd /home/paradigm/Code/GitHub/aks-model-test/computer_vision/zed2-photobooth/zed2-sdk-test && python3 benchmark_models.py --resolution HD720 --camera-fps 60 --depth-fps 60 --depth-mode NEURAL_LIGHT --weights ../../datasets/Grass-Lane_v1/runs/segment/train5/weights/best_640.engine --imgsz 384 640
```

## ROS node

```bash
cd /home/paradigm/Code/GitHub/aks-model-test && sed -i 's#GitHub/aks-2026-software/#GitHub/aks-model-test/#' src/vision/vision/lane_detector.py && yolo export model=computer_vision/datasets/Grass-Lane_v1/runs/segment/train5/weights/best.pt format=engine half=True imgsz=416 device=0
```

```bash
cd /home/paradigm/Code/GitHub/aks-model-test && source /opt/ros/humble/setup.bash && rosdep install --from-paths src --ignore-src -r -y && colcon build --symlink-install --packages-up-to vision zed_wrapper && source install/setup.bash && ros2 launch vision vision_launch.py
```
