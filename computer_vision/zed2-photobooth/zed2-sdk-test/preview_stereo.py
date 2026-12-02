"""Display live ZED 2 stereo video and NVIDIA GPU depth."""

import argparse

import cv2
import pyzed.sl as sl


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--gpu", type=int, default=-1, metavar="ID",
        help="CUDA device index (-1 lets the ZED SDK choose)",
    )
    args = parser.parse_args()
    if args.gpu < -1:
        parser.error("--gpu must be -1 or a non-negative CUDA device index")

    camera = sl.Camera()
    params = sl.InitParameters()
    params.camera_resolution = sl.RESOLUTION.HD1080
    params.camera_fps = 30
    params.depth_mode = sl.DEPTH_MODE.NEURAL
    params.sdk_gpu_id = args.gpu

    status = camera.open(params)
    if status != sl.ERROR_CODE.SUCCESS:
        raise OSError(f"Cannot open ZED camera with NEURAL depth (GPU {args.gpu}): {status}")

    try:
        views = (
            ("Left Camera", sl.VIEW.LEFT, sl.Mat()),
            ("Right Camera", sl.VIEW.RIGHT, sl.Mat()),
            ("Depth", sl.VIEW.DEPTH, sl.Mat()),
        )
        runtime = sl.RuntimeParameters()
        runtime.enable_depth = True

        for title, _, _ in views:
            cv2.namedWindow(title, cv2.WINDOW_NORMAL)
            cv2.resizeWindow(title, 640, 360)

        while True:
            if camera.grab(runtime) == sl.ERROR_CODE.SUCCESS:
                for title, view, image in views:
                    if camera.retrieve_image(image, view) == sl.ERROR_CODE.SUCCESS:
                        cv2.imshow(title, image.get_data())

            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                break
    finally:
        camera.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
