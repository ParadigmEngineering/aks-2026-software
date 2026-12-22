"""Benchmark ZED NEURAL depth and Grass/Lane YOLO on one NVIDIA GPU."""

import argparse
from pathlib import Path
from threading import Condition, Thread
from time import perf_counter

DEFAULT_WEIGHTS = (
    Path(__file__).resolve().parents[2]
    / "datasets/Grass-Lane_v1/runs/segment/train5/weights/best.pt"
)


class LatestFrameWorker(Thread):
    """Run inference on the newest frame while the main thread keeps grabbing."""

    def __init__(self, predict):
        super().__init__(daemon=True)
        self.predict = predict
        self.condition = Condition()
        self.frame = None
        self.closed = False
        self.error = None
        self.count = 0
        self.skipped = 0
        self.seconds = 0.0
        self.preview = None

    def submit(self, frame):
        with self.condition:
            if self.error:
                raise self.error
            if self.frame is not None:
                self.skipped += 1
            self.frame = frame
            self.condition.notify()

    def run(self):
        while True:
            with self.condition:
                self.condition.wait_for(lambda: self.closed or self.frame is not None)
                if self.closed:
                    return
                frame, self.frame = self.frame, None
            try:
                latency, preview = self.predict(frame)
            except Exception as error:
                with self.condition:
                    self.error = error
                return
            with self.condition:
                self.count += 1
                self.seconds += latency
                self.preview = preview

    def close(self):
        with self.condition:
            self.closed = True
            self.condition.notify()
        self.join()


def center_distance(depth_m):
    """Median distance in metres inside the central tenth of the frame, or None."""
    height, width = depth_m.shape[:2]
    patch = depth_m[int(height * 0.45):int(height * 0.55), int(width * 0.45):int(width * 0.55)]
    valid = patch[np.isfinite(patch) & (patch > 0)]
    return float(np.median(valid)) if valid.size else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("both", "depth", "yolo"), default="both")
    parser.add_argument("--gpu", type=int, default=0, help="CUDA device index")
    parser.add_argument("--seconds", type=float, default=30, help="Measurement duration")
    parser.add_argument("--weights", type=Path,
                        help="YOLO .pt or TensorRT .engine; default: best.engine if exported, else best.pt")
    parser.add_argument("--imgsz", type=int, nargs="+", default=[416],
                        help="YOLO input: one size, or height width (e.g. 384 640)")
    parser.add_argument("--resolution", choices=("VGA", "HD720", "HD1080"), default="HD1080")
    parser.add_argument("--camera-fps", type=int, default=30,
                        help="ZED 2 limits: VGA 100, HD720 60, HD1080 30")
    parser.add_argument("--depth-mode", choices=("NEURAL_LIGHT", "NEURAL", "NEURAL_PLUS"),
                        default="NEURAL")
    parser.add_argument("--depth-fps", type=float, default=15, help="Depth FPS cap in both mode")
    parser.add_argument("--headless", action="store_true", help="Disable the live preview")
    args = parser.parse_args()
    if len(args.imgsz) > 2 or any(v < 32 or v % 32 for v in args.imgsz):
        parser.error("--imgsz takes one or two positive multiples of 32")
    if not 0 < args.depth_fps <= 100:
        parser.error("--depth-fps must be between 0 and 100, excluding 0")
    if args.camera_fps > {"VGA": 100, "HD720": 60, "HD1080": 30}[args.resolution]:
        parser.error(f"ZED 2 cannot run {args.resolution} at {args.camera_fps} FPS")
    yolo_width = args.imgsz[-1]
    if args.gpu < 0 or not 0 < args.seconds < float("inf"):
        parser.error("--gpu must be nonnegative and --seconds must be positive and finite")
    use_depth = args.mode != "yolo"
    use_yolo = args.mode != "depth"
    if args.weights is None:
        engine = DEFAULT_WEIGHTS.with_suffix(".engine")
        args.weights = engine if engine.is_file() else DEFAULT_WEIGHTS
    if use_yolo and not args.weights.is_file():
        parser.error(f"YOLO weights not found: {args.weights}")

    global np
    import numpy as np
    import pyzed.sl as sl

    if use_yolo or not args.headless:
        import cv2

    if use_yolo:
        import torch
        from ultralytics import YOLO

        if args.gpu >= torch.cuda.device_count():
            parser.error(f"CUDA GPU {args.gpu} is unavailable in PyTorch")
        print(f"YOLO weights: {args.weights}", flush=True)
        model = YOLO(str(args.weights), task="segment")

        def predict(frame):
            started = perf_counter()
            results = model.predict(
                frame, device=args.gpu, imgsz=args.imgsz, conf=0.5, verbose=False
            )
            torch.cuda.synchronize(args.gpu)
            inference_seconds = perf_counter() - started
            preview = None if args.headless else results[0].plot()
            return inference_seconds, preview

    params = sl.InitParameters()
    params.camera_resolution = getattr(sl.RESOLUTION, args.resolution)
    params.camera_fps = args.camera_fps
    params.sdk_gpu_id = args.gpu
    params.depth_mode = getattr(sl.DEPTH_MODE, args.depth_mode) if use_depth else sl.DEPTH_MODE.NONE
    params.coordinate_units = sl.UNIT.METER
    camera = sl.Camera()
    status = camera.open(params)
    if status != sl.ERROR_CODE.SUCCESS:
        raise OSError(f"Cannot open ZED on GPU {args.gpu}: {status}")

    try:
        runtime = sl.RuntimeParameters()
        video_only = sl.RuntimeParameters()
        video_only.enable_depth = False
        runtime.enable_depth = use_depth
        left = sl.Mat()
        depth = sl.Mat()
        depth_view = sl.Mat()
        # The SDK downscales on the GPU, so less data is copied to the CPU.
        full = camera.get_camera_information().camera_configuration.resolution
        small = sl.Resolution(yolo_width, round(full.height * yolo_width / full.width))

        def grab(with_depth):
            status = camera.grab(runtime if with_depth else video_only)
            if status != sl.ERROR_CODE.SUCCESS:
                raise OSError(f"ZED grab failed: {status}")
            if with_depth:
                status = camera.retrieve_measure(depth, sl.MEASURE.DEPTH, sl.MEM.CPU, small)
                if status != sl.ERROR_CODE.SUCCESS:
                    raise OSError(f"ZED depth retrieval failed: {status}")
                if not args.headless:
                    status = camera.retrieve_image(depth_view, sl.VIEW.DEPTH)
                    if status != sl.ERROR_CODE.SUCCESS:
                        raise OSError(f"ZED depth preview retrieval failed: {status}")
            if use_yolo:
                status = camera.retrieve_image(left, sl.VIEW.LEFT, sl.MEM.CPU, small)
                if status != sl.ERROR_CODE.SUCCESS:
                    raise OSError(f"ZED left image retrieval failed: {status}")
                # cvtColor owns its output, so ZED can reuse its input buffer.
                return cv2.cvtColor(left.get_data(), cv2.COLOR_BGRA2BGR)

        print(f"Warming up {args.mode} on CUDA GPU {args.gpu}...", flush=True)
        for _ in range(10):
            frame = grab(use_depth)
            if use_yolo:
                predict(frame)

        print(f"Measuring for {args.seconds:g} s...", flush=True)
        frames = 0
        depth_frames = 0
        next_depth_at = 0.0
        distance = None
        if not args.headless:
            blank = np.zeros((270, 480, 3), dtype=np.uint8)
            depth_preview = blank
            cv2.namedWindow("ZED model benchmark", cv2.WINDOW_NORMAL)

        worker = LatestFrameWorker(predict) if use_yolo else None
        if worker:
            worker.start()
        started = perf_counter()
        try:
            while perf_counter() - started < args.seconds:
                now = perf_counter()
                with_depth = use_depth and (args.mode == "depth" or now >= next_depth_at)
                frame = grab(with_depth)
                frames += 1
                if worker:
                    worker.submit(frame)
                if with_depth:
                    depth_frames += 1
                    next_depth_at = max(next_depth_at + 1 / args.depth_fps, now)
                    distance = center_distance(depth.get_data())
                    if not args.headless:
                        view = cv2.resize(depth_view.get_data(), (480, 270))
                        if view.ndim == 2 or view.shape[2] == 1:
                            view = cv2.cvtColor(view, cv2.COLOR_GRAY2BGR)
                        elif view.shape[2] == 4:
                            view = cv2.cvtColor(view, cv2.COLOR_BGRA2BGR)
                        depth_preview = view

                if not args.headless:
                    yolo_preview = (blank if worker is None or worker.preview is None
                                    else cv2.resize(worker.preview, (480, 270)))
                    preview = (np.hstack((yolo_preview, depth_preview)) if args.mode == "both"
                               else yolo_preview if use_yolo else depth_preview)
                    preview = preview.copy()
                    elapsed = perf_counter() - started
                    if use_yolo:
                        cv2.putText(preview, f"YOLO {worker.count / elapsed:.1f} FPS",
                                    (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
                    if use_depth:
                        x = 492 if use_yolo else 12
                        label = "n/a" if distance is None else f"{distance:.2f} m"
                        cv2.putText(preview, f"Depth {depth_frames / elapsed:.1f} FPS, center {label}",
                                    (x, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 0), 2)
                    cv2.imshow("ZED model benchmark", preview)
                    if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                        break
        finally:
            if worker:
                worker.close()
        if worker and worker.error:
            raise worker.error
        elapsed = perf_counter() - started

        print(f"Measured wall time: {elapsed:.2f} s")
        print(f"ZED frames: {frames} ({frames / elapsed:.2f} FPS)")
        if use_depth:
            print(f"Depth maps: {depth_frames} ({depth_frames / elapsed:.2f} FPS)")
            print("Center distance: " + ("n/a" if distance is None else f"{distance:.2f} m"))
        if worker and worker.count:
            print(f"YOLO frames: {worker.count} ({worker.count / elapsed:.2f} FPS)")
            print(f"Mean YOLO latency: {1000 * worker.seconds / worker.count:.1f} ms")
            print(f"Frames skipped by YOLO: {worker.skipped}")
    finally:
        camera.close()
        if not args.headless:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
