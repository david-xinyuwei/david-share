# infer.py: inference, one frame in, ONNX Runtime computes the steering angle
import time

import numpy as np
import onnxruntime as ort

cpu = ["CPUExecutionProvider"]
sess = ort.InferenceSession("steer.onnx", providers=cpu)
for frame in ([0, 0, 1, 0], [0, 0.5, 0.5, 0], [1, 0, 0, 0]):
    x = np.array([frame], dtype=np.float32)
    y = sess.run(None, {"frame": x})[0].item()
    print("frame", frame, "-> steering", y, "degrees")

x = np.array([[0, 0.5, 0.5, 0]], dtype=np.float32)
t0 = time.perf_counter()
for _ in range(10000):
    sess.run(None, {"frame": x})
us = (time.perf_counter() - t0) / 10000 * 1e6
print(f"10000 frames in a row: {us:.1f} microseconds per frame on average")
