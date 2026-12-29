import pyzed.sl as sl
import cv2
import math
import numpy as np
import sys

from obstacle_detection import floor_obstacles

# Height of the occupied kart envelope, including a pitch/suspension margin.
# A pixel above this clearance won't be considered a potential obstacle.
KART_CLEARANCE_M = .95

# Tuple containing fx, fy, cx, cy. 
# fx & fy are the horizontal and vertical focal lengths of the camera's lenses in pixels.
# cx and cy and the pixel coordinates of the optical centre of the camera. 
# INTRINSICS = (0, 0, 0, 0) # idk yet

# Optional info on camera pitch, camera height
MOUNT = None

# Create a camera object
zed = sl.Camera()

# Create a InitParameters object and set configuration parameters
init_params = sl.InitParameters()
init_params.depth_mode = sl.DEPTH_MODE.NEURAL  # Use NEURAL depth mode
init_params.coordinate_units = sl.UNIT.METER  # Use meter units (for depth measurements)

# Open the camera
status = zed.open(init_params)
if status > sl.ERROR_CODE.SUCCESS: #Ensure the camera has opened succesfully
    print("Camera Open : "+repr(status)+". Exit program.")
    exit()

# Display some info on the camera
zed_info = zed.get_camera_info()
zed_serial = zed_info.serial_number
zed_calibration = zed_info.camera_configuration.calibration_parameters
left_camera = zed_calibration.left_cam  

# Tuple containing fx, fy, cx, cy. 
# fx & fy are the horizontal and vertical focal lengths of the camera's lenses in pixels.
# cx and cy and the pixel coordinates of the optical centre of the camera. 
INTRINSICS = (
    left_camera.fx,
    left_camera.fy,
    left_camera.cx,
    left_camera.cy
)

print(f"Opened ZED Camera (Serial: {zed_serial})")
print(f"fx: {left_camera.fx}")
print(f"fy: {left_camera.fy}")
print(f"cx: {left_camera.cx}")
print(f"cy: {left_camera.cy}")

# Create and set RuntimeParameters after opening the camera
runtime_parameters = sl.RuntimeParameters()

image = sl.Mat()
depth_map = sl.Mat()

# mirror_ref = sl.Transform()
# mirror_ref.set_translation(sl.Translation(2.75,4.0,0))

while True:
    # A new image is available if grab() returns ERROR_CODE.SUCCESS or a WARNING (an error_code lower than ERROR_CODE.SUCCESS)
    if zed.grab(runtime_parameters) <= sl.ERROR_CODE.SUCCESS:
        # Retrieve left image
        zed.retrieve_image(image, sl.VIEW.LEFT)
        # Retrieve depth map. Depth is aligned on the left image
        zed.retrieve_measure(depth_map, sl.MEASURE.DEPTH)
        # Convert the depth map to a NumPy array
        depth = depth_map.get_data()

        # Get and print distance value in mm at the center of the image
        # We measure the distance camera - object using Euclidean distance
        # x = round(image.get_width() / 2)
        # y = round(image.get_height() / 2)
        # err, depth_value = depth_map.get_value(x, y)

        # if math.isfinite(depth_value):
        #     print(f"Distance to Camera at {{{x};{y}}}: {depth_value}")
        # else:
        #     print(f"The distance can not be computed at {{{x};{y}}}")

        # Detect any obstacles
        ground, raised, objects = floor_obstacles(depth, intrinsics=INTRINSICS, mount=MOUNT, clearance_m=KART_CLEARANCE_M)
        print(f"\nDetected {len(objects)} obstacles")
        for obj in objects:
            print(
                f"Distance: {obj['distance_m']:.2f} m, "
                f"Azimuth: {obj['azimuth_deg']:.2f} degrees, "
                f"Width: {obj['width_m']:.2f} m"
            )

    if cv2.waitKey(1) == ord('q'): # This doesn't work currently, use ctrl + c
        break
        
# Close the camera
zed.close()