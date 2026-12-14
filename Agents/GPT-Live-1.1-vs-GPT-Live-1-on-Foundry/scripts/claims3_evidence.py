"""Tests the planned rows of claims3.py and writes claims3/evidence.json.

    python scripts/claims3_evidence.py

The tests, the correction (Holm over the rows of this round whose stage ran) and the levels are the ones of
evidence.py; the verdict rule is the one of claims3/plan.json. Run claims3_analyze.py first.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claims3 as c3  # noqa: E402
import evidence as ev  # noqa: E402

M1, M2 = c3.MODELS
RESULT = 10  # the number of this result in the README


def higher(a, b):
    return ev.lower(b, a)


def yes_no(key: str, what: str, t: dict) -> dict:
    return ev.row(key, RESULT, what, "sign", t["pairs"], t["pairs"], t[M1], t[M2],
                  ev.sign(t["only_" + M1], t["only_" + M2]), higher(t[M1], t[M2]), pairs=t["pairs"],
                  only={M1: t["only_" + M1], M2: t["only_" + M2]}, both=t["both"], neither=t["neither"])


def paired(key: str, what: str, unit: str, P: dict) -> dict:
    d = P["difference_1.1_minus_1"]
    return ev.row(key, RESULT, what, "wilcoxon", len(d), len(d), P[M1], P[M2], ev.wilcoxon(d), higher(P[M1], P[M2]),
                  pairs=len(d), unit=unit, higher_for={M1: sum(x < 0 for x in d), M2: sum(x > 0 for x in d)},
                  equal=sum(x == 0 for x in d))


def rows(C: dict) -> list[dict]:
    out = []
    L, X, K, D, B = (C.get(k) for k in c3.STAGES_ORDER)
    if L and L["followed"]["pairs"]:
        out.append(yes_no("claim3_fixed_language", "a fixed reply language: calls whose reply is in the language "
                          "the instruction names", L["followed"]))
    for g, key in (("us_gb", "claim3_letters_numbers_us_gb"), ("in", "claim3_letters_numbers_in")):
        t = ((X or {}).get("understood") or {}).get(g)
        if t and t["pairs"]:
            out.append(yes_no(key, f"order number of eight letters and digits, {'US and British' if g == 'us_gb' else 'Indian'} "
                              "English voices: calls in which the backend's function got exactly that number", t))
    if K and K["desk_right"]["pairs"]:
        out.append(yes_no("claim3_task_multilingual", "appointment booked and then changed by a caller speaking another "
                          "language: calls that end with exactly that appointment", K["desk_right"]))
    if D and D["right_plain"]["pairs"]:
        out.append(yes_no("claim3_plain_delegation_multilingual", "delegation described in plain language, caller "
                          "speaking Spanish or Japanese: calls with the right decision", D["right_plain"]))
    if B:
        if B["accent_bleed"]["pairs"]:
            out.append(paired("claim3_accent_bleed", "answer in the other language after an English question, against "
                              "the same answer with nothing before it: change of the pronunciation accuracy score, mean",
                              "points", B["accent_bleed"]))
        if B["same_voice"]["pairs"]:
            out.append(paired("claim3_same_voice", "answers in the other language against the model's English voice "
                              "print: similarity of the speaker embeddings, mean", "cosine", B["same_voice"]))
    return out


def main() -> None:
    p = c3.BASE / "claims3.json"
    if not p.exists():
        raise SystemExit(f"No {p}: run python scripts/claims3_analyze.py first")
    C = json.loads(p.read_text(encoding="utf-8"))
    plan = c3.read_plan()
    R = rows(C)
    planned_keys = {r["key"] for r in plan["rows"]}
    R = [r for r in R if r["key"] in planned_keys]  # a stage that is not run has no row
    missing = [r["key"] for r in plan["rows"] if r["key"] not in {x["key"] for x in R}]
    tested = ev.finish(R)
    ev.verdicts(R)
    units = len(c3.BLEED_LANGS) * len(c3.BLEED_VOICES) * c3.BLEED_REPS  # bleed: a unit is two groups, one per type
    planned = c3.pairs() | {"claim3_letters_numbers_us_gb": c3.CODES3_N["us_gb"],
                            "claim3_letters_numbers_in": c3.CODES3_N["in"], "claim3_accent_bleed": units,
                            "claim3_same_voice": units}
    by_key = {r["key"]: r for r in plan["rows"]}
    for r in R:
        r |= {"statement": by_key[r["key"]]["statement"], "expected": by_key[r["key"]]["expected"],
              "pairs_planned": planned.get(r["key"], planned[by_key[r["key"]]["stage"]])}
    out = {"planned_utc": C["plan_written_utc"], "variants": C["variants"], "not_run": C["not_run"],
           "method": {"solid_below": ev.SOLID_BELOW, "hint_below": ev.HINT_BELOW, "p_floor": ev.P_FLOOR,
                      "correction": "holm", "rows_tested": tested, "exact_pairs_max": ev.EXACT_PAIRS_MAX},
           "rows_missing": missing, "rows": R, "count": ev.counts(R, tested),
           "verdicts": {v: sum(1 for r in R if r["verdict"] == v) for v in ("confirmed", "opposite", "no difference shown")}}
    (c3.BASE / "evidence.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                           newline="\n")
    for r in R:
        pv = "-" if r["p"] is None else ("< " if r["p_below_floor"] else "") + str(r["p"])
        print(f"{r['key']:38} {str(r['value'][M1]):>8} | {str(r['value'][M2]):<8} pairs {r['pairs']:<4} p {pv:8} "
              f"{r['level']:9} {r['verdict']}")
    if missing:
        print(f"CLAIMS3_EVIDENCE=INCOMPLETE no row yet for: {', '.join(missing)}; the correction is over {tested} rows")
        raise SystemExit(1)
    print(f"CLAIMS3_EVIDENCE=PASS {out['verdicts']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
