"""English edition of the saved examples: the same scene and the same solid, only the words translated by the model.

The Chinese text is taken out of cache/<id>.json (summary, metrics, suggestions; page text, JavaScript strings and comments) and of
cad_cache/<id>/model.py (strings and comments). One model call returns an English text per fragment, and the texts go back in place:
code, numbers and geometry stay byte for byte. pregen_cad.derive() then requires that both scripts build the same solids.

    python pregen_translate.py coldplate mchx        # cache/<id>.en.json + cad_cache_en/<id>/ + cad_saved_en/<id>.py
    python pregen_translate.py --solid-only coldplate   # after pregen_model.py --solid-only: the English page stays as it is
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import tempfile
from pathlib import Path

import app as studio
import cad_i18n
import pregen_cad
from scenarios import SCENARIOS

HAN = pregen_cad.HAN
RUN = re.compile(r'[^<>"\n]*' + HAN.pattern + r'[^<>"\n]*')                  # a piece of text inside markup or a string
CSS_RUN = re.compile(r"""[^<>"'\n{};/*]*""" + HAN.pattern + r"""[^<>"'\n{};/*]*""")
KEY = re.compile(r"(?<=[{,])\s*([\w$]*[\u3400-\u9fff][\w$]*)(?=\s*:)")         # an unquoted Chinese object key: {换型: 1}
BLOCK = re.compile(r"(<(script|style)\b[^>]*>)(.*?)(</\2>)", re.S | re.I)
UNSAFE = re.compile(r"""['"`\\<>{}\n\r]""")                                  # would end a string, a tag or a template
WORD = re.compile(r"[\u3400-\u9fff\uf900-\ufaff]")                            # a fragment without one is only spacing or punctuation
PUNCTUATION = str.maketrans({"\u3000": " ", "，": ", ", "。": ". ", "、": ", ", "：": ": ", "；": "; ", "（": " (", "）": ") ", "％": "%", "～": "~",
                             "！": "! ", "？": "? ", "【": "[", "】": "] ", "《": "", "》": "", "「": "", "」": "", "＋": "+", "－": "-", "＝": "=", "／": "/"})
RULES = """You translate the text of a saved 3D-modelling example from Chinese into English for engineers.
Input: a JSON object {"1": "<fragment>", ...}. Output: only a JSON object with the same keys and one English text per key.
- Short, professional engineering English. Part names, labels and button captions: at most 32 characters. Summaries: complete sentences.
- A fragment can be a piece of a longer line: keep its numbers, units, symbols, identifiers and HTML entities, and its leading or trailing punctuation in ASCII form.
- One Chinese term has one English term everywhere; two different part names stay different.
- Never use quotation marks, apostrophes, backticks, backslashes, angle brackets, braces, line breaks or any Chinese or full-width character."""


def js_spans(src: str) -> list[tuple[int, int]]:
    """The text inside every comment, string and template literal of a script; everything else is code and stays untouched."""
    spans: list[tuple[int, int]] = []
    n = len(src)

    def scan(i: int, nested: bool) -> int:
        depth, last = 0, ""      # last significant character: tells a regular expression from a division
        while i < n:
            c = src[i]
            if src.startswith("//", i):
                j = src.find("\n", i)
                j = n if j < 0 else j
                spans.append((i + 2, j))
                i = j
            elif src.startswith("/*", i):
                j = src.index("*/", i)
                spans.append((i + 2, j))
                i = j + 2
            elif c in "'\"":
                j = i + 1
                while src[j] != c:
                    j += 2 if src[j] == "\\" else 1
                spans.append((i + 1, j))
                i, last = j + 1, c
            elif c == "`":
                i = start = i + 1
                while src[i] != "`":
                    if src[i] == "\\":
                        i += 2
                    elif src.startswith("${", i):
                        spans.append((start, i))
                        i = start = scan(i + 2, True)
                    else:
                        i += 1
                spans.append((start, i))
                i, last = i + 1, c
            elif c == "/" and (not last or last in "(,=:[!&|?{};+-*%~^<>"):
                j, in_class = i + 1, False
                while src[j] != "/" or in_class:
                    in_class = src[j] == "[" or (in_class and src[j] != "]")
                    j += 2 if src[j] == "\\" else 1
                i, last = j + 1, c
            elif nested and c == "}" and depth == 0:
                return i + 1
            else:
                depth += (c == "{") - (c == "}")
                last = last if c.isspace() else c
                i += 1
        return i

    scan(0, False)
    return spans


def runs(text: str, start: int, end: int, pattern: re.Pattern) -> list[tuple[int, int]]:
    out = []
    for m in pattern.finditer(text, start, end):
        piece = m.group(0)      # full-width spaces at its ends belong to the fragment, ASCII ones do not
        out.append((m.start() + len(piece) - len(piece.lstrip(" \t\r")), m.end() - len(piece) + len(piece.rstrip(" \t\r"))))
    return out


def page_fragments(html: str) -> list[tuple[int, int]]:
    out, pos = [], 0
    for m in BLOCK.finditer(html):
        out += runs(html, pos, m.start(3), RUN)
        if m.group(2).lower() == "style":
            out += runs(html, m.start(3), m.end(3), CSS_RUN)
        else:
            spans = js_spans(m.group(3))
            for a, b in spans:
                out += runs(html, m.start(3) + a, m.start(3) + b, RUN)
            out += [(m.start(3) + k.start(1), m.start(3) + k.end(1)) for k in KEY.finditer(m.group(3))
                    if not any(a <= k.start(1) < b for a, b in spans)]
        pos = m.end(3)
    return out + runs(html, pos, len(html), RUN)


def put_back(text: str, places: list[tuple[int, int]], words: dict[str, str]) -> str:
    for a, b in sorted(places, reverse=True):
        word = words[text[a:b]]
        # An object key becomes a quoted string, so that an English term with a space stays valid code.
        key = text[b:].lstrip().startswith(":") and text[:a].rstrip()[-1:] in ("{", ",")
        text = text[:a] + (f"'{word}'" if key else word) + text[b:]
    return text


def script_in_english(code: str, words: dict[str, str]) -> str:
    lines = code.splitlines(keepends=True)
    for row, a, b, text in sorted(cad_i18n.fragments(code), reverse=True):
        before, word, after = lines[row - 1][:a], words[text], lines[row - 1][b:]
        # Chinese is written without a space next to a number ("1号柜", f"{i}号柜"), English is not.
        lead = " " if re.search(r"[\w}]$", before) and re.match(r"\w", word) else ""
        tail = " " if re.search(r"\w$", word) and re.match(r"[\w{]", after) else ""
        lines[row - 1] = before + lead + word + tail + after
    return "".join(lines)


async def translate(title: str, fragments: list[str], fixed: dict[str, str]) -> tuple[dict[str, str], list[dict]]:
    words, used = {f: f.translate(PUNCTUATION) for f in fragments if not WORD.search(f)} | fixed, []
    conn = studio.host_connection()
    client = await conn.client()
    try:
        for _ in range(4):
            todo = {str(i): f for i, f in enumerate(fragments, 1) if f not in words}
            if not todo:
                return words, used
            resp = await studio.ask_model(client, studio.model_request(
                conn.deployment, [{"role": "system", "content": RULES},
                                  {"role": "user", "content": f"Example: {title}\nAlready fixed: {json.dumps(fixed, ensure_ascii=False)}\n{json.dumps(todo, ensure_ascii=False)}"}],
                32000, "low", text={"format": {"type": "json_object"}}))
            used.append({"completion_id": resp.id, "model": resp.model, "usage": studio.token_usage(resp)})
            for key, text in json.loads(resp.output_text).items():
                text = str(text).replace("'", "’").strip()
                if key in todo and text and not HAN.search(text) and not UNSAFE.search(text):
                    words[todo[key]] = text
    finally:
        await client.close()
    raise ValueError(f"no usable English for {[f for f in fragments if f not in words][:5]}")


def solid_in_english(s: dict, timeout: int, code: str, summary: str, words: dict[str, str]) -> bool:
    with tempfile.TemporaryDirectory(prefix=f"en-{s['id']}-") as tmp:
        script = Path(tmp) / "model.py"
        script.write_text(script_in_english(code, words), encoding="utf-8", newline="\n")
        if not pregen_cad.derive(s, timeout, "en", script=script, summary=words[summary]):
            return False
        pregen_cad.save_script(s["id"], "en", script.read_text(encoding="utf-8"), {"summary": words[summary]})
    return True


async def one(s: dict, timeout: int, solid_only: bool = False) -> bool:
    sid = s["id"]
    card = json.loads(studio.cache_path(sid).read_text(encoding="utf-8"))
    source = pregen_cad.CACHE / sid
    code, solid_meta = (source / "model.py").read_text(encoding="utf-8"), json.loads((source / "meta.json").read_text(encoding="utf-8"))
    solid_texts = [*(f[3] for f in cad_i18n.fragments(code)), solid_meta["summary"]]
    if solid_only:
        words, used = await translate(s["title_en"], list(dict.fromkeys(solid_texts)), {})
        ok = solid_in_english(s, timeout, code, solid_meta["summary"], words)
        print(f"[{sid}] English solid {'OK' if ok else 'FAILED'}  {len(words)} fragments, {sum(u['usage']['completion_tokens'] for u in used)} output tokens", flush=True)
        return ok
    html = card["html"]
    places = page_fragments(html)
    texts = [card["summary"], *card["suggestions"], *(str(v) for m in card["metrics"] for v in m.values())]
    fragments = dict.fromkeys([html[a:b] for a, b in places] + solid_texts + [t for t in texts if HAN.search(t)])
    labels = [m.get("label", "") for m in card["metrics"]]
    fixed = dict(zip(labels, s["metrics_labels_en"])) if len(labels) == len(s.get("metrics_labels_en") or ()) else {}
    words, used = await translate(s["title_en"], list(fragments), {k: v for k, v in fixed.items() if HAN.search(k)})
    en = {**card, "summary": words.get(card["summary"], card["summary"]), "suggestions": [words.get(t, t) for t in card["suggestions"]],
          "metrics": [{k: words.get(str(v), v) for k, v in m.items()} for m in card["metrics"]],
          "html": put_back(html, places, words).replace('lang="zh-CN"', 'lang="en"', 1), "prompt": s["prompt_en"], "lang": "en",
          "translated_from": {"cache": f"cache/{sid}.json", "created_at": card["created_at"], "calls": used}}
    en["raw"] = "\n".join(("<<<SUMMARY>>>", en["summary"], "<<<METRICS>>>", json.dumps(en["metrics"], ensure_ascii=False), "<<<SUGGESTIONS>>>",
                           json.dumps(en["suggestions"], ensure_ascii=False), "<<<HTML>>>", en["html"], "<<<END>>>"))
    left = [f.group(0) for f in HAN.finditer(json.dumps({k: v for k, v in en.items() if k != "translated_from"}, ensure_ascii=False))]
    if left:
        print(f"[{sid}] Chinese left in the English scene: {''.join(left[:40])}")
        return False
    if not solid_in_english(s, timeout, code, solid_meta["summary"], words):
        return False
    studio.atomic_write_text(studio.cache_path(sid, "en"), json.dumps(en, ensure_ascii=False))
    print(f"[{sid}] English scene OK  {len(fragments)} fragments, {sum(u['usage']['completion_tokens'] for u in used)} output tokens", flush=True)
    return True


async def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("ids", nargs="+")
    ap.add_argument("--timeout", type=int, default=400, help="seconds for one OCCT run")
    ap.add_argument("--solid-only", action="store_true", help="translate only cad_cache/<id>/, keep cache/<id>.en.json")
    args = ap.parse_args()
    cards = {s["id"]: s for s in SCENARIOS}
    failed = []
    for sid in args.ids:
        try:
            ok = await one(cards[sid], args.timeout, args.solid_only)
        except Exception as e:  # noqa: BLE001 — one card must not stop the others
            ok = print(f"[{sid}] {type(e).__name__}: {e}") or False
        if not ok:
            failed.append(sid)
    print("done. failed:", failed or "none")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
