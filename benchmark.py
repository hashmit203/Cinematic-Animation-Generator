"""
Benchmark the project's real image-to-video pipeline.

Place this file in the project root (beside app.py and config.py), then run:
    python benchmark.py "path/to/image1.jpg" "path/to/image2.jpg"

The script imports the project's existing preprocessing, MiDaS estimator,
renderer, motion definitions, and FFmpeg writer. It does not modify them.
"""
import argparse
import csv
import statistics
import tempfile
import time
from pathlib import Path

import config
from app import load_resized
from core.depth import DepthEstimator
from core.motions import MOTIONS
from core.renderer import render_sequence


def timed_call(function, *args, **kwargs):
    start = time.perf_counter()
    result = function(*args, **kwargs)
    return result, time.perf_counter() - start


def main():
    parser = argparse.ArgumentParser(
        description="Measure preprocessing, MiDaS depth estimation, and video rendering."
    )
    parser.add_argument("images", nargs="+", help="2 to 5 JPG, JPEG, PNG, or WEBP image paths")
    parser.add_argument("--runs", type=int, default=3)
    parser.add_argument("--resolution", choices=("480p", "720p", "1080p"), default="720p")
    parser.add_argument("--fps", type=int, default=getattr(config, "FPS", 30))
    parser.add_argument("--scene-seconds", type=float, default=3.0)
    parser.add_argument("--intensity", type=float, default=1.0)
    parser.add_argument("--motion", choices=sorted(MOTIONS.keys()),
                        default=("dolly" if "dolly" in MOTIONS else sorted(MOTIONS.keys())[0]))
    parser.add_argument("--transition", choices=("cut", "crossfade"), default="crossfade")
    parser.add_argument("--transition-seconds", type=float, default=0.6)
    parser.add_argument("--csv", default="benchmark_results.csv")
    args = parser.parse_args()

    image_paths = [Path(p).expanduser().resolve() for p in args.images]
    if not 2 <= len(image_paths) <= 5:
        parser.error("Provide between 2 and 5 images.")
    if args.runs < 1 or args.fps < 1 or args.scene_seconds <= 0:
        parser.error("--runs and --fps must be positive; --scene-seconds must be greater than zero.")
    for path in image_paths:
        if not path.is_file():
            parser.error(f"Image file not found: {path}")
        if path.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
            parser.error(f"Unsupported image type: {path}")

    height = {"480p": 480, "720p": 720, "1080p": 1080}[args.resolution]
    width = int(height * 16 / 9)
    durations = [args.scene_seconds] * len(image_paths)
    transition_duration = max(0.2, min(1.0, args.transition_seconds)) if args.transition == "crossfade" else 0.0
    transitions = [{"type": args.transition, "duration": transition_duration} for _ in image_paths]
    motions = [args.motion] * len(image_paths)

    print("\n=== PROJECT PIPELINE BENCHMARK ===")
    print(f"Images: {len(image_paths)} | Output: {args.resolution} ({width}x{height}) at {args.fps} FPS")
    print(f"Motion: {args.motion} | Transition: {args.transition} | Runs: {args.runs}\n")

    model, model_load_seconds = timed_call(DepthEstimator)
    print(f"MiDaS model/session initialization: {model_load_seconds:.2f} seconds")
    print("Execution provider configured by this project: CPUExecutionProvider\n")

    rows = []
    with tempfile.TemporaryDirectory(prefix="cinematic_benchmark_") as temp_dir:
        temp_dir = Path(temp_dir)
        for run_number in range(1, args.runs + 1):
            print(f"Run {run_number}/{args.runs} ...")

            processed_images, preprocess_seconds = timed_call(
                lambda: [load_resized(str(path), width, height) for path in image_paths]
            )

            depth_maps = []
            depth_start = time.perf_counter()
            for image in processed_images:
                depth_maps.append(model.estimate(image))
            depth_seconds = time.perf_counter() - depth_start

            output_path = temp_dir / f"benchmark_run_{run_number}.mp4"
            _, render_seconds = timed_call(
                render_sequence,
                processed_images, depth_maps, motions, str(output_path),
                args.fps, args.scene_seconds * len(image_paths) -
                (transition_duration * (len(image_paths) - 1) if args.transition == "crossfade" else 0),
                args.intensity,
                progress=lambda _p: None,
                durations=durations,
                transitions=transitions,
            )

            total_seconds = preprocess_seconds + depth_seconds + render_seconds
            output_size_mb = output_path.stat().st_size / (1024 * 1024) if output_path.exists() else 0.0
            row = {
                "run": run_number,
                "preprocessing_seconds": preprocess_seconds,
                "midas_depth_seconds": depth_seconds,
                "animation_and_ffmpeg_render_seconds": render_seconds,
                "total_generation_seconds": total_seconds,
                "output_size_mb": output_size_mb,
            }
            rows.append(row)
            print(
                f"  Image preprocessing:          {preprocess_seconds:.2f} s\n"
                f"  MiDaS depth estimation:       {depth_seconds:.2f} s\n"
                f"  Animation + FFmpeg rendering: {render_seconds:.2f} s\n"
                f"  Total generation:             {total_seconds:.2f} s\n"
                f"  Output file size:             {output_size_mb:.2f} MB\n"
            )

    csv_path = Path(args.csv).expanduser().resolve()
    with csv_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print("=== AVERAGE PROCESSING TIME ===")
    for field, label in (
        ("preprocessing_seconds", "Image preprocessing"),
        ("midas_depth_seconds", "MiDaS depth estimation"),
        ("animation_and_ffmpeg_render_seconds", "Animation + FFmpeg rendering"),
        ("total_generation_seconds", "Total generation"),
    ):
        print(f"{label:34s}: {statistics.mean(row[field] for row in rows):.2f} seconds")

    print(f"\nDetailed results saved to: {csv_path}")
    print("Note: renderer timing includes both frame generation and FFmpeg encoding, because the renderer streams frames to FFmpeg and waits for it to finish.")
    print("Total generation excludes one-time model initialization, which is reported separately.")


if __name__ == "__main__":
    main()
