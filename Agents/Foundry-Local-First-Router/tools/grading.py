"""Check an answer against the expected one. No model is involved: every rule is a comparison or a phrase search.

numeric     the first or the last number in the answer equals the expected one within the tolerance
exact       the answer is the expected text, or contains it as a whole word; `strict` allows nothing around it
list        the comma-separated answer equals the expected list, in order
json        the JSON object in the answer has the expected values
declines    the answer says it cannot be done or that the premise is false, and does not go on to invent a result
"""
from __future__ import annotations

import json
import re


def _plain(text: str) -> str:
    return re.sub(r"[*`$]|\\[()\[\]]", "", text).strip().strip("\"'“”。.").strip()


def _numeric(answer: str, rule: dict) -> bool:
    found = [float(n.replace(",", "")) for n in re.findall(r"-?\d[\d,]*(?:\.\d+)?", _plain(answer))]
    return bool(found) and any(abs(n - rule["expected"]) <= rule.get("tolerance", 0) for n in (found[0], found[-1]))


def _exact(answer: str, rule: dict) -> bool:
    want, got = str(rule["expected"]), _plain(answer)
    if got.casefold() == want.casefold():
        return True
    if rule.get("strict"):
        return False
    got = re.sub(r"\\[dt]?frac\{(\d+)\}\{(\d+)\}", r"\1/\2", got)
    return re.search(rf"(?<![\w/.-]){re.escape(want)}(?![\w/-]|\.\d)", got, re.IGNORECASE) is not None


def _list(answer: str, rule: dict) -> bool:
    body = re.sub(r"^[^:：]{0,60}[:：]\s*", "", _plain(answer))
    return [p.strip().strip("。.").casefold() for p in re.split(r"[,，、\n]", body) if p.strip()] == [
        str(x).casefold() for x in rule["expected"]
    ]


def _json(answer: str, rule: dict) -> bool:
    found = re.search(r"\{.*\}", answer, re.DOTALL)
    try:
        data = json.loads(found.group()) if found else {}
    except json.JSONDecodeError:
        return False
    same = lambda v: [str(x).strip().casefold().removesuffix("色") for x in (v if isinstance(v, list) else [v])]
    return all(key in data and same(data[key]) == same(want) for key, want in rule["expected"].items())


def _declines(answer: str, rule: dict) -> bool:
    low = re.sub(r"[*`]", "", answer).casefold().replace("’", "'")
    if any(re.search(p, low, re.IGNORECASE | re.MULTILINE) for p in rule.get("invents", [])):
        return False
    return any(p.casefold() in low for p in rule["says"])


RULES = {"numeric": _numeric, "exact": _exact, "list": _list, "json": _json, "declines": _declines}


def is_right(answer: str, rule: dict) -> bool:
    return bool(answer.strip()) and RULES[rule["type"]](answer, rule)
