import os

import cv2
import numpy as np
import onnxruntime as ort

import config


class DepthEstimator:
    def __init__(self):
        if not os.path.exists(config.MODEL_PATH):
            raise FileNotFoundError(
                f"Depth model not found at {config.MODEL_PATH}. Run: python download_models.py"
            )

        opts = ort.SessionOptions()
        opts.intra_op_num_threads = 4
        self.sess = ort.InferenceSession(
            config.MODEL_PATH,
            opts,
            providers=["CPUExecutionProvider"],
        )
        self.inp = self.sess.get_inputs()[0].name
        self.mean = np.array([0.485, 0.456, 0.406], np.float32)
        self.std = np.array([0.229, 0.224, 0.225], np.float32)

    def estimate(self, bgr):
        h, w = bgr.shape[:2]
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB).astype(np.float32) / 255.0
        x = cv2.resize(rgb, (256, 256), interpolation=cv2.INTER_CUBIC)
        x = ((x - self.mean) / self.std).transpose(2, 0, 1)[None]
        d = self.sess.run(None, {self.inp: x})[0][0]
        d = cv2.resize(d, (w, h), interpolation=cv2.INTER_CUBIC)
        d = (d - d.min()) / (d.max() - d.min() + 1e-6)
        d = cv2.bilateralFilter(d.astype(np.float32), 9, 0.1, 15)
        d = cv2.GaussianBlur(d, (0, 0), 2)
        return d
