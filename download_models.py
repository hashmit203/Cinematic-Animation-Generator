import requests

import config

URL = "https://github.com/isl-org/MiDaS/releases/download/v2_1/model-small.onnx"


def download_model():
    r = requests.get(URL, stream=True, timeout=60)
    r.raise_for_status()
    with open(config.MODEL_PATH, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            if chunk:
                f.write(chunk)
    print("Model saved to", config.MODEL_PATH)


if __name__ == "__main__":
    download_model()
