"""Count the floating-point numbers in UniAD's released stage-1 checkpoint (weights_only load: no pickled code runs).

    python uniad_params.py uniad_base_track_map.pth
"""
import hashlib
import sys
from collections import OrderedDict

import torch

path = sys.argv[1]
h = hashlib.sha256()
with open(path, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
print(f"file {path.replace(chr(92), '/').rsplit('/', 1)[-1]}, sha256 {h.hexdigest()}")
print(f"torch {torch.__version__}")
ck = torch.load(path, map_location="cpu", weights_only=True)
print("top-level keys", sorted(ck.keys()) if isinstance(ck, dict) else type(ck).__name__)
sd = ck["state_dict"] if isinstance(ck, dict) and "state_dict" in ck else ck
total, fbytes, groups = 0, 0, OrderedDict()
for k, v in sd.items():
    if not torch.is_tensor(v) or not v.is_floating_point():
        continue
    total += v.numel()
    fbytes += v.numel() * v.element_size()
    top = k.split(".")[0]
    groups[top] = groups.get(top, 0) + v.numel()
print(f"floating-point numbers in state_dict: {total:,}, {fbytes / 1e9:.2f} GB")
for top, n in sorted(groups.items(), key=lambda x: -x[1]):
    print(f"  {top}: {n:,}")
print(f"at 16 bytes per number (FP32 weight 4 + gradient 4 + two AdamW states 8): {total * 16 / 1e9:.1f} GB")
frozen = groups.get("img_backbone", 0)
print(f"with img_backbone frozen (4 bytes for its numbers, 16 for the rest): {((total - frozen) * 16 + frozen * 4) / 1e9:.1f} GB")
