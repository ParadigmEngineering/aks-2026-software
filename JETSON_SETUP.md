# Run on Jetson

Not yet verified on a Jetson.

## Requirements

- JetPack, ZED SDK with the AI module, `pyzed`
- PyTorch with CUDA matching your JetPack version, `ultralytics`, OpenCV
- ROS 2 Humble (ROS node only)
- ZED 2 camera

## 1. Get the branch

`lane_detector.py` expects this exact path. Use `git clone`, not the GitHub ZIP:
the ZIP lacks the ZED wrapper, so the ROS node will not build.

```bash
git clone --depth 1 --recurse-submodules -b zed2-sdk-test https://github.com/ParadigmEngineering/aks-2026-software.git /home/paradigm/Code/GitHub/aks-2026-software
```

### If that folder already exists

`fatal: destination path ... already exists` means the team repository is there.
Do not delete it or switch its branch. Clone next to it instead:

```bash
git clone --depth 1 --recurse-submodules -b zed2-sdk-test https://github.com/ParadigmEngineering/aks-2026-software.git /home/paradigm/Code/GitHub/aks-model-test
```

Then use `aks-model-test` in place of `aks-2026-software` in every path below.
For the ROS node, also point the model path to the new folder:

```bash
sed -i 's#GitHub/aks-2026-software/#GitHub/aks-model-test/#' /home/paradigm/Code/GitHub/aks-model-test/src/vision/vision/lane_detector.py
```

Then pin NumPy 1.x (PyTorch builds made for NumPy 1.x fail with NumPy 2):

```bash
python3 -m pip install "numpy<2" "opencv-python<4.11"
```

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

Run `cd` and `yolo export` as two separate commands. The export may install
extra packages and upgrade NumPy again; if so, pin it again and re-run.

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


eror
paradigm@jetson:~/Downloads/aks-2026-software-zed2-sdk-test (1)$ cd /home/paradigm/Code/GitHub/aks-2026-software/computer_vision/zed2-photobooth/zed2-sdk-test
yolo export model=../../datasets/Grass-Lane_v1/runs/segment/train5/weights/best.pt format=engine half=True imgsz=416 device=0
bash: cd: /home/paradigm/Code/GitHub/aks-2026-software/computer_vision/zed2-photobooth/zed2-sdk-test: No such file or directory

A module that was compiled using NumPy 1.x cannot be run in
NumPy 2.2.6 as it may crash. To support both 1.x and 2.x
versions of NumPy, modules must be compiled with NumPy 2.0.
Some module may need to rebuild instead e.g. with 'pybind11>=2.12'.

If you are a user of the module, the easiest solution will be to
downgrade to 'numpy<2' or try to upgrade the affected module.
We expect that some modules will need time to support NumPy 2.

Traceback (most recent call last):  File "/home/paradigm/.local/bin/yolo", line 5, in <module>
    from ultralytics.cfg import entrypoint
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/__init__.py", line 13, in <module>
    from ultralytics.utils import ASSETS, SETTINGS
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/utils/__init__.py", line 26, in <module>
    import torch
  File "/home/paradigm/.local/lib/python3.10/site-packages/torch/__init__.py", line 2113, in <module>
    from torch._higher_order_ops import cond
  File "/home/paradigm/.local/lib/python3.10/site-packages/torch/_higher_order_ops/__init__.py", line 1, in <module>
    from .cond import cond
  File "/home/paradigm/.local/lib/python3.10/site-packages/torch/_higher_order_ops/cond.py", line 4, in <module>
    import torch._subclasses.functional_tensor
  File "/home/paradigm/.local/lib/python3.10/site-packages/torch/_subclasses/functional_tensor.py", line 41, in <module>
    class FunctionalTensor(torch.Tensor):
  File "/home/paradigm/.local/lib/python3.10/site-packages/torch/_subclasses/functional_tensor.py", line 257, in FunctionalTensor
    cpu = _conversion_method_template(device=torch.device("cpu"))
/home/paradigm/.local/lib/python3.10/site-packages/torch/_subclasses/functional_tensor.py:257: UserWarning: Failed to initialize NumPy: _ARRAY_API not found (Triggered internally at /opt/pytorch/pytorch/torch/csrc/utils/tensor_numpy.cpp:84.)
  cpu = _conversion_method_template(device=torch.device("cpu"))
2026-12-22 19:48:35.199195320 [W:onnxruntime:Default, device_discovery.cc:164 DiscoverDevicesForPlatform] GPU device discovery failed: device_discovery.cc:89 ReadFileContents Failed to open file: "/sys/class/drm/card0/device/vendor"
Traceback (most recent call last):
  File "/home/paradigm/.local/bin/yolo", line 8, in <module>
    sys.exit(entrypoint())
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/cfg/__init__.py", line 976, in entrypoint
    model = YOLO(model, task=task)
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/models/yolo/model.py", line 76, in __init__
    super().__init__(model=model, task=task, verbose=verbose)
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/engine/model.py", line 144, in __init__
    self._load(model, task=task)
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/engine/model.py", line 283, in _load
    self.model, self.ckpt = load_checkpoint(weights)
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/nn/tasks.py", line 1515, in load_checkpoint
    ckpt, weight = torch_safe_load(weight)  # load ckpt
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/nn/tasks.py", line 1463, in torch_safe_load
    ckpt = torch_load(file, map_location="cpu")
  File "/home/paradigm/.local/lib/python3.10/site-packages/ultralytics/utils/patches.py", line 178, in torch_load
    return torch.load(*args, **kwargs)
  File "/home/paradigm/.local/lib/python3.10/site-packages/torch/serialization.py", line 1004, in load
    with _open_file_like(f, 'rb') as opened_file:
  File "/home/paradigm/.local/lib/python3.10/site-packages/torch/serialization.py", line 448, in _open_file_like
    return _open_file(name_or_buffer, mode)
  File "/home/paradigm/.local/lib/python3.10/site-packages/torch/serialization.py", line 429, in __init__
    super().__init__(open(name, mode))
FileNotFoundError: [Errno 2] No such file or directory: '../../datasets/Grass-Lane_v1/runs/segment/train5/weights/best.pt'
paradigm@jetson:~/Downloads/aks-2026-software-zed2-sdk-test (1)$ ^C
paradigm@jetson:~/Downloads/aks-2026-software-zed2-sdk-test (1)$

## Troubleshooting

| Error | Fix |
|---|---|
| `compiled using NumPy 1.x cannot be run in NumPy 2` | Pin NumPy (end of step 1) |
| `No such file or directory: ... best.pt` | You are not in the `zed2-sdk-test` folder (step 3) |
| `GPU device discovery failed` (onnxruntime warning) | Usually harmless |

To check the environment:

```bash
python3 -c "import numpy, torch; print(numpy.__version__, torch.__version__, torch.cuda.is_available())"
```
