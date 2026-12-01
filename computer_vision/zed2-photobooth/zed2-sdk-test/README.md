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

The script opens the default ZED camera in VGA mode at 30 FPS with depth
disabled. It uses up to 20 grab attempts, keeps the last complete
unrectified stereo pair, and closes the camera before showing the two
BGR images. Press a key in either preview window to exit.

The [OpenCV capture example](../stereo-camera-test/) shows how to
capture a stereo pair through the camera's USB video interface.
