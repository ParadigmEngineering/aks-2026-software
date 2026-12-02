# ZED 2 SDK stereo capture test

Connect a ZED 2 and run this preview on Windows or Ubuntu with a
supported NVIDIA GPU, or on an NVIDIA Jetson with the matching SDK.
The preview requires a graphical session.

1. [Install the ZED SDK for your platform](https://docs.stereolabs.com/docs/development/zed-sdk/supported-platforms/).
2. Use the SDK's `get_python_api.py` script to [install `pyzed`](https://docs.stereolabs.com/docs/development/api-languages/python)
   in the Python environment you will use for the preview.
3. From this directory, run:

   ```sh
   python -m pip install opencv-python
   python preview_stereo.py
   ```

The preview shows live rectified stereo video at 1920 × 1080 per eye
and a third window with the depth map aligned to the left image.
The camera is configured for 30 FPS. Actual preview FPS depends on the GPU.
Press `q` or Esc in any preview window to exit.

Install the ZED SDK with its AI module. The SDK runs its
[NEURAL depth model](https://docs.stereolabs.com/docs/development/zed-sdk/modules/depth-sensing/depth-modes/)
on the NVIDIA GPU. The first launch may download and optimize the model.
By default, the SDK selects a CUDA device. To choose a device explicitly,
pass its CUDA index:

```sh
python preview_stereo.py --gpu 1
```

The depth window shows the SDK's normalized preview. Brighter pixels
represent closer surfaces.

`capture_stereo.py` captures a single VGA stereo pair for use from Python.

The [OpenCV capture example](../stereo-camera-test/) shows how to
capture a stereo pair through the camera's USB video interface.

## Benchmark NEURAL depth and Grass/Lane YOLO together

Install a CUDA-enabled PyTorch build for your machine and Ultralytics in
the same Python environment as `pyzed`. On Jetson, use the PyTorch build
that matches your JetPack version. The default weights match the model in
[`data-visuals.py`](../../data-visuals.py).

```sh
python benchmark_models.py --mode depth --gpu 0 --seconds 30
python benchmark_models.py --mode yolo --gpu 0 --seconds 30
python benchmark_models.py --mode both --gpu 0 --seconds 30
```

The benchmark uses one ZED camera at 1080p per eye and 30 FPS, without
preview windows. YOLO reads the rectified left image with a 640-pixel
inference size. In combined mode, the YOLO worker can run while the main
thread retrieves the next ZED frame and depth map. If YOLO is still busy,
the launcher skips submitting that frame. GPU scheduling determines how
much of the work overlaps. Compare depth FPS, YOLO FPS and mean YOLO
latency across runs. Measurements exclude model warm-up and include the
final in-flight YOLO prediction. Use `--weights /path/to/best.pt` to select
another YOLO checkpoint.
