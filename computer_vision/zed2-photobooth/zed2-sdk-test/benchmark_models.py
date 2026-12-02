"""Benchmark ZED NEURAL depth and Grass/Lane YOLO on one NVIDIA GPU."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

DEFAULT_WEIGHTS = (
    Path(__file__).resolve().parents[2]
    / "datasets/Grass-Lane_v1/runs/segment/train5/weights/best.pt"
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("both", "depth", "yolo"), default="both")
    parser.add_argument("--gpu", type=int, default=0, help="CUDA device index")
    parser.add_argument("--seconds", type=float, default=30, help="Measurement duration")
    parser.add_argument("--weights", type=Path, default=DEFAULT_WEIGHTS)
    args = parser.parse_args()
    if args.gpu < 0 or not 0 < args.seconds < float("inf"):
        parser.error("--gpu must be nonnegative and --seconds must be positive and finite")
    use_depth = args.mode != "yolo"
    use_yolo = args.mode != "depth"
    if use_yolo and not args.weights.is_file():
        parser.error(f"YOLO weights not found: {args.weights}")

    import pyzed.sl as sl

    if use_yolo:
        import cv2
        import torch
        from ultralytics import YOLO

        if args.gpu >= torch.cuda.device_count():
            parser.error(f"CUDA GPU {args.gpu} is unavailable in PyTorch")
        model = YOLO(str(args.weights))

        def predict(frame):
            started = perf_counter()
            model.predict(frame, device=args.gpu, imgsz=640, conf=0.5, verbose=False)
            torch.cuda.synchronize(args.gpu)
            return perf_counter() - started

    params = sl.InitParameters()
    params.camera_resolution = sl.RESOLUTION.HD1080
    params.camera_fps = 30
    params.sdk_gpu_id = args.gpu
    params.depth_mode = sl.DEPTH_MODE.NEURAL if use_depth else sl.DEPTH_MODE.NONE
    camera = sl.Camera()
    status = camera.open(params)
    if status != sl.ERROR_CODE.SUCCESS:
        raise OSError(f"Cannot open ZED on GPU {args.gpu}: {status}")

    try:
        runtime = sl.RuntimeParameters()
        runtime.enable_depth = use_depth
        left = sl.Mat()
        depth = sl.Mat()

        def grab():
            status = camera.grab(runtime)
            if status != sl.ERROR_CODE.SUCCESS:
                raise OSError(f"ZED grab failed: {status}")
            if use_depth:
                status = camera.retrieve_image(depth, sl.VIEW.DEPTH)
                if status != sl.ERROR_CODE.SUCCESS:
                    raise OSError(f"ZED depth retrieval failed: {status}")
            if use_yolo:
                status = camera.retrieve_image(left, sl.VIEW.LEFT)
                if status != sl.ERROR_CODE.SUCCESS:
                    raise OSError(f"ZED left image retrieval failed: {status}")
                # cvtColor owns its output, so ZED can reuse its input buffer.
                return cv2.cvtColor(left.get_data(), cv2.COLOR_BGRA2BGR)

        with ThreadPoolExecutor(max_workers=1) as executor:
            print(f"Warming up {args.mode} on CUDA GPU {args.gpu}...", flush=True)
            for _ in range(10):
                frame = grab()
                if use_yolo:
                    executor.submit(predict, frame).result()

            print(f"Measuring for {args.seconds:g} s...", flush=True)
            frames = 0
            yolo_frames = 0
            skipped = 0
            yolo_seconds = 0.0
            pending = None

            started = perf_counter()
            while perf_counter() - started < args.seconds:
                frame = grab()
                frames += 1
                if use_yolo:
                    if pending is not None and not pending.done():
                        skipped += 1
                        continue
                    if pending is not None:
                        yolo_seconds += pending.result()
                        yolo_frames += 1
                    pending = executor.submit(predict, frame)

            if pending is not None:
                yolo_seconds += pending.result()
                yolo_frames += 1
            elapsed = perf_counter() - started

        print(f"Measured wall time: {elapsed:.2f} s")
        print(f"ZED frames: {frames} ({frames / elapsed:.2f} FPS)")
        if use_depth:
            print(f"Depth maps: {frames} ({frames / elapsed:.2f} FPS)")
        if yolo_frames:
            print(f"YOLO frames: {yolo_frames} ({yolo_frames / elapsed:.2f} FPS)")
            print(f"Mean YOLO latency: {1000 * yolo_seconds / yolo_frames:.1f} ms")
            print(f"Frames skipped by YOLO: {skipped}")
    finally:
        camera.close()


if __name__ == "__main__":
    main()
