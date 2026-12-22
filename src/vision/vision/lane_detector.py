from pathlib import Path

import cv2
import numpy as np
import rclpy
from cv_bridge import CvBridge
from geometry_msgs.msg import Point
from rclpy.node import Node
from sensor_msgs.msg import Image
from ultralytics import YOLO
import torch

from vision.lane_geometry import lane_from_mask

WEIGHTS = Path('/home/paradigm/Code/GitHub/aks-2026-software/computer_vision/datasets/'
               'Grass-Lane_v1/runs/segment/train5/weights/best.pt')
# Must match the size used to export best.engine.
IMAGE_SIZE = 416
CONFIDENCE = 0.5

class LaneDetector(Node):
    def __init__(self):
        super().__init__('lane_detector')

        


        self.bridge = CvBridge()
        self.latest_depth_map = None

        # load AI model: the TensorRT engine when it has been exported
        engine = WEIGHTS.with_suffix('.engine')
        weights = engine if engine.is_file() else WEIGHTS
        self.model = YOLO(str(weights), task='segment')
        self.get_logger().info(f"YOLO weights: {weights}")

        cuda_status = torch.cuda.is_available()
        self.get_logger().info(f"CUDA STATUS: = {cuda_status}")
        if cuda_status:
            self.get_logger().info("GUCCI")
            self.get_logger().info(f"PyTorch CUDA: {torch.cuda.get_device_name(0)}")
            self.get_logger().info(f"V: {torch.version.cuda}")
        self.get_logger().info(f"YOLO D: {self.model.device}")

        self.image_subscription = self.create_subscription(
            Image,
            'zed/zed_node/rgb/color/rect/image', # TODO: test this with an unrectified image feed
            self.image_callback,
            10
        )

        self.depth_subscription = self.create_subscription(
            Image,
            '/zed/zed_node/depth/depth_registered',
            self.depth_callback,
            10
        )

        # x: cross-track error (in), y: confidence (0 = no track), z: turn
        self.lane_center_pub = self.create_publisher(Point, 'lane_center', 1)

        self.get_logger().info('Lane Detector node established')

    def image_callback(self, data):
        """
        publish the track center for one camera frame
        :param data: left rectified image
        """
        current_frame = self.bridge.imgmsg_to_cv2(data, desired_encoding='bgr8')
        lane_data = self.detect_lanes(current_frame)
        msg = Point()

        if lane_data is not None:
            turn_detected, cross_track_error, confidence_score = lane_data
            msg.x = float(cross_track_error)
            msg.y = float(confidence_score)
            msg.z = float(turn_detected)

        # All zeros when the track is not found: consumers must check y > 0.
        self.lane_center_pub.publish(msg)

    def depth_callback(self, data):
        """
        cache depth map as raw float array in meters
        :param data: tbd
        """
        self.latest_depth_map = self.bridge.imgmsg_to_cv2(data, desired_encoding='passthrough')
        

    def detect_lanes(self, frame):
        """
        segment the track and locate its center
        :param frame: BGR image
        :return lane_data: (turn, cross_track_error, confidence_score) or None
        """
        result = self.model(frame, imgsz=IMAGE_SIZE, conf=CONFIDENCE, verbose=False)[0]
        if result.masks is None or result.boxes is None:
            return None

        mask = np.zeros(frame.shape[:2], dtype=np.uint8)
        confidences = []
        for polygon, cls, confidence in zip(result.masks.xy, result.boxes.cls, result.boxes.conf):
            if result.names[int(cls)] != 'Lane' or len(polygon) < 3:
                continue
            cv2.fillPoly(mask, [polygon.astype(np.int32)], 1)
            confidences.append(float(confidence))

        if not confidences:
            return None

        # Keep the largest region so a separate stretch of track cannot widen it.
        count, labels, stats, _ = cv2.connectedComponentsWithStats(mask)
        if count < 2:
            return None
        largest = 1 + int(np.argmax(stats[1:, cv2.CC_STAT_AREA]))
        geometry = lane_from_mask(labels == largest)
        if geometry is None:
            return None

        turn, cross_track_error = geometry
        return turn, cross_track_error, max(confidences)

def main(args=None):
    """
    setup.py looks for a function in this lane_detector so this function call 
    structure is required
    """
    rclpy.init(args=args)
    node = LaneDetector()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    node.destroy_node()
    rclpy.shutdown()
    
if __name__ == '__main__':
    main()

    