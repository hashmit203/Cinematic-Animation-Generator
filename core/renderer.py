import cv2
import numpy as np

from core.motions import MOTIONS
from core.video_writer import FFmpegWriter

BASE_ZOOM = 1.12


def render_sequence(
    images,
    depths,
    motions,
    out_path,
    fps=30,
    seconds=5,
    intensity=1.0,
    vignette=True,
    progress=lambda p: None,
    durations=None,
    transitions=None,
):
    if not images or len(images) != len(depths) or any(img is None for img in images) or any(depth is None for depth in depths):
        raise ValueError("Matching images and depth maps are required for rendering.")
    if isinstance(motions, str):
        motions = [motions] * len(images)
    if len(motions) != len(images):
        raise ValueError("Each image must have exactly one motion.")

    h, w = images[0].shape[:2]
    if any(img.shape[:2] != (h, w) for img in images) or any(depth.shape[:2] != (h, w) for depth in depths):
        raise ValueError("All images and depth maps must have matching dimensions.")

    if transitions is None:
        transitions = [{"type": "crossfade", "duration": 0.4} for _ in images]
    if durations is None:
        default_overlap = 0.4 if len(images) > 1 else 0.0
        scene_duration = (seconds + default_overlap * (len(images) - 1)) / len(images)
        durations = [scene_duration] * len(images)
    if len(durations) != len(images) or any(duration <= 0 for duration in durations):
        raise ValueError("Each image must have a positive duration.")
    if len(transitions) != len(images):
        raise ValueError("Each image must have one outgoing transition setting.")

    motion_functions = [MOTIONS.get(motion, MOTIONS["dolly"]) for motion in motions]
    xs, ys = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    cx, cy = w / 2.0, h / 2.0
    max_shift = 0.035 * w * intensity
    image_count = len(images)
    overlaps = []
    starts = [0.0]
    for index in range(image_count - 1):
        transition = transitions[index]
        overlap = 0.0
        if transition.get("type") == "crossfade":
            overlap = min(float(transition.get("duration", 0.4)), durations[index], durations[index + 1])
        overlaps.append(overlap)
        starts.append(starts[-1] + durations[index] - overlap)
    overlaps.append(0.0)
    total_seconds = starts[-1] + durations[-1]
    n = max(1, int(np.ceil(fps * total_seconds)))
    vignette_map = None

    if vignette:
        radius = np.sqrt(((xs - cx) / cx) ** 2 + ((ys - cy) / cy) ** 2)
        vignette_map = np.clip(1.15 - 0.35 * radius ** 2, 0.6, 1.0)[..., None].astype(np.float32)

    def make_frame(index, t):
        scene_progress = (t - starts[index]) / durations[index]
        dx, dy, zoom = motion_functions[index](float(np.clip(scene_progress, 0.0, 1.0)))
        zoom *= BASE_ZOOM
        depth = depths[index]
        parallax = (depth - 0.5).astype(np.float32)
        local_zoom = 1 + (zoom - 1) * (0.7 + 0.6 * depth)
        map_x = (xs - cx) / local_zoom + cx - parallax * dx * max_shift
        map_y = (ys - cy) / local_zoom + cy - parallax * dy * max_shift
        frame = cv2.remap(images[index], map_x, map_y, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        if vignette_map is not None:
            frame = np.clip(frame * vignette_map, 0, 255).astype(np.uint8)
        return frame

    writer = FFmpegWriter(out_path, w, h, fps)
    try:
        for i in range(n):
            t = i / fps
            transition_index = next(
                (
                    index
                    for index, overlap in enumerate(overlaps[:-1])
                    if overlap > 0 and starts[index + 1] <= t < starts[index + 1] + overlap
                ),
                None,
            )
            if transition_index is not None:
                blend = (t - starts[transition_index + 1]) / overlaps[transition_index]
                frame = cv2.addWeighted(
                    make_frame(transition_index, t),
                    1.0 - blend,
                    make_frame(transition_index + 1, t),
                    blend,
                    0,
                )
            else:
                index = max(position for position, start in enumerate(starts) if start <= t)
                frame = make_frame(index, t)
            writer.write(frame)
            if i % 5 == 0:
                progress(int(100 * i / n))
    finally:
        writer.close()
    progress(100)


def render(img, depth, motion, out_path, fps=30, seconds=5, intensity=1.0, vignette=True, progress=lambda p: None):
    return render_sequence([img], [depth], motion, out_path, fps, seconds, intensity, vignette, progress)
