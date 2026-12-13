"""Tests the eight planned rows of claims2.py and writes claims2/evidence.json.

    python scripts/claims2_evidence.py

The tests, the correction (Holm over the rows of this round) and the levels are the ones of evidence.py; the
verdict rule is the one of claims2/plan.json. Run claims2_analyze.py first.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import claims2 as c2  # noqa: E402
import evidence as ev  # noqa: E402

M1, M2 = c2.MODELS
RESULT = 9  # the number of this result in the README


def higher(a, b):
    return ev.lower(b, a)


def yes_no(key: str, what: str, t: dict) -> dict:
    return ev.row(key, RESULT, what, "sign", t["pairs"], t["pairs"], t[M1], t[M2],
                  ev.sign(t["only_" + M1], t["only_" + M2]), higher(t[M1], t[M2]), pairs=t["pairs"],
                  only={M1: t["only_" + M1], M2: t["only_" + M2]}, both=t["both"], neither=t["neither"])


def paired(key: str, what: str, unit: str, P: dict, better) -> dict:
    d = P["difference_1.1_minus_1"]
    return ev.row(key, RESULT, what, "wilcoxon", len(d), len(d), P[M1], P[M2], ev.wilcoxon(d), better(P[M1], P[M2]),
                  pairs=len(d), unit=unit, higher_for={M1: sum(x < 0 for x in d), M2: sum(x > 0 for x in d)},
                  equal=sum(x == 0 for x in d))


def rows(C: dict) -> list[dict]:
    out = []
    T, X, K, S, I, D = (C.get(k) for k in c2.STAGES_ORDER)
    if T and T["pairs"]["n"]:
        B = T["by_model"]
        out.append(paired("claim2_transcription", "real speakers reading one sentence: character error rate of the "
                          "caller's transcript, mean over the clips", "CER",
                          {"difference_1.1_minus_1": T["pairs"]["cer_difference_1.1_minus_1"], M1: B[M1]["mean_cer"],
                           M2: B[M2]["mean_cer"]}, ev.lower))
    if X and X["understood"]["pairs"]:
        out.append(yes_no("claim2_letters_numbers", "order number of eight letters and digits: calls in which the "
                          "backend's function got exactly that number", X["understood"]))
    if K and K["completed"]["pairs"]:
        out.append(yes_no("claim2_task_completed", "appointment booked and then changed: calls that end with "
                          "exactly that appointment and in which the model named the new time", K["completed"]))
    if S:
        for key, name, what, unit in (
                ("claim2_pronunciation", "pronunciation", "answer in the other language: pronunciation accuracy "
                 "score of Azure Speech, mean", "points"),
                ("claim2_accent", "accent", "English answer after the other language against the one before it: "
                 "change of the pronunciation accuracy score, mean", "points"),
                ("claim2_same_voice", "same_voice", "the voice of the answer in the other language against the "
                 "two English answers of the same call: similarity of the speaker embeddings, mean", "cosine")):
            if S[name]["pairs"]:
                out.append(paired(key, what, unit, S[name], higher))
    if I and I["followed"]["pairs"]:
        out.append(yes_no("claim2_instructions", "twenty instructions: calls in which the reply follows the "
                          "instruction", I["followed"]))
    if D and D["right_plain"]["pairs"]:
        out.append(yes_no("claim2_plain_delegation", "delegation described in plain language: calls with the "
                          "right decision", D["right_plain"]))
    return out


def not_planned(C: dict) -> list[dict]:
    """Comparisons that are not rows of the plan: each tested alone, in no correction and with no verdict."""
    out = []
    first = (C.get("task") or {}).get("completed_first_judge")
    if first and first["pairs"]:  # the task row as claims2_analyze.py first judged it (its docstring says why)
        out.append({"key": "claim2_task_completed_first_judge", "test": "sign", "pairs": first["pairs"],
                    "what": "the task row with the time rule as claims2_analyze.py had it when the calls were made, "
                            "without the 24-hour words",
                    "value": {M1: first[M1], M2: first[M2]},
                    "only": {M1: first["only_" + M1], M2: first["only_" + M2]}}
                   | ev.shown(ev.sign(first["only_" + M1], first["only_" + M2])))
    return out


def main() -> None:
    p = c2.BASE / "claims2.json"
    if not p.exists():
        raise SystemExit(f"No {p}: run python scripts/claims2_analyze.py first")
    C = json.loads(p.read_text(encoding="utf-8"))
    plan = c2.read_plan()
    R = rows(C)
    missing = [r["key"] for r in plan["rows"] if r["key"] not in {x["key"] for x in R}]
    tested = ev.finish(R)
    ev.verdicts(R)
    by_key, planned = {r["key"]: r for r in plan["rows"]}, c2.pairs(plan["variants"])
    for r in R:
        r |= {"statement": by_key[r["key"]]["statement"], "expected": by_key[r["key"]]["expected"],
              "pairs_planned": planned[by_key[r["key"]]["stage"]]}
    out = {"planned_utc": C["plan_written_utc"], "variants": C["variants"],
           "method": {"solid_below": ev.SOLID_BELOW, "hint_below": ev.HINT_BELOW, "p_floor": ev.P_FLOOR,
                      "correction": "holm", "rows_tested": tested, "exact_pairs_max": ev.EXACT_PAIRS_MAX},
           "rows_missing": missing, "rows": R, "count": ev.counts(R, tested),
           "verdicts": {v: sum(1 for r in R if r["verdict"] == v) for v in ("confirmed", "opposite", "no difference shown")},
           "not_planned": not_planned(C)}
    (c2.BASE / "evidence.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                           newline="\n")
    for r in R:
        pv = "-" if r["p"] is None else ("< " if r["p_below_floor"] else "") + str(r["p"])
        print(f"{r['key']:26} {str(r['value'][M1]):>8} | {str(r['value'][M2]):<8} pairs {r['pairs']:<4} p {pv:8} "
              f"{r['level']:9} {r['verdict']}")
    if missing:
        print(f"CLAIMS2_EVIDENCE=INCOMPLETE no row yet for: {', '.join(missing)}; the correction is over {tested} rows, not eight")
        raise SystemExit(1)
    print(f"CLAIMS2_EVIDENCE=PASS {out['verdicts']}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
