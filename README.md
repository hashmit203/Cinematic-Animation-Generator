# AI-Powered Multi-Image to Cinematic Animation Generator

Turn a sequence of 2–5 images into a cinematic MP4. The app estimates depth for each image and applies independently configurable camera movement to create a lightweight 2.5D parallax animation, then joins the scenes with cuts or crossfades.

## Features

- Upload 2–5 JPG, PNG, or WEBP images, including images with different aspect ratios.
- Reorder scenes and choose a camera motion for each image.
- Adjust each scene's duration and its transition to the next scene.
- Export video at 480p, 720p, or 1080p.
- Add optional background audio and captions with adjustable size, placement, and display timing.
- Browse and delete recent exports.
- Switch between light and dark themes.

## Requirements

- Windows 10/11 (the instructions below use PowerShell)
- Python 3.10
- FFmpeg installed and available on `PATH`
- Internet access for downloading the MiDaS ONNX model

Video generation uses CPU-based ONNX Runtime by default. Higher output resolutions and longer scene durations take longer to render. Generated videos, uploads, and history are stored locally in `outputs/`, `uploads/`, and `history.db`.

## Setup on Windows

Open PowerShell in the project directory and run:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python download_models.py
```

Install FFmpeg separately and make sure `ffmpeg -version` works in PowerShell. Then start the app:

```powershell
python app.py
```

Open <http://127.0.0.1:5000/> in your browser.

If PowerShell blocks virtual-environment activation, run the interpreter directly instead:

```powershell
.\.venv\Scripts\python.exe .\download_models.py
.\.venv\Scripts\python.exe .\app.py
```

## Tests

With the virtual environment active:

```powershell
python -m pytest -q
```

## Project Structure

```text
app.py                 Flask routes and generation worker
config.py              Local paths and generation settings
core/depth.py          MiDaS ONNX depth estimation
core/renderer.py       Motion, scene timing, and transitions
core/video_writer.py   FFmpeg video encoding
db.py                  SQLite export history
static/                Browser JavaScript and styles
templates/             Flask HTML template
download_models.py     Downloads the MiDaS model
```

## Notes on Hosting

The built-in Flask server is intended for local development. The app currently has no user accounts, and uploads, exports, and history are local to the running machine. Do not expose it publicly without adding appropriate authentication and production deployment configuration. Free hosting providers may also have limited CPU/RAM, sleep when idle, or discard local files.

## Project Team

- Hashmit Pandey — Roll No. 2300379
- Harsewak Kaur — Roll No. 2300376
- Harsh Upadhvav — Roll No. 2300377
- Harshdeep Singh — Roll No. 2300378
