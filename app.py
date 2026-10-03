import os
import random
import re
import shutil
import subprocess
import threading
import uuid
import json

import cv2
from flask import Flask, jsonify, render_template, request, send_from_directory

import config
from core.depth import DepthEstimator
from core.motions import MOTIONS
from core.renderer import render_sequence
from db import add_history_entry, delete_history_entry, get_history, init_history_db

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.MAX_UPLOAD_MB * 1024 * 1024
jobs = {}
lock = threading.Lock()
depth_model = None

init_history_db(config.HISTORY_DB)


def get_depth():
    global depth_model
    if depth_model is None:
        depth_model = DepthEstimator()
    return depth_model


def load_resized(path, max_w, max_h):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError(f"Could not read image at {path}")

    h, w = img.shape[:2]
    canvas_w, canvas_h = max_w // 2 * 2, max_h // 2 * 2

    background_scale = max(canvas_w / w, canvas_h / h)
    background_w = max(canvas_w, int(round(w * background_scale)))
    background_h = max(canvas_h, int(round(h * background_scale)))
    background = cv2.resize(img, (background_w, background_h), interpolation=cv2.INTER_AREA if background_scale < 1 else cv2.INTER_LANCZOS4)
    crop_x = (background_w - canvas_w) // 2
    crop_y = (background_h - canvas_h) // 2
    background = background[crop_y:crop_y + canvas_h, crop_x:crop_x + canvas_w]
    sigma = max(canvas_w, canvas_h) * 0.035
    background = cv2.GaussianBlur(background, (0, 0), sigmaX=sigma)
    background = cv2.convertScaleAbs(background, alpha=0.55)

    foreground_scale = min(canvas_w / w, canvas_h / h)
    foreground_w = min(canvas_w, max(1, int(round(w * foreground_scale))))
    foreground_h = min(canvas_h, max(1, int(round(h * foreground_scale))))
    interpolation = cv2.INTER_AREA if foreground_scale < 1 else cv2.INTER_LANCZOS4
    foreground = cv2.resize(img, (foreground_w, foreground_h), interpolation=interpolation)
    x = (canvas_w - foreground_w) // 2
    y = (canvas_h - foreground_h) // 2
    background[y:y + foreground_h, x:x + foreground_w] = foreground
    return background


def resolve_font_path():
    candidates = [
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\ARIAL.TTF",
        r"C:\Windows\Fonts\calibri.ttf",
        r"C:\Windows\Fonts\Calibri.ttf",
    ]
    for candidate in candidates:
        if os.path.exists(candidate):
            return candidate.replace("\\", "/").replace(":/", "\\:/")
    return None


def apply_post_processing(video_path, caption=None, audio_path=None, caption_options=None, duration=5):
    if not caption and not audio_path:
        return video_path

    temp_path = video_path + ".tmp.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", video_path]
    filters = []
    if caption:
        safe_caption = (
            caption.replace("\\", "\\\\")
            .replace(":", "\\:")
            .replace("'", "\\'")
            .replace(",", "\\,")
            .replace("%", "\\%")
            .replace("[", "\\[")
            .replace("]", "\\]")
        )
        caption_options = caption_options or {}
        font_size = max(18, min(64, int(caption_options.get("size", 32))))
        placement = caption_options.get("placement", "bottom")
        y_position = {"top": "h*0.12", "center": "(h-text_h)/2", "bottom": "h*0.82"}.get(placement, "h*0.82")
        timing = caption_options.get("timing", "all")
        if timing == "opening":
            enable = f":enable='between(t,0,{min(3, duration):.3f})'"
        elif timing == "ending":
            enable = f":enable='between(t,{max(0, duration - 3):.3f},{duration:.3f})'"
        else:
            enable = ""
        font_path = resolve_font_path()
        if font_path:
            filter_expr = (
                f"drawtext=fontfile='{font_path}':text='{safe_caption}':fontcolor=white:fontsize={font_size}:"
                f"x=(w-text_w)/2:y={y_position}:shadowcolor=black@0.6:shadowx=2:shadowy=2{enable}"
            )
        else:
            filter_expr = (
                f"drawtext=text='{safe_caption}':fontcolor=white:fontsize={font_size}:"
                f"x=(w-text_w)/2:y={y_position}:shadowcolor=black@0.6:shadowx=2:shadowy=2{enable}"
            )
        filters.append(filter_expr)
    if audio_path and os.path.exists(audio_path):
        cmd.extend(["-i", audio_path])
    if filters:
        cmd.extend(["-vf", ",".join(filters)])
    cmd.extend(["-c:v", "libx264", "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-movflags", "+faststart"])
    if audio_path and os.path.exists(audio_path):
        cmd.extend(["-c:a", "aac", "-shortest"])
    cmd.append(temp_path)
    subprocess.run(cmd, check=True)
    os.replace(temp_path, video_path)
    return video_path


def worker(job_id, paths, opts, caption=None, audio_path=None, original_name=None):
    with lock:
        try:
            jobs[job_id].update(status="processing", progress=5)
            mh = {"480p": 480, "720p": 720, "1080p": 1080}.get(opts["res"], 720)
            images = [load_resized(path, int(mh * 16 / 9), mh) for path in paths]
            depths = [get_depth().estimate(img) for img in images]
            jobs[job_id].update(progress=20)
            out = os.path.join(config.OUTPUTS, f"{job_id}.mp4")
            render_sequence(
                images,
                depths,
                opts["motions"],
                out,
                config.FPS,
                opts["seconds"],
                opts["intensity"],
                progress=lambda p: jobs[job_id].update(progress=20 + int(p * 0.8)),
                durations=opts["durations"],
                transitions=opts["transitions"],
            )
            apply_post_processing(
                out,
                caption=caption,
                audio_path=audio_path,
                caption_options=opts["caption_options"],
                duration=opts["seconds"],
            )
            jobs[job_id].update(
                status="done",
                progress=100,
                video_url=f"/api/video/{job_id}",
            )
            add_history_entry(
                config.HISTORY_DB,
                {
                    "job_id": job_id,
                    "filename": original_name or ", ".join(os.path.basename(path) for path in paths),
                    "title": caption or "Generated video",
                    "motion": ", ".join(opts["motions"]),
                    "seconds": opts["seconds"],
                    "intensity": opts["intensity"],
                    "resolution": opts["res"],
                    "output_path": out,
                    "caption": caption or "",
                },
            )
        except Exception as exc:
            jobs[job_id].update(status="error", error=str(exc))


@app.route("/")
def index():
    return render_template("index.html", motions=list(MOTIONS))


@app.route("/api/generate", methods=["POST"])
def generate():
    files = [item for item in request.files.getlist("images") if item and item.filename]
    if not 2 <= len(files) <= 5:
        return jsonify(error="Choose 2 to 5 images"), 400
    if any(not item.filename.lower().endswith((".jpg", ".jpeg", ".png", ".webp")) for item in files):
        return jsonify(error="Upload JPG/PNG/WEBP images"), 400

    job_id = uuid.uuid4().hex[:10]
    paths = []
    for index, item in enumerate(files):
        ext = os.path.splitext(item.filename)[1].lower() or ".png"
        path = os.path.join(config.UPLOADS, f"{job_id}_{index}{ext}")
        item.save(path)
        paths.append(path)

    caption = request.form.get("caption", "").strip()
    audio_file = request.files.get("audio")
    audio_path = None
    if audio_file and audio_file.filename:
        audio_ext = os.path.splitext(audio_file.filename)[1].lower() or ".mp3"
        audio_path = os.path.join(config.UPLOADS, f"{job_id}_audio{audio_ext}")
        audio_file.save(audio_path)

    try:
        selected_motions = json.loads(request.form.get("motions", "[]"))
    except json.JSONDecodeError:
        selected_motions = []
    if not isinstance(selected_motions, list) or len(selected_motions) != len(files):
        selected_motions = random.sample(list(MOTIONS), len(files))
    else:
        selected_motions = [motion if isinstance(motion, str) and motion in MOTIONS else "dolly" for motion in selected_motions]

    def parse_json_list(field):
        try:
            value = json.loads(request.form.get(field, "[]"))
        except json.JSONDecodeError:
            return []
        return value if isinstance(value, list) else []

    selected_durations = parse_json_list("durations")
    if len(selected_durations) != len(files):
        selected_durations = [max(1.0, round(5 / len(files) * 2) / 2)] * len(files)
    durations = []
    for value in selected_durations:
        try:
            durations.append(max(1.0, min(8.0, float(value))))
        except (TypeError, ValueError):
            durations.append(2.0)

    selected_transitions = parse_json_list("transitions")
    if len(selected_transitions) != len(files):
        selected_transitions = [{"type": "crossfade", "duration": 0.6} for _ in files]
    transitions = []
    for value in selected_transitions:
        if not isinstance(value, dict) or value.get("type") not in ("cut", "crossfade"):
            transitions.append({"type": "crossfade", "duration": 0.6})
            continue
        if value["type"] == "cut":
            transitions.append({"type": "cut", "duration": 0.0})
            continue
        try:
            transition_duration = max(0.2, min(1.0, float(value.get("duration", 0.6))))
        except (TypeError, ValueError):
            transition_duration = 0.6
        transitions.append({"type": value["type"], "duration": transition_duration})

    total_seconds = round(
        sum(durations)
        - sum(
            min(transitions[index]["duration"], durations[index], durations[index + 1])
            for index in range(len(files) - 1)
            if transitions[index]["type"] == "crossfade"
        ),
        1,
    )
    try:
        caption_size = max(18, min(64, int(request.form.get("caption_size", 32))))
    except (TypeError, ValueError):
        caption_size = 32
    opts = dict(
        motions=selected_motions,
        seconds=total_seconds,
        durations=durations,
        transitions=transitions,
        intensity=max(0.3, min(2.0, float(request.form.get("intensity", 1)))),
        res=request.form.get("res", "720p"),
        caption_options={
            "size": caption_size,
            "placement": request.form.get("caption_placement", "bottom"),
            "timing": request.form.get("caption_timing", "all"),
        },
    )
    if opts["caption_options"]["placement"] not in ("top", "center", "bottom"):
        opts["caption_options"]["placement"] = "bottom"
    if opts["caption_options"]["timing"] not in ("all", "opening", "ending"):
        opts["caption_options"]["timing"] = "all"
    jobs[job_id] = {"status": "queued", "progress": 0, "video_url": None}
    threading.Thread(
        target=worker,
        args=(job_id, paths, opts, caption, audio_path, ", ".join(item.filename for item in files)),
        daemon=True,
    ).start()
    return jsonify(job_id=job_id)


@app.route("/api/history")
def history():
    return jsonify(get_history(config.HISTORY_DB))


@app.route("/api/history/<job_id>", methods=["DELETE"])
def delete_history(job_id):
    if not re.fullmatch(r"[a-f0-9]{10}", job_id):
        return jsonify(error="History item not found"), 404
    output_path = delete_history_entry(config.HISTORY_DB, job_id)
    if output_path is None:
        return jsonify(error="History item not found"), 404
    expected_video = os.path.abspath(os.path.join(config.OUTPUTS, f"{job_id}.mp4"))
    if output_path and os.path.abspath(output_path) == expected_video and os.path.isfile(expected_video):
        os.remove(expected_video)
    for filename in os.listdir(config.UPLOADS):
        if filename.startswith(f"{job_id}_"):
            upload_path = os.path.join(config.UPLOADS, filename)
            if os.path.isfile(upload_path):
                os.remove(upload_path)
    return jsonify(success=True)


@app.route("/api/status/<job_id>")
def status(job_id):
    return jsonify(jobs.get(job_id, {"status": "unknown"}))


@app.route("/api/video/<job_id>")
def video(job_id):
    return send_from_directory(config.OUTPUTS, f"{job_id}.mp4")


if __name__ == "__main__":
    app.run(debug=False, host="0.0.0.0", port=5000)
