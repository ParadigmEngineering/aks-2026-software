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
