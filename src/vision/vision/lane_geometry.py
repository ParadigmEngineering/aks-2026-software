"""Track center and turn direction from a binary Lane mask."""
import numpy as np

TRACK_WIDTH_IN = 192
EDGE_MARGIN = 0.01       # an edge this close to the frame border is not visible
TURN_SHIFT = 0.16        # far/near center shift, as a fraction of frame width
MIN_ROWS = 10


def lane_from_mask(mask):
    """Return (turn, cross_track_error_in) or None.

    turn is -1 for a right turn ahead, 1 for a left turn, 0 for straight.
    A positive error means the track center is to the right of the camera.
    Holes left by obstacles are ignored: only the outer edges of a row count.
    """
    mask = np.asarray(mask) > 0
    height, width = mask.shape
    margin = max(1, int(width * EDGE_MARGIN))

    present = mask.any(axis=1)
    left = mask.argmax(axis=1)
    right = width - 1 - mask[:, ::-1].argmax(axis=1)
    # Near rows are often wider than the frame; their edges cannot be measured.
    usable = present & (left >= margin) & (right < width - margin) & (right > left)

    rows = np.flatnonzero(usable)
    if len(rows) < MIN_ROWS:
        return None
    centers = (left[rows] + right[rows]) / 2.0
    widths = right[rows] - left[rows] + 1

    band = max(MIN_ROWS, len(rows) // 4)
    near_center = float(np.median(centers[-band:]))
    near_width = float(np.median(widths[-band:]))
    far_center = float(np.median(centers[:band]))

    error = (near_center - (width - 1) / 2.0) / near_width * TRACK_WIDTH_IN
    shift = (far_center - near_center) / width
    turn = -1.0 if shift > TURN_SHIFT else 1.0 if shift < -TURN_SHIFT else 0.0
    return turn, error
