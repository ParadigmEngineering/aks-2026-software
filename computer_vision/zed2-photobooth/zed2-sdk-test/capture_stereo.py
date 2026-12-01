"""Capture one unrectified stereo pair from a ZED 2 using the ZED SDK."""

import cv2
import numpy as np
import pyzed.sl as sl


def capture_stereo(*, warmup_frames: int = 20) -> tuple[np.ndarray, np.ndarray]:
    """Return independent left and right BGR images in VGA mode."""
    if warmup_frames < 1:
        raise ValueError("warmup_frames must be at least 1")

    camera = sl.Camera()
    params = sl.InitParameters()
    params.camera_resolution = sl.RESOLUTION.VGA
    params.camera_fps = 30
    params.depth_mode = sl.DEPTH_MODE.NONE

    status = camera.open(params)
    if status != sl.ERROR_CODE.SUCCESS:
        raise OSError(f"Cannot open ZED camera: {status}")

    try:
        left = sl.Mat()
        right = sl.Mat()
        runtime = sl.RuntimeParameters()
        pair = None

        for _ in range(warmup_frames):
            status = camera.grab(runtime)
            if status != sl.ERROR_CODE.SUCCESS:
                continue
            status = camera.retrieve_image(left, sl.VIEW.LEFT_UNRECTIFIED)
            if status != sl.ERROR_CODE.SUCCESS:
                continue
            status = camera.retrieve_image(right, sl.VIEW.RIGHT_UNRECTIFIED)
            if status != sl.ERROR_CODE.SUCCESS:
                continue

            pair = (
                cv2.cvtColor(left.get_data(), cv2.COLOR_BGRA2BGR),
                cv2.cvtColor(right.get_data(), cv2.COLOR_BGRA2BGR),
            )

        if pair is None:
            raise OSError(f"ZED did not return a stereo pair: {status}")
        return pair
    finally:
        camera.close()
