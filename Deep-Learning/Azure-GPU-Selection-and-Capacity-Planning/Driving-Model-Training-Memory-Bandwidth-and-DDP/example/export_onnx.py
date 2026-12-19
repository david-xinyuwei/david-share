# export_onnx.py: export the training result steer.pt to an ONNX file
import onnx
import torch

model = torch.nn.Linear(4, 1, bias=False)
model.load_state_dict(torch.load("steer.pt"))  # load the 4 weights
model.eval()                                    # switch to inference mode
torch.onnx.export(model, (torch.zeros(1, 4),), "steer.onnx",
                  input_names=["frame"], output_names=["steer"])
graph = onnx.load("steer.onnx").graph
for node in graph.node:
    print("operator", node.op_type)
for t in graph.initializer:
    print("weights", onnx.numpy_helper.to_array(t).flatten().tolist())
