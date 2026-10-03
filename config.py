import os

BASE = os.path.dirname(os.path.abspath(__file__))
UPLOADS = os.path.join(BASE, "uploads")
OUTPUTS = os.path.join(BASE, "outputs")
MODEL_PATH = os.path.join(BASE, "models", "model-small.onnx")
HISTORY_DB = os.path.join(BASE, "history.db")
MAX_W, MAX_H = 1280, 720
FPS = 30
MAX_UPLOAD_MB = 30

for d in (UPLOADS, OUTPUTS, os.path.dirname(MODEL_PATH)):
    os.makedirs(d, exist_ok=True)
