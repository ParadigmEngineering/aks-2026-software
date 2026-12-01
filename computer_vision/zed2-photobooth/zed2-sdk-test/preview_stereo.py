"""Display one ZED 2 stereo pair in two OpenCV windows."""

import cv2

from capture_stereo import capture_stereo


def main() -> None:
    left, right = capture_stereo()
    print(f"Left image shape: {left.shape}")
    print(f"Right image shape: {right.shape}")

    try:
        cv2.imshow("Left Camera", left)
        cv2.imshow("Right Camera", right)
        cv2.waitKey(0)
    finally:
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
