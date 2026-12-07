#!/usr/bin/env python3
"""Inspect Chapter 6 BikeBee companion Office files (Git LFS pointers or pulled files) offline.

Standard-library only. Reports whether each file on disk is still a Git LFS v1 pointer
or the pulled Office Open XML document, and checks its byte size, SHA-256 digest, and
ZIP container header.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path

EXPECTED_LFS_SPEC = "https://git-lfs.github.com/spec/v1"

COMPANION_ASSETS: tuple[dict[str, object], ...] = (
    {
        "file": "BikeBee - The Ultimate Bike Locking Solution.docx",
        "kind": "Word document",
        "expected_oid": "2d815a85b73429ab708f0c2b521ba17c8a37f048bb994bf1a644466eaf506f3f",
        "expected_size": 153088,
        "expected_pointer_bytes": 131,
        "expected_pointer_sha256": "b34b1b72543d09cb756279ca82516c39f015cc889f7568feadd9a7569e74c525",
    },
    {
        "file": "BikeBee - The Ultimate Bike Locking Solution.pptx",
        "kind": "PowerPoint presentation",
        "expected_oid": "11be03b07c885fb58cde4dbef1fee92fe6643fbe703dcf6cfa0a8444e69ed5ae",
        "expected_size": 3554816,
        "expected_pointer_bytes": 132,
        "expected_pointer_sha256": "5c1079f80563fef7bdffebe0d8b1a9438a7581d70f498c5d38dcdeaed2cf8599",
    },
)

TOTAL_EXPECTED_BYTES = sum(int(item["expected_size"]) for item in COMPANION_ASSETS)
TOTAL_EXPECTED_POINTER_BYTES = sum(int(item["expected_pointer_bytes"]) for item in COMPANION_ASSETS)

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


def has_zip_header(head: bytes) -> bool:
    """Return True when the leading bytes start with a ZIP local file header (OOXML container)."""
    return len(head) >= 4 and head[:4] == b"PK\x03\x04"


def format_megabytes(num_bytes: int) -> str:
    """Format a decimal megabyte string (2 decimals below 1 MB, 1 decimal at or above 1 MB)."""
    mb = num_bytes / 1_000_000
    if num_bytes < 1_000_000:
        return f"{mb:.2f} MB"
    return f"{mb:.1f} MB"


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
    expected_oid: str,
    expected_size: int,
    kind: str = "",
) -> dict[str, object]:
    """Inspect one companion Office file and return structured metadata."""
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
                "kind": kind,
                "status": "lfs_pointer",
                "disk_bytes": disk_bytes,
                "disk_sha256": disk_sha256,
                "spec_version": pointer["spec_version"],
                "target_bytes": target_bytes,
                "target_size_label": format_megabytes(target_bytes),
                "target_sha256": target_sha256,
                "matches_expected": matches,
                "has_zip_header": False,
                "mismatch_reason": "" if matches else "pointer metadata differs from expected chapter record",
            }

    with path.open("rb") as handle:
        head = handle.read(16)
    zip_ok = has_zip_header(head)

    reasons: list[str] = []
    if disk_bytes != expected_size:
        reasons.append(f"size mismatch (got {disk_bytes} bytes, expected {expected_size} bytes)")
    if disk_sha256 != expected_oid:
        reasons.append(f"SHA-256 mismatch (got {disk_sha256}, expected {expected_oid})")

    return {
        "file": path.name,
        "kind": kind,
        "status": "hydrated" if not reasons else "mismatch",
        "disk_bytes": disk_bytes,
        "disk_sha256": disk_sha256,
        "spec_version": None,
        "target_bytes": expected_size,
        "target_size_label": format_megabytes(expected_size),
        "target_sha256": expected_oid,
        "matches_expected": not reasons,
        "has_zip_header": zip_ok,
        "mismatch_reason": "; ".join(reasons),
    }


def inspect_chapter(
    chapter_dir: Path,
    specs: tuple[dict[str, object], ...] = COMPANION_ASSETS,
) -> dict[str, object]:
    """Inspect all companion Office files in chapter_dir."""
    results: list[dict[str, object]] = []
    for item in specs:
        results.append(
            inspect_asset(
                chapter_dir / str(item["file"]),
                expected_oid=str(item["expected_oid"]),
                expected_size=int(item["expected_size"]),
                kind=str(item.get("kind", "")),
            )
        )
    pointer_count = sum(1 for r in results if r["status"] == "lfs_pointer")
    hydrated_count = sum(1 for r in results if r["status"] == "hydrated")
    mismatch_count = sum(1 for r in results if r["status"] == "mismatch")
    total_disk_bytes = sum(int(r["disk_bytes"]) for r in results)
    total_target_bytes = sum(int(r["target_bytes"]) for r in results)
    return {
        "directory": str(chapter_dir),
        "total_files": len(results),
        "pointer_count": pointer_count,
        "hydrated_count": hydrated_count,
        "mismatch_count": mismatch_count,
        "total_disk_bytes": total_disk_bytes,
        "total_target_bytes": total_target_bytes,
        "total_target_size_label": format_megabytes(total_target_bytes),
        "all_metadata_match": all(bool(r["matches_expected"]) for r in results),
        "assets": results,
    }


def format_report(summary: dict[str, object]) -> str:
    """Format the chapter inspection summary into plain key-value lines."""
    lines: list[str] = []
    assets = summary["assets"]
    assert isinstance(assets, list)
    for idx, info in enumerate(assets):
        if idx > 0:
            lines.append("")
        lines.extend(
            [
                f"File: {info['file']}",
                f"Status: {info['status']}",
                f"Disk size: {info['disk_bytes']:,} bytes",
                f"Disk SHA-256: {info['disk_sha256']}",
            ]
        )
        if info["status"] == "lfs_pointer":
            lines.extend(
                [
                    f"LFS spec: {info['spec_version']}",
                    f"Target size: {info['target_bytes']:,} bytes ({info['target_size_label']})",
                    f"Target SHA-256: {info['target_sha256']}",
                    f"Metadata matches chapter record: {'yes' if info['matches_expected'] else 'no'}",
                ]
            )
        else:
            lines.extend(
                [
                    f"Expected size: {info['target_bytes']:,} bytes ({info['target_size_label']})",
                    f"Expected SHA-256: {info['target_sha256']}",
                    f"OOXML ZIP header: {'yes' if info['has_zip_header'] else 'no'}",
                    f"Matches chapter record: {'yes' if info['matches_expected'] else 'no'}",
                ]
            )
            if info["mismatch_reason"]:
                lines.append(f"Mismatch: {info['mismatch_reason']}")

    lines.extend(
        [
            "",
            (
                f"Summary: {summary['total_files']} files "
                f"({summary['pointer_count']} lfs_pointer, "
                f"{summary['hydrated_count']} hydrated, "
                f"{summary['mismatch_count']} mismatch)"
            ),
            f"Total disk size: {summary['total_disk_bytes']:,} bytes",
            f"Total target size: {summary['total_target_bytes']:,} bytes ({summary['total_target_size_label']})",
            f"All metadata matches chapter record: {'yes' if summary['all_metadata_match'] else 'no'}",
        ]
    )
    if int(summary["pointer_count"]) > 0:
        lines.append(
            'Next step: run `git lfs pull --include "Code-of-Book/Chapter6/**"` from the repository root.'
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    chapter_root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(
        description="Inspect Chapter 6 BikeBee companion Office files or their Git LFS pointers."
    )
    parser.add_argument(
        "directory",
        nargs="?",
        default=str(chapter_root),
        help="Directory holding the BikeBee .docx and .pptx files (default: Code-of-Book/Chapter6).",
    )
    parser.add_argument("--json", action="store_true", help="Print the inspection summary as JSON.")
    parser.add_argument(
        "--require-hydrated",
        action="store_true",
        help="Exit non-zero if any companion file is still a Git LFS pointer.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")

    args = build_parser().parse_args(argv)
    try:
        summary = inspect_chapter(Path(args.directory))
    except (FileNotFoundError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        print(format_report(summary))

    if int(summary["mismatch_count"]) > 0 or not bool(summary["all_metadata_match"]):
        reasons = [
            f"{a['file']}: {a['mismatch_reason']}"
            for a in summary["assets"]  # type: ignore[index]
            if a["mismatch_reason"]
        ]
        print(f"ERROR: {'; '.join(reasons)}", file=sys.stderr)
        return 1

    if args.require_hydrated and int(summary["pointer_count"]) > 0:
        print(
            f"ERROR: {summary['pointer_count']} companion file(s) are still Git LFS pointers "
            f"({summary['total_disk_bytes']} bytes on disk); "
            'run `git lfs pull --include "Code-of-Book/Chapter6/**"` from the repository root.',
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
