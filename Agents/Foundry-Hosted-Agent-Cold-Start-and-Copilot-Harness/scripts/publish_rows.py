"""Copy the rows of a run to a folder you can share, without session, conversation, response or request IDs.

Usage: python scripts/publish_rows.py <rows_dir> <public_rows_dir>
Every field analyze.py reads is kept, so `analyze.py <public_rows_dir> <summary.json>` gives the same summary as
the private rows. Removed: session, conversation, response, call and request IDs, sandbox host names, the IDs
inside harness tool items, and the subscription path of the project connection.
"""
import json
import re
import shutil
import sys
from pathlib import Path

DROP = {"sent_session_id", "headers", "body_session_id", "response_id", "conversation", "sid"}
ID_PATTERNS = [
    (re.compile(r"\[Request ID: [^\]]+\]"), "[Request ID: <removed>]"),
    (re.compile(r"/subscriptions/[^\"'\s]+"), "/subscriptions/<removed>"),
    (re.compile(r"\b(caresp|resp|fc|fco|oa|oao|lsh|lsho|msg|rs|conv|call)_[A-Za-z0-9]{12,}\b"), r"\1_<removed>"),
    (re.compile(r"\b[0-9a-f]{40,64}\b"), "<removed>"),
]
ITEM_KEEP = ("type", "name", "status", "arguments", "action", "output")


def scrub(text):
    for pat, rep in ID_PATTERNS:
        text = pat.sub(rep, text)
    return text


def clean_item(raw):
    try:
        item = json.loads(raw)
    except ValueError:
        return scrub(raw[:300])
    kept = {k: item[k] for k in ITEM_KEEP if k in item}
    if isinstance(kept.get("output"), (dict, list)):
        kept["output"] = json.dumps(kept["output"], ensure_ascii=False)
    if isinstance(kept.get("output"), str):
        kept["output"] = kept["output"][:400]
    return scrub(json.dumps(kept, ensure_ascii=False))


def clean_row(r):
    r = {k: v for k, v in r.items() if k not in DROP}
    if isinstance(r.get("agent_info"), dict):
        r["agent_info"] = {k: v for k, v in r["agent_info"].items() if k != "host"}
    if isinstance(r.get("body"), dict):  # session status rows
        r["body"] = {k: v for k, v in r["body"].items() if k in ("status", "agent_name", "version", "created_at",
                                                                     "last_accessed_at", "expires_at")}
    for e in r.get("timeline", []):
        if "item" in e:
            e["item"] = clean_item(e["item"])
    for k in ("error_body", "output_text", "error"):
        if isinstance(r.get(k), str):
            r[k] = scrub(r[k])
    return r


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    dst.mkdir(parents=True, exist_ok=True)
    for f in sorted(src.iterdir()):
        if f.suffix == ".jsonl":
            rows = [clean_row(json.loads(l)) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
            (dst / f.name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
            print(f"{f.name}: {len(rows)} rows")
        elif f.suffix == ".json":
            shutil.copyfile(f, dst / f.name)
            print(f"{f.name}: copied")
    leaked = [f.name for f in dst.iterdir() if re.search(r"/subscriptions/[0-9a-f-]{36}|\.onmicrosoft\.com",
                                                          f.read_text(encoding="utf-8"))]
    if leaked:
        raise SystemExit(f"identifiers left in {leaked}")


if __name__ == "__main__":
    main()
