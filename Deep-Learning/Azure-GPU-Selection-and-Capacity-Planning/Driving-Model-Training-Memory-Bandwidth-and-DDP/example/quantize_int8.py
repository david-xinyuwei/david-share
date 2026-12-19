# quantize_int8.py: store the weights as 8-bit integers (INT8) and see how far the answers move
import numpy as np
import onnx
import onnxruntime as ort
from onnxruntime.quantization import QuantType, quantize_dynamic

src, dst = "steer.onnx", "steer_int8.onnx"
quantize_dynamic(src, dst, weight_type=QuantType.QInt8)
graph = onnx.load(dst).graph
print("operators", [n.op_type for n in graph.node])
for t in graph.initializer:
    print(t.name, onnx.numpy_helper.to_array(t).flatten().tolist())
cpu = ["CPUExecutionProvider"]
sess = ort.InferenceSession(dst, providers=cpu)
for frame in ([0, 0, 1, 0], [0, 0.5, 0.5, 0], [1, 0, 0, 0]):
    x = np.array([frame], dtype=np.float32)
    y = sess.run(None, {"frame": x})[0].item()
    print("INT8: frame", frame, "-> steering", round(y, 4), "degrees")
