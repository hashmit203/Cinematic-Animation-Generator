import io
import json
import os
import tempfile

import cv2
import numpy as np

from core.motions import MOTIONS, ease


def test_ease_is_valid():
    assert np.isclose(ease(0.0), 0.0)
    assert np.isclose(ease(0.5), 0.5)
    assert np.isclose(ease(1.0), 1.0)


def test_motions_return_3d_vectors():
    for name, fn in MOTIONS.items():
        sample = fn(0.25)
        assert len(sample) == 3, f"{name} should return dx, dy, zoom tuple"
        assert all(np.isfinite(value) for value in sample), f"{name} contains non-finite values"


def test_load_resized_normalizes_different_aspect_ratios():
    from app import load_resized

    with tempfile.TemporaryDirectory() as tmpdir:
        dimensions = [(80, 40), (40, 80), (50, 50)]
        outputs = []
        for index, (width, height) in enumerate(dimensions):
            path = os.path.join(tmpdir, f"image_{index}.png")
            cv2.imwrite(path, np.full((height, width, 3), 128, dtype=np.uint8))
            outputs.append(load_resized(path, 64, 36))

    assert [image.shape for image in outputs] == [(36, 64, 3)] * 3


def test_render_sequence_crossfades_and_preserves_duration(monkeypatch):
    import core.renderer as renderer

    class FrameCollector:
        instance = None

        def __init__(self, path, width, height, fps):
            self.frames = []
            self.closed = False
            FrameCollector.instance = self

        def write(self, frame):
            self.frames.append(frame.copy())

        def close(self):
            self.closed = True

    monkeypatch.setattr(renderer, "FFmpegWriter", FrameCollector)
    used_motions = set()

    def tracked_motion(name):
        def motion_fn(t):
            used_motions.add(name)
            return 0, 0, 1

        return motion_fn

    monkeypatch.setitem(renderer.MOTIONS, "test_first", tracked_motion("test_first"))
    monkeypatch.setitem(renderer.MOTIONS, "test_second", tracked_motion("test_second"))
    images = [
        np.full((8, 8, 3), (0, 0, 255), dtype=np.uint8),
        np.full((8, 8, 3), (255, 0, 0), dtype=np.uint8),
    ]
    depths = [np.full((8, 8), 0.5, dtype=np.float32) for _ in images]

    renderer.render_sequence(images, depths, ["test_first", "test_second"], "unused.mp4", fps=10, seconds=3, vignette=False)

    frames = FrameCollector.instance.frames
    transition_frame = frames[14][4, 4]
    assert len(frames) == 30
    assert FrameCollector.instance.closed
    assert transition_frame[0] > 0
    assert transition_frame[2] > 0
    assert used_motions == {"test_first", "test_second"}


def test_render_sequence_uses_scene_durations_and_cut_transition(monkeypatch):
    import core.renderer as renderer

    class FrameCollector:
        instance = None

        def __init__(self, path, width, height, fps):
            self.frames = []
            FrameCollector.instance = self

        def write(self, frame):
            self.frames.append(frame.copy())

        def close(self):
            pass

    monkeypatch.setattr(renderer, "FFmpegWriter", FrameCollector)
    images = [
        np.full((8, 8, 3), (0, 0, 255), dtype=np.uint8),
        np.full((8, 8, 3), (255, 0, 0), dtype=np.uint8),
    ]
    depths = [np.full((8, 8), 0.5, dtype=np.float32) for _ in images]

    renderer.render_sequence(
        images,
        depths,
        ["dolly", "dolly"],
        "unused.mp4",
        fps=10,
        seconds=3,
        vignette=False,
        durations=[1, 2],
        transitions=[{"type": "cut", "duration": 0}, {"type": "cut", "duration": 0}],
    )

    frames = FrameCollector.instance.frames
    assert len(frames) == 30
    assert frames[9][0, 0, 2] == 255
    assert frames[10][0, 0, 0] == 255


def test_caption_options_build_size_position_and_timing_filter(monkeypatch, tmp_path):
    import app as app_module

    video_path = tmp_path / "clip.mp4"
    video_path.write_bytes(b"video")
    captured = {}

    def fake_run(command, check):
        captured["command"] = command
        (tmp_path / "clip.mp4.tmp.mp4").write_bytes(b"processed")

    monkeypatch.setattr(app_module.subprocess, "run", fake_run)
    monkeypatch.setattr(app_module, "resolve_font_path", lambda: None)
    app_module.apply_post_processing(
        str(video_path),
        caption="A caption",
        caption_options={"size": 42, "placement": "top", "timing": "ending"},
        duration=8,
    )

    filter_arg = captured["command"][captured["command"].index("-vf") + 1]
    assert "fontsize=42" in filter_arg
    assert "y=h*0.12" in filter_arg
    assert "enable='between(t,5.000,8.000)'" in filter_arg


def test_generate_api_passes_ordered_scene_and_caption_settings(monkeypatch, tmp_path):
    import app as app_module
    import config

    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    uploads.mkdir()
    outputs.mkdir()
    monkeypatch.setattr(config, "UPLOADS", str(uploads))
    monkeypatch.setattr(config, "OUTPUTS", str(outputs))
    monkeypatch.setattr(config, "HISTORY_DB", str(tmp_path / "history.db"))
    captured = {}

    class ImmediateThread:
        def __init__(self, target, args, daemon):
            captured["target"] = target
            captured["args"] = args

        def start(self):
            pass

    monkeypatch.setattr(app_module.threading, "Thread", ImmediateThread)
    response = app_module.app.test_client().post(
        "/api/generate",
        data={
            "images": [
                (io.BytesIO(b"first"), "first.jpg"),
                (io.BytesIO(b"second"), "second.png"),
                (io.BytesIO(b"third"), "third.webp"),
                (io.BytesIO(b"fourth"), "fourth.jpg"),
                (io.BytesIO(b"fifth"), "fifth.png"),
            ],
            "motions": json.dumps(["zoom_in", "pan_left", "orbit", "dolly", "tilt_up"]),
            "durations": json.dumps([2, 4, 1, 1, 1]),
            "transitions": json.dumps([
                {"type": "crossfade", "duration": 0.6},
                {"type": "cut", "duration": 0},
                {"type": "cut", "duration": 0},
                {"type": "cut", "duration": 0},
                {"type": "cut", "duration": 0},
            ]),
            "caption": "A title",
            "caption_size": "42",
            "caption_placement": "top",
            "caption_timing": "ending",
        },
        content_type="multipart/form-data",
    )

    assert response.status_code == 200
    _, paths, options, caption, audio_path, original_names = captured["args"]
    assert [os.path.basename(path).split("_")[-1] for path in paths] == ["0.jpg", "1.png", "2.webp", "3.jpg", "4.png"]
    assert [open(path, "rb").read() for path in paths] == [b"first", b"second", b"third", b"fourth", b"fifth"]
    assert options["motions"] == ["zoom_in", "pan_left", "orbit", "dolly", "tilt_up"]
    assert options["durations"] == [2.0, 4.0, 1.0, 1.0, 1.0]
    assert options["transitions"] == [
        {"type": "crossfade", "duration": 0.6},
        {"type": "cut", "duration": 0.0},
        {"type": "cut", "duration": 0.0},
        {"type": "cut", "duration": 0.0},
        {"type": "cut", "duration": 0.0},
    ]
    assert options["seconds"] == 8.4
    assert options["caption_options"] == {"size": 42, "placement": "top", "timing": "ending"}
    assert caption == "A title"
    assert audio_path is None
    assert original_names == "first.jpg, second.png, third.webp, fourth.jpg, fifth.png"


def test_history_store_round_trip():
    from db import add_history_entry, delete_history_entry, get_history

    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "history.db")
        item = {
            "job_id": "abc123",
            "filename": "demo.png",
            "title": "Demo",
            "motion": "dolly",
            "seconds": 5,
            "intensity": 1.0,
            "resolution": "720p",
            "output_path": "/tmp/demo.mp4",
        }
        add_history_entry(db_path, item)
        rows = get_history(db_path)
        assert len(rows) == 1
        assert rows[0]["job_id"] == "abc123"
        assert rows[0]["filename"] == "demo.png"
        assert delete_history_entry(db_path, "abc123") == "/tmp/demo.mp4"
        assert get_history(db_path) == []


def test_delete_history_api_removes_generated_files(monkeypatch, tmp_path):
    import config
    from app import app
    from db import add_history_entry, get_history

    job_id = "a1b2c3d4e5"
    uploads = tmp_path / "uploads"
    outputs = tmp_path / "outputs"
    uploads.mkdir()
    outputs.mkdir()
    video_path = outputs / f"{job_id}.mp4"
    upload_path = uploads / f"{job_id}_0.png"
    video_path.write_bytes(b"video")
    upload_path.write_bytes(b"image")
    db_path = str(tmp_path / "history.db")
    monkeypatch.setattr(config, "UPLOADS", str(uploads))
    monkeypatch.setattr(config, "OUTPUTS", str(outputs))
    monkeypatch.setattr(config, "HISTORY_DB", db_path)
    add_history_entry(db_path, {"job_id": job_id, "filename": "one.png", "output_path": str(video_path)})

    response = app.test_client().delete(f"/api/history/{job_id}")

    assert response.status_code == 200
    assert not video_path.exists()
    assert not upload_path.exists()
    assert get_history(db_path) == []
