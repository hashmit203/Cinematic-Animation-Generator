# AI-Powered Multi-Image to Cinematic Animation Generator

## Overview

This Flask application converts 2–5 user-provided images into a cinematic MP4 using lightweight monocular depth estimation and 2.5D parallax-style camera motion. The application supports per-image motion and duration, scene transitions, captions, optional background audio, multiple output resolutions, and local export history.

The project demonstrates an end-to-end machine-learning application: image upload and preprocessing, ONNX model inference, frame generation, FFmpeg encoding, background job progress, and SQLite-backed export management.

## Features

- Upload and reorder 2–5 JPG, PNG, or WEBP images.
- Choose a camera motion and duration for each scene.
- Add cut or crossfade transitions between scenes.
- Export at 480p, 720p, or 1080p.
- Add optional background audio and adjustable captions.
- Browse, download, and delete recent exports.
- Use light or dark interface themes.

## Architecture

```text
Browser UI
    |
    v
Flask API (app.py)
    |
    +--> OpenCV image normalization
    +--> MiDaS ONNX depth estimation (core/depth.py)
    +--> Motion and transition renderer (core/renderer.py)
    +--> FFmpeg H.264 encoding (core/video_writer.py)
    |
    +--> Local files: uploads/, outputs/
    +--> SQLite history: history.db
```

Generation runs in a background thread. Uploaded images are resized to the selected aspect ratio, depth maps are estimated with CPU-based ONNX Runtime, and the renderer applies depth-aware camera motion to stream frames to FFmpeg.

## Technology Stack

- **Backend:** Python 3.10, Flask
- **Machine learning:** ONNX Runtime with the MiDaS small ONNX model
- **Image processing:** OpenCV, NumPy, Pillow
- **Video processing:** FFmpeg and H.264 encoding
- **Storage:** SQLite
- **Frontend:** HTML, CSS, and JavaScript
- **Testing:** pytest

Python dependencies are pinned in `requirements.txt`. FFmpeg is an external system dependency and the MiDaS model is downloaded before first use.

## Installation

### Requirements

- Windows 10 or 11
- Python 3.10
- FFmpeg available on `PATH`
- Internet access for downloading the MiDaS model

### Windows Setup

Open PowerShell in the project directory:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python download_models.py
python app.py
```

Verify FFmpeg separately before starting generation:

```powershell
ffmpeg -version
```

Open <http://127.0.0.1:5000/> in a browser.

If PowerShell activation is blocked, the virtual environment executables can be called directly:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe download_models.py
.\.venv\Scripts\python.exe app.py
```

## Testing

Run the test suite from the project root with the virtual environment active:

```powershell
python -m pytest -q
```

The tests cover easing and motion output, image aspect-ratio normalization, renderer duration and transition behavior, caption filter options, generation API settings, SQLite history operations, file deletion, and oversized-upload handling.

## Benchmarking

`benchmark.py` measures preprocessing, depth estimation, and rendering times using the project pipeline. It requires 2–5 valid image paths:

```powershell
python benchmark.py "path\to\image1.jpg" "path\to\image2.jpg"
```

Use `--help` to see options for resolution, FPS, scene duration, motion, transitions, run count, and CSV output. Benchmark figures are hardware-dependent and are not stored as representative project claims.

## Project Structure

```text
app.py                 Flask routes and generation worker
benchmark.py           Local pipeline timing utility
config.py              Paths and generation settings
core/depth.py          MiDaS ONNX depth estimation
core/motions.py        Camera motion definitions
core/renderer.py       Parallax rendering, timing, and transitions
core/video_writer.py   FFmpeg frame encoding
db.py                  SQLite export-history operations
download_models.py     MiDaS model downloader
requirements.txt       Pinned Python dependencies
static/app.js          Browser upload and generation logic
static/style.css       Interface styles
templates/index.html   Main application page
tests/test_pipeline.py Automated tests
```

## Limitations

- The depth effect is synthesized from a single-image model and is not reconstructed 3D geometry.
- Video generation uses CPU execution and can be slow at higher resolutions or with longer scene durations.
- The built-in Flask server is intended for local development, not production hosting.
- The application has no authentication or multi-user isolation.
- Uploads and generated files are stored in local directories with SQLite-backed history.
- A total upload of up to 30 MB is accepted; image upload count is limited to 2–5.
- Public deployment requires suitable infrastructure, authentication, persistent storage, and production configuration.

## Project Team

- Hashmit Pandey — Roll No. 2300379
- Harsewak Kaur — Roll No. 2300376
- Harsh Upadhyay — Roll No. 2300377
- Harshdeep Singh — Roll No. 2300378
