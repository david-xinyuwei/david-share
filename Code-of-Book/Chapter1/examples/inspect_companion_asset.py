#!/usr/bin/env python3
"""Inspect the Chapter 1 companion video file (Git LFS pointer or pulled MP4) offline.

Standard-library only. Reports whether the file on disk is still the 132-byte Git LFS
pointer or the pulled 1,583,080-byte MP4 video, and verifies its size and SHA-256 digest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

DEFAULT_ASSET_NAME = "GPT-4V视频.mp4"
EXPECTED_LFS_SPEC = "https://git-lfs.github.com/spec/v1"
EXPECTED_VIDEO_OID = "ba9d72d5edefd260631e3f6f08150413f108d686301915bc92563e5be44c30a2"
EXPECTED_VIDEO_BYTES = 1583080
EXPECTED_POINTER_BYTES = 132
EXPECTED_POINTER_SHA256 = "172f9f4e7f5574b9592dbe7e988269493887414442015a11d5606d83af2dfad7"

_LFS_PREFIX = b"version https://git-lfs.github.com/"
_OID_RE = re.compile(r"^sha256:([0-9a-f]{64})$")
_MAX_POINTER_BYTES = 1024


def sha256_file(path: Path) -> str:
    """Return the lowercase hex SHA-256 digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def has_mp4_header(head: bytes) -> bool:
    """Return True when the first bytes contain an ISO Base Media 'ftyp' box."""
    return len(head) >= 8 and head[4:8] == b"ftyp"


def parse_lfs_pointer(raw: bytes) -> dict[str, object] | None:
    """Parse a Git LFS v1 pointer payload.

    Returns None when the bytes do not start with a Git LFS pointer header.
    Raises ValueError when the header is present but required fields are invalid.
    """
    if not raw.startswith(_LFS_PREFIX):
        return None
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError("ERROR: invalid Git LFS pointer (not valid UTF-8)") from exc

    fields: dict[str, str] = {}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if " " not in stripped:
            raise ValueError(f"ERROR: invalid Git LFS pointer line: {stripped!r}")
        key, value = stripped.split(" ", 1)
        fields[key] = value.strip()

    spec_version = fields.get("version")
    oid_raw = fields.get("oid", "")
    size_raw = fields.get("size", "")

    if spec_version != EXPECTED_LFS_SPEC:
        raise ValueError(f"ERROR: invalid Git LFS pointer version: {spec_version!r}")
    oid_match = _OID_RE.match(oid_raw)
    if not oid_match:
        raise ValueError(f"ERROR: invalid Git LFS pointer oid: {oid_raw!r}")
    if not size_raw.isdigit() or int(size_raw) <= 0:
        raise ValueError(f"ERROR: invalid Git LFS pointer size: {size_raw!r}")

    return {
        "spec_version": spec_version,
        "target_sha256": oid_match.group(1),
        "target_bytes": int(size_raw),
    }


def inspect_asset(
    path: Path,
    expected_oid: str = EXPECTED_VIDEO_OID,
    expected_size: int = EXPECTED_VIDEO_BYTES,
) -> dict[str, object]:
    """Inspect a companion video path and return structured metadata."""
    if not path.is_file():
        raise FileNotFoundError(f"ERROR: file not found: {path}")

    disk_bytes = path.stat().st_size
    disk_sha256 = sha256_file(path)

    if disk_bytes <= _MAX_POINTER_BYTES:
        raw = path.read_bytes()
        pointer = parse_lfs_pointer(raw)
        if pointer is not None:
            target_bytes = int(pointer["target_bytes"])
            target_sha256 = str(pointer["target_sha256"])
            matches = target_sha256 == expected_oid and target_bytes == expected_size
            return {
                "file": path.name,
                "status": "lfs_pointer",
                "disk_bytes": disk_bytes,
                "disk_sha256": disk_sha256,
                "spec_version": pointer["spec_version"],
                "target_bytes": target_bytes,
                "target_megabytes": round(target_bytes / 1_000_000, 1),
                "target_sha256": target_sha256,
                "matches_expected": matches,
                "has_mp4_ftyp": False,
                "mismatch_reason": "" if matches else "pointer metadata differs from expected chapter record",
            }

    with path.open("rb") as handle:
        head = handle.read(16)
    mp4_ok = has_mp4_header(head)

    reasons: list[str] = []
    if disk_bytes != expected_size:
        reasons.append(f"size mismatch (got {disk_bytes} bytes, expected {expected_size} bytes)")
    if disk_sha256 != expected_oid:
        reasons.append(f"SHA-256 mismatch (got {disk_sha256}, expected {expected_oid})")

    return {
        "file": path.name,
        "status": "hydrated" if not reasons else "mismatch",
        "disk_bytes": disk_bytes,
        "disk_sha256": disk_sha256,
        "spec_version": None,
        "target_bytes": expected_size,
        "target_megabytes": round(expected_size / 1_000_000, 1),
        "target_sha256": expected_oid,
        "matches_expected": not reasons,
        "has_mp4_ftyp": mp4_ok,
        "mismatch_reason": "; ".join(reasons),
    }


def format_report(info: dict[str, object]) -> str:
    """Format an inspection result into plain key-value lines."""
    lines = [
        f"File: {info['file']}",
        f"Status: {info['status']}",
        f"Disk size: {info['disk_bytes']:,} bytes",
        f"Disk SHA-256: {info['disk_sha256']}",
    ]
    if info["status"] == "lfs_pointer":
        lines.extend(
            [
                f"LFS spec: {info['spec_version']}",
                f"Target size: {info['target_bytes']:,} bytes ({info['target_megabytes']} MB)",
                f"Target SHA-256: {info['target_sha256']}",
                f"Metadata matches chapter record: {'yes' if info['matches_expected'] else 'no'}",
                'Next step: run `git lfs pull --include "Code-of-Book/Chapter1/**"` from the repository root.',
            ]
        )
    else:
        lines.extend(
            [
                f"Expected size: {info['target_bytes']:,} bytes ({info['target_megabytes']} MB)",
                f"Expected SHA-256: {info['target_sha256']}",
                f"MP4 ftyp header: {'yes' if info['has_mp4_ftyp'] else 'no'}",
                f"Matches chapter record: {'yes' if info['matches_expected'] else 'no'}",
            ]
        )
        if info["mismatch_reason"]:
            lines.append(f"Mismatch: {info['mismatch_reason']}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    chapter_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Inspect the Chapter 1 GPT-4V companion video or Git LFS pointer.")
    parser.add_argument(
        "path",
        nargs="?",
        default=str(chapter_root / DEFAULT_ASSET_NAME),
        help="Path to GPT-4V视频.mp4 (default: Chapter1/GPT-4V视频.mp4).",
    )
    parser.add_argument("--expected-oid", default=EXPECTED_VIDEO_OID, help="Expected SHA-256 hex digest of the video.")
    parser.add_argument("--expected-size", type=int, default=EXPECTED_VIDEO_BYTES, help="Expected byte size of the video.")
    parser.add_argument("--json", action="store_true", help="Print the inspection result as JSON.")
    parser.add_argument(
        "--require-hydrated",
        action="store_true",
        help="Exit non-zero if the file is still a Git LFS pointer instead of the pulled video.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    args = build_parser().parse_args(argv)
    try:
        info = inspect_asset(Path(args.path), expected_oid=args.expected_oid, expected_size=args.expected_size)
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(info, ensure_ascii=False, indent=2))
    else:
        print(format_report(info))

    if info["status"] == "mismatch":
        print(f"ERROR: {info['mismatch_reason']}", file=sys.stderr)
        return 1
    if args.require_hydrated and info["status"] == "lfs_pointer":
        print(
            f"ERROR: companion file is still a Git LFS pointer ({info['disk_bytes']} bytes); "
            'run `git lfs pull --include "Code-of-Book/Chapter1/**"` from the repository root.',
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
