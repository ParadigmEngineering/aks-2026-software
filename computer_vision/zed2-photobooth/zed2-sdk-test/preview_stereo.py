"""Display live ZED 2 stereo video in two OpenCV windows."""

import cv2
import pyzed.sl as sl


def main() -> None:
    camera = sl.Camera()
    params = sl.InitParameters()
    params.camera_resolution = sl.RESOLUTION.HD1080
    params.camera_fps = 30
    params.depth_mode = sl.DEPTH_MODE.NONE

    status = camera.open(params)
    if status != sl.ERROR_CODE.SUCCESS:
        raise OSError(f"Cannot open ZED camera: {status}")

    try:
        left = sl.Mat()
        right = sl.Mat()
        runtime = sl.RuntimeParameters()

        cv2.namedWindow("Left Camera", cv2.WINDOW_NORMAL)
        cv2.namedWindow("Right Camera", cv2.WINDOW_NORMAL)
        cv2.resizeWindow("Left Camera", 640, 360)
        cv2.resizeWindow("Right Camera", 640, 360)

        while True:
            if camera.grab(runtime) == sl.ERROR_CODE.SUCCESS:
                left_status = camera.retrieve_image(left, sl.VIEW.LEFT_UNRECTIFIED)
                right_status = camera.retrieve_image(right, sl.VIEW.RIGHT_UNRECTIFIED)
                if left_status == right_status == sl.ERROR_CODE.SUCCESS:
                    cv2.imshow("Left Camera", cv2.cvtColor(left.get_data(), cv2.COLOR_BGRA2BGR))
                    cv2.imshow("Right Camera", cv2.cvtColor(right.get_data(), cv2.COLOR_BGRA2BGR))

            key = cv2.waitKey(1) & 0xFF
            if key in (27, ord("q")):
                break
    finally:
        camera.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
