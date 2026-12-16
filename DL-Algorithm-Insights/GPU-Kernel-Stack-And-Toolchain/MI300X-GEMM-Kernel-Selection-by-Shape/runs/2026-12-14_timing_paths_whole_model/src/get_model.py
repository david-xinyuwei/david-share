"""Download Qwen/Qwen3-1.7B-FP8 at a fixed revision into /work/models and check it against the hashes read on FY27.

config.json (block FP8, weight_block_size [128, 128]): hidden 2048, 16 query heads, 8 KV heads, head_dim 128, intermediate 6144,
so one layer's GEMMs are QKV 4096 x 2048, O 2048 x 2048, gate+up 12288 x 2048, down 2048 x 6144.
"""
import hashlib
import time

from huggingface_hub import snapshot_download

REPO, REV = "Qwen/Qwen3-1.7B-FP8", "1641e6c1b620b7ed7e8711b443990429a23b1b99"
DST = "/work/models/Qwen3-1.7B-FP8"
EXPECT = {
    "config.json": "f86b30c4464097ae0c58ad1ec45f92a92a16cce8364d6e48725ba9cfb6c924e7",
    "model.safetensors": "8a9a9202762899cfa7c69a59a4d950ba38b3779323b93085dd1971fdf1d2b85a",
}


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 24), b""):
            h.update(block)
    return h.hexdigest()


t0 = time.time()
snapshot_download(REPO, revision=REV, local_dir=DST)
print(f"downloaded {REPO}@{REV} in {time.time() - t0:.1f}s")
bad = 0
for name, want in EXPECT.items():
    got = sha256(f"{DST}/{name}")
    print(f"{got}  {name}  {'OK' if got == want else 'MISMATCH'}")
    bad += got != want
print("MODEL_OK" if not bad else "MODEL_HASH_MISMATCH")
raise SystemExit(1 if bad else 0)
