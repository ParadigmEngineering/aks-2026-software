"""Separate raised obstacles from stereo points on the YOLO road surface."""
import cv2
import numpy as np


# Height of the occupied kart envelope, including a pitch/suspension margin.
# KART_CLEARANCE_M = .95


def floor_obstacles(depth, intrinsics, mount=None, clearance_m): # The 'lane' input will be added later
    height, width = depth.shape

    # if lane is None or not np.any(lane):
    #     return None, None, []
    # lane = cv2.resize(lane, (width, height), interpolation=cv2.INTER_NEAREST)

    # A raised object can occlude the lane. Fill the interior between the visible
    # road edges for candidate search, using only original lane pixels to fit.
    # footprint = cv2.morphologyEx(lane, cv2.MORPH_CLOSE, np.ones((25, 15), np.uint8))
    # present = footprint != 0
    # columns = np.arange(width)
    # left_edge = np.min(np.where(present, columns, width), axis=1)
    # right_edge = np.max(np.where(present, columns, -1), axis=1)
    left_edge = np.zeros(height, dtype=np.int32) # remove when lane is added
    right_edge = np.full(height, width - 1, dtype=np.int32) # remove when lane is added
    # corridor = (columns >= left_edge[:, None]) & (columns <= right_edge[:, None])
    # footprint = np.uint8(corridor)

    # Preserve the per-row road edges. Growing them laterally can admit
    # bridge supports or roadside structures.
    # support = footprint != 0
    support = np.ones(depth.shape, dtype=bool) # remove when lane is added
    # interior = cv2.erode(lane, np.ones((7, 7), np.uint8)) != 0

    fx, fy, cx, cy = intrinsics
    v, u = np.indices(depth.shape, dtype=np.float32)

    valid = np.isfinite(depth) & (depth > .55) & (depth < 40)
    cloud = np.stack(((u-cx)*depth/fx, (v-cy)*depth/fy, depth), axis=-1)
    samples = cloud[::8, ::8][(valid & (depth < 15))[::8, ::8]] # Add 'interior' to (valid & (depth < 15) once lane is added

    reference = None
    if mount is not None:
        pitch = np.radians(float(mount["pitch_down_deg"]))
        reference = np.array([0, np.cos(pitch), np.sin(pitch)]), float(mount["height_m"])

    fit = fit_floor(samples, reference)
    if fit is None:
        if reference is None:
            return None, None, []
        fit = reference

    normal, offset = fit
    vertical = offset - cloud @ normal
    ground = valid & support & (np.abs(vertical) < .10)
    candidates = valid & (vertical > .19) & (vertical <= clearance_m)

    yi, xi = np.nonzero(candidates)
    feet = cloud[yi, xi] + vertical[yi, xi, None] * normal
    facing = feet[:, 2] > .25
    yi, xi, feet = yi[facing], xi[facing], feet[facing]

    foot_x = np.rint(fx * feet[:, 0] / feet[:, 2] + cx).astype(np.int32)
    foot_y = np.rint(fy * feet[:, 1] / feet[:, 2] + cy).astype(np.int32)
    inside = (foot_x >= 0) & (foot_x < width) & (foot_y >= 0) & (foot_y < height)
    raised = np.zeros(depth.shape, dtype=np.uint8)

    road_margin_px = fx * .28 / feet[inside, 2]
    foot_rows = foot_y[inside]
    foot_cols = foot_x[inside]

    raised[yi[inside], xi[inside]] = (
        (foot_cols-left_edge[foot_rows] >= road_margin_px)
        & (right_edge[foot_rows]-foot_cols >= road_margin_px)
    )

    raised = cv2.morphologyEx(np.uint8(raised), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(raised)

    objects = []
    for index, (x, y, w, h, area) in enumerate(stats[1:], 1):
        if area < 15 or w > width*.65 or h > height*.7:
            continue

        points = cloud[y:y+h, x:x+w][labels[y:y+h, x:x+w] == index]
        low, high = np.percentile(points, (10, 90), axis=0)
        width_m = float(high[0] - low[0])
        height_low, height_high = np.percentile(offset - points @ normal, (10, 90))

        if (high[2]-low[2] > max(.65, low[2]*.13)
                or not .13 < width_m < 3.0 or height_high-height_low < .11):
            continue

        point = np.median(points, axis=0)
        objects.append({"bbox_px_xyxy": [int(x), int(y), int(x+w), int(y+h)],
                        "center_m_xyz": point.tolist(), "distance_m": float(point[2]),
                        "azimuth_deg": float(np.degrees(np.arctan2(point[0], point[2]))),
                        "width_m": width_m})

    return ground, raised != 0, objects


def fit_floor(samples, reference=None):
    if len(samples) < 32:
        return None

    rng = np.random.default_rng(31)
    triplets = samples[rng.integers(len(samples), size=(40, 3))]
    normals = np.cross(triplets[:, 1]-triplets[:, 0], triplets[:, 2]-triplets[:, 0])
    length = np.linalg.norm(normals, axis=1)

    normals = normals[length > 1e-5] / length[length > 1e-5, None]
    anchors = triplets[length > 1e-5, 0]

    normals *= np.where(normals[:, 1] < 0, -1, 1)[:, None]
    distances = np.einsum("ij,ij->i", normals, anchors)
    good = (normals[:, 1] > .9) & (distances > .15) & (distances < 1.5)

    if reference is not None:
        reference_normal, reference_height = reference
        good &= (normals @ reference_normal > np.cos(np.radians(12))) & (np.abs(distances-reference_height) < .22)

    if not good.any():
        return None

    normals, distances = normals[good], distances[good]
    inliers = (np.abs(samples @ normals.T - distances) < .075).sum(axis=0)
    best = int(np.argmax(inliers))

    if inliers[best] < max(30, len(samples)*.40):
        return None

    return normals[best], distances[best]
