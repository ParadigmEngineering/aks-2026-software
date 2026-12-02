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
    parser.add_argument("--imgsz", type=int, default=416, help="YOLO inference size")
    parser.add_argument("--depth-fps", type=float, default=5, help="Depth FPS cap in both mode")
    parser.add_argument("--headless", action="store_true", help="Disable the live preview")
    args = parser.parse_args()
    if args.imgsz < 32 or args.imgsz % 32:
        parser.error("--imgsz must be a positive multiple of 32")
    if not 0 < args.depth_fps <= 30:
        parser.error("--depth-fps must be between 0 and 30, excluding 0")
    if args.gpu < 0 or not 0 < args.seconds < float("inf"):
        parser.error("--gpu must be nonnegative and --seconds must be positive and finite")
    use_depth = args.mode != "yolo"
    use_yolo = args.mode != "depth"
    if use_yolo and not args.weights.is_file():
        parser.error(f"YOLO weights not found: {args.weights}")

    import pyzed.sl as sl

    if use_yolo or not args.headless:
        import cv2
    if not args.headless:
        import numpy as np

    if use_yolo:
        import torch
        from ultralytics import YOLO

        if args.gpu >= torch.cuda.device_count():
            parser.error(f"CUDA GPU {args.gpu} is unavailable in PyTorch")
        model = YOLO(str(args.weights))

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
        video_only = sl.RuntimeParameters()
        video_only.enable_depth = False
        runtime.enable_depth = use_depth
        left = sl.Mat()
        depth = sl.Mat()

        def grab(with_depth):
            status = camera.grab(runtime if with_depth else video_only)
            if status != sl.ERROR_CODE.SUCCESS:
                raise OSError(f"ZED grab failed: {status}")
            if with_depth:
                status = camera.retrieve_image(depth, sl.VIEW.DEPTH)
                if status != sl.ERROR_CODE.SUCCESS:
                    raise OSError(f"ZED depth retrieval failed: {status}")
            if use_yolo:
                status = camera.retrieve_image(left, sl.VIEW.LEFT)
                if status != sl.ERROR_CODE.SUCCESS:
                    raise OSError(f"ZED left image retrieval failed: {status}")
                # cvtColor owns its output, so ZED can reuse its input buffer.
                image = left.get_data()
                size = (args.imgsz, max(1, round(image.shape[0] * args.imgsz / image.shape[1])))
                return cv2.cvtColor(cv2.resize(image, size, interpolation=cv2.INTER_AREA),
                                    cv2.COLOR_BGRA2BGR)

        with ThreadPoolExecutor(max_workers=1) as executor:
            print(f"Warming up {args.mode} on CUDA GPU {args.gpu}...", flush=True)
            for _ in range(10):
                frame = grab(use_depth)
                if use_yolo:
                    executor.submit(predict, frame).result()

            print(f"Measuring for {args.seconds:g} s...", flush=True)
            frames = 0
            yolo_frames = 0
            skipped = 0
            yolo_seconds = 0.0
            pending = None

            depth_frames = 0
            next_depth_at = 0.0
            if not args.headless:
                blank = np.zeros((270, 480, 3), dtype=np.uint8)
                depth_preview = blank
                yolo_preview = blank
                cv2.namedWindow("ZED model benchmark", cv2.WINDOW_NORMAL)

            started = perf_counter()
            while perf_counter() - started < args.seconds:
                now = perf_counter()
                with_depth = use_depth and (args.mode == "depth" or now >= next_depth_at)
                frame = grab(with_depth)
                frames += 1
                if with_depth:
                    depth_frames += 1
                    next_depth_at = now + 1 / args.depth_fps
                    if not args.headless:
                        view = cv2.resize(depth.get_data(), (480, 270))
                        if view.ndim == 2 or view.shape[2] == 1:
                            view = cv2.cvtColor(view, cv2.COLOR_GRAY2BGR)
                        elif view.shape[2] == 4:
                            view = cv2.cvtColor(view, cv2.COLOR_BGRA2BGR)
                        depth_preview = view

                if use_yolo:
                    if pending is not None and pending.done():
                        latency, view = pending.result()
                        yolo_seconds += latency
                        yolo_frames += 1
                        if not args.headless:
                            yolo_preview = cv2.resize(view, (480, 270))
                        pending = None
                    if pending is None:
                        pending = executor.submit(predict, frame)
                    else:
                        skipped += 1

                if not args.headless:
                    preview = (np.hstack((yolo_preview, depth_preview)) if args.mode == "both"
                               else yolo_preview if use_yolo else depth_preview)
                    preview = preview.copy()
                    elapsed = perf_counter() - started
                    if use_yolo:
                        cv2.putText(preview, f"YOLO {yolo_frames / elapsed:.1f} FPS",
                                    (12, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
                    if use_depth:
                        x = 492 if use_yolo else 12
                        cv2.putText(preview, f"Depth {depth_frames / elapsed:.1f} FPS",
                                    (x, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 0), 2)
                    cv2.imshow("ZED model benchmark", preview)
                    if cv2.waitKey(1) & 0xFF in (27, ord("q")):
                        break

            if pending is not None:
                latency, _ = pending.result()
                yolo_seconds += latency
                yolo_frames += 1
            elapsed = perf_counter() - started

        print(f"Measured wall time: {elapsed:.2f} s")
        print(f"ZED frames: {frames} ({frames / elapsed:.2f} FPS)")
        if use_depth:
            print(f"Depth maps: {depth_frames} ({depth_frames / elapsed:.2f} FPS)")
        if yolo_frames:
            print(f"YOLO frames: {yolo_frames} ({yolo_frames / elapsed:.2f} FPS)")
            print(f"Mean YOLO latency: {1000 * yolo_seconds / yolo_frames:.1f} ms")
            print(f"Frames skipped by YOLO: {skipped}")
    finally:
        camera.close()
        if not args.headless:
            cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
