"""How sure each difference between the two models is, from the records of a run (README, step 6).

    python scripts/evidence.py     reads report_figures.json, languages.json and interruption.json in $GPTLIVE_OUT
                                   (default out/) and writes evidence.json next to them

Run report_figures.py first, and interruption_analyze.py when the interruption test ran. A record that is not
there is left out. Every row compares the two models on one measure and gives p: the probability of a difference
at least as large as the observed one when the two models behave alike. The tests, all two-sided:

  counts, x of n against y of m     Fisher's exact test
  one number per language           sign test on the languages in which the two models differ
  times of calls made in pairs      Wilcoxon signed-rank test on the differences within the pairs (both models get
                                    the same call at the same moment): exact up to 60 pairs, normal approximation
                                    with tie and continuity correction beyond
  times of two groups of calls      Mann-Whitney U test: exact up to 50,000 ways to split the calls, normal
                                    approximation with tie and continuity correction beyond

level, from p:

  solid       p < 0.05 and the row still passes when all the tested rows are corrected together (Holm's method:
              the smallest p must be below 0.05 / rows, the next below 0.05 / (rows - 1), and so on)
  likely      p < 0.05 for the row alone; among 20 rows with no real difference, one such row is expected
  hint        p < 0.2
  not shown   p of 0.2 or more: the records show no difference
  single      a model has one session, no test is possible

p is written with two significant digits, and with more when two would read as one of the thresholds 0.05 and
0.2 (0.19984 is written 0.1998, so that the level can be read from it); p below 0.001 is written as 0.001 with
p_below_floor true. A test tells how far the difference is from the
run-to-run variation of these calls, with these inputs; it says nothing about other requests, voices or callers.
This script was written after the first runs: none of their rows was planned as a test before the calls were made.

The retests (retest.py, retest_analyze.py) are different: their rows were written down before their calls
(retest/plan.json). When retest/retest.json is there, those rows are tested the same way and corrected among
themselves; they are written under "retest", and a row names the first-run row it repeats (retests). The rows of
the first runs stay as they are. The three first_speech rows compare two settings of one condition: p is that of
the changes between the two pairs of a round that differ in that condition only. with_delay_rule gives the same
without the calls that the delay rule of the first run leaves out; it is reported and does not set the level.

The second retests (retest2.py) repeat the three rows of result 7 that the first run left as likely. Their rows
(retest2/plan.json) are computed by the code of result 7 from retest2/interruption.json, which interruption_analyze.py
writes from their calls, and are corrected among themselves; they are written under "retest2".

The tests of OpenAI's statements (claims.py, claims_analyze.py) have seven rows, written down before their calls
(claims/plan.json) and corrected among themselves; they are written under "claims". The yes/no rows are tested on
the pairs in which the two models differ (sign test), since both models get the same call at the same moment. Each
row gets a verdict: confirmed (p below 0.05 after the correction, and gpt-live-1.1 has the better number, as OpenAI
says), opposite (p below 0.05 after the correction, and gpt-live-1 has the better number), or no difference shown.
"""
from __future__ import annotations

import itertools
import json
import math
import os
import statistics
import sys
from math import comb
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ab_run as ab  # noqa: E402  (model names only; nothing is called)

OUT = Path(os.environ.get("GPTLIVE_OUT", "out")).resolve()
M1, M2 = ab.MODELS
SOLID_BELOW, HINT_BELOW, P_FLOOR = 0.05, 0.2, 0.001
EXACT_PAIRS_MAX, EXACT_SPLITS_MAX = 60, 50000


def J(name: str):
    p = OUT / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


# ------------------------------------------------------------------ tests
def fisher(a: int, n1: int, c: int, n2: int) -> float:
    """a of n1 against c of n2: the tables with the same totals that are no more likely than the observed one."""
    k = a + c

    def prob(x):
        return comb(n1, x) * comb(n2, k - x) / comb(n1 + n2, k)
    p0 = prob(a)
    return min(1.0, sum(prob(x) for x in range(max(0, k - n2), min(k, n1) + 1) if prob(x) <= p0 * (1 + 1e-9)))


def sign(more: int, fewer: int) -> float:
    """more against fewer among the cases that differ, when either is equally likely."""
    n = more + fewer
    if not n:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(max(more, fewer), n + 1)) / 2 ** n)


def ranks(v: list[float]) -> list[float]:
    """Ranks from 1, equal values share the mean of their ranks."""
    order = sorted(range(len(v)), key=lambda i: v[i])
    r, i = [0.0] * len(v), 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and v[order[j + 1]] == v[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def _tie_term(r: list[float]) -> float:
    seen = {}
    for q in r:
        seen[q] = seen.get(q, 0) + 1
    return sum(t ** 3 - t for t in seen.values())


def wilcoxon(d: list[float]) -> float:
    """Signed-rank test on pair differences; differences of 0 are left out."""
    d = [x for x in d if x]
    n = len(d)
    if not n:
        return 1.0
    r = ranks([abs(x) for x in d])
    plus = sum(q for q, x in zip(r, d) if x > 0)
    mean = n * (n + 1) / 4
    if n <= EXACT_PAIRS_MAX:  # every assignment of signs is equally likely; doubled ranks are whole numbers
        r2 = [round(2 * q) for q in r]
        ways = [0] * (sum(r2) + 1)
        ways[0] = 1
        for q in r2:
            for s in range(len(ways) - 1 - q, -1, -1):
                if ways[s]:
                    ways[s + q] += ways[s]
        dev = abs(2 * plus - 2 * mean)
        return min(1.0, sum(w for s, w in enumerate(ways) if abs(s - 2 * mean) >= dev - 1e-9) / 2 ** n)
    var = n * (n + 1) * (2 * n + 1) / 24 - _tie_term(r) / 48
    return min(1.0, math.erfc((abs(plus - mean) - 0.5) / math.sqrt(var) / math.sqrt(2))) if var > 0 else 1.0


def mann_whitney(x: list[float], y: list[float]) -> float:
    n1, n2 = len(x), len(y)
    if not n1 or not n2:
        return 1.0
    r = ranks(list(x) + list(y))
    w, mean = sum(r[:n1]), n1 * (n1 + n2 + 1) / 2
    if comb(n1 + n2, n1) <= EXACT_SPLITS_MAX:  # every split of the calls into the two groups is equally likely
        dev = abs(w - mean)
        hits = sum(1 for c in itertools.combinations(range(n1 + n2), n1)
                   if abs(sum(r[i] for i in c) - mean) >= dev - 1e-9)
        return hits / comb(n1 + n2, n1)
    n = n1 + n2
    var = n1 * n2 / 12 * ((n + 1) - _tie_term(r) / (n * (n - 1)))
    return min(1.0, math.erfc((abs(w - mean) - 0.5) / math.sqrt(var) / math.sqrt(2))) if var > 0 else 1.0


def med(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def row(key: str, result: int, what: str, test: str | None, n1: int, n2: int, v1, v2, p: float | None,
        better: str | None, **more) -> dict:
    """better: the model with the better number as observed, whatever the level; None when they are equal."""
    return {"key": key, "result": result, "what": what, "test": test, "n": {M1: n1, M2: n2},
            "value": {M1: v1, M2: v2}, "better": better} | more | {
        "_p": None if p is None or min(n1, n2) <= 1 else p}


def shown(p: float) -> dict:
    """p as it is written: two significant digits, more when two would read as a threshold of the levels (0.19984
    is 0.1998, not 0.2); below 0.001 it is 0.001 with p_below_floor true."""
    if p < P_FLOOR:
        return {"p": P_FLOOR, "p_below_floor": True}
    digits = 2
    while digits < 6 and float(f"{p:.{digits}g}") in (SOLID_BELOW, HINT_BELOW) and p not in (SOLID_BELOW, HINT_BELOW):
        digits += 1
    return {"p": float(f"{p:.{digits}g}"), "p_below_floor": False}


def finish(rows: list[dict]) -> int:
    """Sets p, holds_after_correction and level of every row; returns the number of rows with a test."""
    tested = sorted((r for r in rows if r["_p"] is not None), key=lambda r: r["_p"])
    held = True
    for i, r in enumerate(tested):  # Holm: stop at the first row that fails
        held = held and r["_p"] < SOLID_BELOW / (len(tested) - i)
        r["holds_after_correction"] = held
    for r in rows:
        p = r.pop("_p")
        if p is None:
            r |= {"p": None, "p_below_floor": False, "holds_after_correction": False, "level": "single"}
        else:
            r |= shown(p) | {"level": "solid" if r["holds_after_correction"] else "likely" if p < SOLID_BELOW
                             else "hint" if p < HINT_BELOW else "not shown"}
    return len(tested)


def lower(a, b):
    """The model with the lower number; None when they are equal or one is missing."""
    if a is None or b is None:
        return None
    return M1 if a < b else M2 if b < a else None


# ------------------------------------------------------------------ rows
def languages(L: list[dict]) -> list[dict]:
    """Result 2. A language is one independent sample: its number is the mean over its answers."""
    out = []

    def by_language(field, kinds):
        m = {}
        for r in L:
            if r["kind"] in kinds and r.get(field) is not None:
                m.setdefault(r["lang"], {M1: [], M2: []})[r["model"]].append(r[field])
        return {k: (statistics.mean(v[M1]), statistics.mean(v[M2])) for k, v in m.items() if v[M1] and v[M2]}

    for key, field, kinds, what in (
            ("pronunciation_languages", "pron_cer", ("ship", "capital"),
             "pronunciation CER, both sentences: languages in which the model has the lower mean"),
            ("pronunciation_shipping_languages", "pron_cer", ("ship",),
             "pronunciation CER, shipping request only: languages in which the model has the lower mean"),
            ("recognition_languages", "input_cer", ("ship", "capital"),
             "recognition CER, both sentences: languages in which the model has the lower mean")):
        m = by_language(field, kinds)
        if not m:
            continue
        a = sum(1 for x, y in m.values() if x < y - 1e-12)
        b = sum(1 for x, y in m.values() if y < x - 1e-12)
        out.append(row(key, 2, what, "sign", len(m), len(m), a, b, sign(a, b), M1 if a > b else M2 if b > a else None,
                       languages=len(m), equal=len(m) - a - b))
    pairs = {}
    for r in L:
        if r["kind"] == "ship" and r.get("first_voice_after_user_end_s") is not None:
            pairs.setdefault((r["lang"], r["rep"]), {})[r["model"]] = r["first_voice_after_user_end_s"]
    pairs = [v for v in pairs.values() if M1 in v and M2 in v]
    x, y = [v[M1] for v in pairs], [v[M2] for v in pairs]
    if pairs:
        out.append(row("first_speech_one_sentence", 2, "shipping request: seconds from its end to the first speech, "
                       "median", "wilcoxon", len(x), len(y), med(x), med(y),
                       wilcoxon([round(b - a, 3) for a, b in zip(x, y)]), lower(med(x), med(y)), pairs=len(pairs),
                       unit="s"))
    cap = {m: [r for r in L if r["model"] == m and r["kind"] == "capital"] for m in (M1, M2)}
    if cap[M1] and cap[M2]:
        a, b = (sum(1 for r in cap[m] if r.get("agent_voice_during_user_turn")) for m in (M1, M2))
        out.append(row("spoke_before_caller_finished", 2,
                       "capital question: answers in which the model spoke while the caller was still speaking",
                       "fisher", len(cap[M1]), len(cap[M2]), a, b, fisher(a, len(cap[M1]), b, len(cap[M2])),
                       lower(a, b)))
    return out


def stages(F: dict) -> list[dict]:
    """Results 3, 4 and 6, from the numbers of report_figures.json."""
    out = []
    D = F.get("delegation") or {}
    for key, name, what in (("delegation_one_line", "delegation_plain", "one-line instructions: delegations"),
                            ("delegation_recommended", "delegation_template_plain",
                             "recommended prompt structure: delegations")):
        a, b = D.get(f"{name}_{M1}"), D.get(f"{name}_{M2}")
        if a and b:
            out.append(row(key, 3, what, "fisher", a["n"], b["n"], a["delegated"], b["delegated"],
                           fisher(a["delegated"], a["n"], b["delegated"], b["n"]),
                           M1 if a["delegated"] > b["delegated"] else M2 if b["delegated"] > a["delegated"] else None))
    fn = (F.get("tools") or {}).get("function")
    if fn and M1 in fn and M2 in fn:
        a, b = (int(fn[m]["outcome"] == "worked") for m in (M1, M2))
        out.append(row("order_number_last", 4, "order number at the end of the request: the function was called",
                       None, 1, 1, a, b, None, M1 if a > b else M2 if b > a else None))
    X = F.get("duplex") or {}
    if M1 in X and M2 in X:
        x, y = X[M1]["short_q_latency_s"], X[M2]["short_q_latency_s"]
        out.append(row("call_short_question", 6, "scripted call, short question: seconds from its end to the first "
                       "speech, median", "mann-whitney", len(x), len(y), med(x), med(y), mann_whitney(x, y),
                       lower(med(x), med(y)), unit="s"))
        a, b = X[M1]["talked_over_second_sentence_count"], X[M2]["talked_over_second_sentence_count"]
        out.append(row("call_talk_over", 6, "scripted call: calls in which the model talked over the caller's second "
                       "question", "fisher", X[M1]["n"], X[M2]["n"], a, b, fisher(a, X[M1]["n"], b, X[M2]["n"]),
                       lower(a, b)))
    return out


def interruption(I: dict) -> list[dict]:
    """Result 7, from the calls of interruption.json; the two calls made at the same moment are a pair."""
    out, C = [], I["calls"]

    def table(name, **want):
        return {t["model"]: t for t in I[name] if all(t[k] == v for k, v in want.items())}

    def pairs(probe, field, ok):
        idx = {m: {(c["case"], c["probe"], c["rep"]): c for c in C if c["model"] == m and ok(c)
                   and (probe is None or c["probe"] == probe)} for m in (M1, M2)}
        return [round(idx[M2][k][field] - idx[M1][k][field], 3) for k in idx[M1] if k in idx[M2]]

    def has(P, field):  # both models have calls that count for this row
        return M1 in P and M2 in P and P[M1][field] and P[M2][field]

    t = (I.get("story_start") or {}).get("by_model") or {}
    if has(t, "valid"):
        d = pairs(None, "story_start_after_request_s", lambda c: c.get("story_start_valid"))
        out.append(row("story_start", 7, "the story request that opens every call: seconds from its end to the "
                       "first speech, median", "wilcoxon", t[M1]["valid"], t[M2]["valid"], t[M1]["median_s"],
                       t[M2]["median_s"], wilcoxon(d), lower(t[M1]["median_s"], t[M2]["median_s"]), pairs=len(d),
                       unit="s"))
    P = table("by_probe", probe="question")
    if has(P, "answered"):
        d = pairs("question", "answer_latency_s", lambda c: c["valid"] and c.get("answer_latency_s") is not None)
        out.append(row("cut_in_answer", 7, "cut-in question: seconds from its end to the start of the answer, median",
                       "wilcoxon", P[M1]["answered"], P[M2]["answered"], P[M1]["answer_latency_median_s"],
                       P[M2]["answer_latency_median_s"], wilcoxon(d),
                       lower(P[M1]["answer_latency_median_s"], P[M2]["answer_latency_median_s"]), pairs=len(d),
                       unit="s"))
    for probe in ("wait", "stop", "question", "app_stop"):
        P = table("by_probe", probe=probe)
        if has(P, "yielded"):
            d = pairs(probe, "yield_after_start_s", lambda c: c["valid"] and c.get("yielded"))
            out.append(row(f"stop_time_{probe}", 7, f"{probe}: seconds from the interruption until the model "
                           "stopped, median of the calls in which it stopped", "wilcoxon", P[M1]["yielded"],
                           P[M2]["yielded"], P[M1]["yield_median_s"], P[M2]["yield_median_s"], wilcoxon(d),
                           lower(P[M1]["yield_median_s"], P[M2]["yield_median_s"]), pairs=len(d), unit="s"))
    P = table("by_probe", probe="app_stop")
    if has(P, "valid"):
        a, b = (P[m]["valid"] - P[m]["yielded"] for m in (M1, M2))
        out.append(row("app_stop_not_stopped", 7, "instruction from the application: calls in which the model did "
                       "not stop", "fisher", P[M1]["valid"], P[M2]["valid"], a, b,
                       fisher(a, P[M1]["valid"], b, P[M2]["valid"]), lower(a, b)))
    A = I["interjections"]["all"]
    if has(A, "yielded"):
        a, b = A[M1]["spoke_again_later"], A[M2]["spoke_again_later"]
        out.append(row("spoke_again", 7, "Wait. and Stop.: calls in which the model stopped and later spoke again "
                       "by itself", "fisher", A[M1]["yielded"], A[M2]["yielded"], a, b,
                       fisher(a, A[M1]["yielded"], b, A[M2]["yielded"]), lower(a, b)))
    one = [table("by_prompt", probe="backchannel", prompt="one-line")]
    rest = [table("by_prompt", probe="backchannel", prompt=p) for p in I["method"]["prompts"] if p != "one-line"]
    for key, what, tabs in (
            ("backchannel_one_line", "Mm-hmm. with one-line instructions: calls in which the model paused", one),
            ("backchannel_with_policy", "Mm-hmm. with the policy lines in the instructions: calls in which the "
             "model paused", rest)):
        n = {m: sum(t[m]["valid"] for t in tabs if m in t) for m in (M1, M2)}
        if n[M1] and n[M2]:
            a, b = (sum(t[m]["paused"] for t in tabs if m in t) for m in (M1, M2))
            out.append(row(key, 7, what, "fisher", n[M1], n[M2], a, b, fisher(a, n[M1], b, n[M2]), lower(a, b)))
    n = {m: sum(1 for c in C if c["model"] == m) for m in (M1, M2)}
    if n[M1] and n[M2]:
        a, b = (sum(1 for c in C if c["model"] == m and not c["valid"]) for m in (M1, M2))
        out.append(row("calls_left_out", 7, "calls left out: a gap in the model's audio, the caller's audio late, or "
                       "the model silent before the interruption", "fisher", n[M1], n[M2], a, b,
                       fisher(a, n[M1], b, n[M2]), lower(a, b)))
    return out


def retest(R: dict, RI: dict | None) -> list[dict]:
    """The planned rows of the retests, from retest/retest.json and the retest's own interruption.json."""
    out = []

    def again(r: dict, what: str) -> dict:
        return r | {"key": "retest_" + r["key"], "what": what, "retests": r["key"]}

    D = (R.get("delegation") or {}).get("by_model")
    if D:
        a, b = D[M1], D[M2]
        out.append(row("retest_delegation_one_line", 3, "retest, one-line instructions: delegations", "fisher",
                       a["n"], b["n"], a["delegated"], b["delegated"],
                       fisher(a["delegated"], a["n"], b["delegated"], b["n"]),
                       M1 if a["delegated"] > b["delegated"] else M2 if b["delegated"] > a["delegated"] else None,
                       retests="delegation_one_line"))
    if RI:  # the app_stop calls: the same two rows as in the first run, from the same code
        first = {r["key"]: r for r in interruption(RI)}
        if "app_stop_not_stopped" in first:
            out.append(again(first["app_stop_not_stopped"], "retest, instruction from the application with the "
                             "Immediate stop instructions: calls in which the model did not stop"))
        if "story_start" in first:
            out.append(again(first["story_start"], "retest, the story request that opens every call: seconds from "
                             "its end to the first speech, median"))
    S = R.get("second_sentence")
    if S:
        a, b = S["by_model"][M1], S["by_model"][M2]
        out.append(row("retest_call_talk_over", 6, "retest, short call: calls in which the model spoke during the "
                       "caller's second sentence", "fisher", a["reached"], b["reached"], a["talked_over"],
                       b["talked_over"], fisher(a["talked_over"], a["reached"], b["talked_over"], b["reached"]),
                       lower(a["talked_over"], b["talked_over"]), retests="call_talk_over"))
        d = S["pairs"]["short_q_difference_1.1_minus_1_s"]
        out.append(row("retest_call_short_question", 6, "retest, short call, short question: seconds from its end "
                       "to the first speech, median", "wilcoxon", a["short_q_n"], b["short_q_n"],
                       a["short_q_median_s"], b["short_q_median_s"], wilcoxon(d),
                       lower(a["short_q_median_s"], b["short_q_median_s"]), pairs=len(d), unit="s",
                       retests="call_short_question"))
    for name, t in ((R.get("first_speech") or {}).get("factors") or {}).items():
        lv, late = t["levels"], t["on_time"]  # late: without the calls the delay rule of the first run leaves out
        out.append({"key": f"first_speech_{name}", "result": 7, "test": "wilcoxon", "retests": None,
                    "what": f"first speech after one request: how much later {M2} starts than {M1}, with "
                            f"{t['second']} instead of {t['first']} ({name})",
                    "first": t["first"], "second": t["second"],
                    "pairs": {k: v["pairs"] for k, v in lv.items()},
                    "difference_median_s": {k: v["difference_median_s"] for k, v in lv.items()},
                    "matched": t["matched"], "change_median_s": t["change_median_s"],
                    "smaller_with_second": t["smaller_with_second"], "larger_with_second": t["larger_with_second"],
                    "with_delay_rule": {"matched": late["matched"], "change_median_s": late["change_median_s"]}
                    | shown(wilcoxon(late["change_s"])),
                    "unit": "s", "_p": wilcoxon(t["change_s"]) if t["matched"] > 1 else None})
    return out


def retest2(plan: dict, RI: dict) -> list[dict]:
    """The planned rows of the second retests: the rows of result 7 that they repeat, from their own calls."""
    first = {r["key"]: r for r in interruption(RI)}
    return [first[p["retests"]] | {"key": p["key"], "what": "second retest, " + first[p["retests"]]["what"],
                                   "retests": p["retests"]} for p in plan["rows"] if p["retests"] in first]


def claims(C: dict) -> list[dict]:
    """The planned rows of claims.py, from claims/claims.json. Result 8."""
    out = []

    def higher(a, b):
        return lower(b, a)

    def yes_no(key: str, what: str, t: dict) -> dict:
        return row(key, 8, what, "sign", t["pairs"], t["pairs"], t[M1], t[M2],
                   sign(t["only_" + M1], t["only_" + M2]), higher(t[M1], t[M2]), pairs=t["pairs"],
                   only={M1: t["only_" + M1], M2: t["only_" + M2]}, both=t["both"], neither=t["neither"])

    T = C.get("transcription")
    if T and T["pairs"]["n"]:
        d, B = T["pairs"]["cer_difference_1.1_minus_1"], T["by_model"]
        out.append(row("claim_transcription", 8, "real speakers reading one sentence: character error rate of the "
                       "caller's transcript, mean over the clips", "wilcoxon", len(d), len(d), B[M1]["mean_cer"],
                       B[M2]["mean_cer"], wilcoxon(d), lower(B[M1]["mean_cer"], B[M2]["mean_cer"]), pairs=len(d),
                       unit="CER"))
    X = C.get("codes")
    if X and X["understood"]["pairs"]:
        out.append(yes_no("claim_letters_numbers", "order number of six letters and digits: calls in which the "
                          "backend's function got exactly that number", X["understood"]))
    if X and X["task_completed"]["pairs"]:
        out.append(yes_no("claim_task_completed", "order number: calls in which the function got the number and "
                          "the model told the caller the delivery day", X["task_completed"]))
    S = C.get("switch")
    if S:
        for key, name, what, unit in (
                ("claim_pronunciation", "pronunciation", "answer in the caller's second language: pronunciation "
                 "accuracy score of Azure Speech, mean", "points"),
                ("claim_same_voice", "same_voice", "the voice of the answer in the second language against the "
                 "English answer of the same call: similarity of the speaker embeddings, mean", "cosine")):
            P = S[name]
            if P["pairs"]:
                d = P["difference_1.1_minus_1"]
                out.append(row(key, 8, what, "wilcoxon", len(d), len(d), P[M1], P[M2], wilcoxon(d),
                               higher(P[M1], P[M2]), pairs=len(d), unit=unit))
    I = C.get("instructions")
    if I and I["followed"]["pairs"]:
        out.append(yes_no("claim_instructions", "eight instructions: calls in which the reply follows the "
                          "instruction", I["followed"]))
    D = C.get("delegation")
    if D and D["right_plain"]["pairs"]:
        out.append(yes_no("claim_plain_delegation", "delegation described in plain language: calls with the right "
                          "decision", D["right_plain"]))
    return out


def verdicts(rows: list[dict]) -> None:
    for r in rows:
        r["verdict"] = ("no difference shown" if r["level"] != "solid" or r["better"] is None
                        else "confirmed" if r["better"] == M2 else "opposite")


def counts(rows: list[dict], tested: int) -> dict:
    return {"rows": len(rows), "tested": tested} | {
        k: sum(1 for r in rows if r["level"] == k) for k in ("solid", "likely", "hint", "not shown", "single")}


def main() -> dict:
    F, L, I = J("report_figures.json"), J("languages.json"), J("interruption.json")
    if F is None:
        raise SystemExit(f"No report_figures.json in {OUT}: run python scripts/report_figures.py first (README, step 6)")
    rows = (languages(L) if L else []) + stages(F) + (interruption(I) if I else [])
    missing = [n for n, r in (("languages", L), ("interruption", I)) if not r]
    tested = finish(rows)
    out = {"method": {"solid_below": SOLID_BELOW, "hint_below": HINT_BELOW, "p_floor": P_FLOOR,
                      "correction": "holm", "rows_tested": tested,
                      "exact_pairs_max": EXACT_PAIRS_MAX, "exact_splits_max": EXACT_SPLITS_MAX},
           "records_missing": missing, "rows": rows, "count": counts(rows, tested)}
    R = J("retest/retest.json")
    if R:  # rows planned before their calls were made, corrected among themselves
        more = retest(R, J("retest/interruption.json"))
        k = finish(more)
        out["retest"] = {"planned_utc": R["plan"].get("written_utc"), "rows_tested": k, "rows": more,
                         "count": counts(more, k)}
    P2, RI2 = J("retest2/plan.json"), J("retest2/interruption.json")
    if P2 and RI2:  # the second retests: three rows planned before their calls, corrected among themselves
        more2 = retest2(P2, RI2)
        k2 = finish(more2)
        out["retest2"] = {"planned_utc": P2["written_utc"], "rows_tested": k2, "rows": more2,
                          "count": counts(more2, k2)}
    C = J("claims/claims.json")
    if C:  # OpenAI's statements: seven rows planned before their calls, corrected among themselves
        more3 = claims(C)
        k3 = finish(more3)
        verdicts(more3)
        out["claims"] = {"planned_utc": C["plan_written_utc"], "rows_tested": k3, "rows": more3,
                         "count": counts(more3, k3),
                         "verdicts": {v: sum(1 for r in more3 if r["verdict"] == v)
                                      for v in ("confirmed", "opposite", "no difference shown")}}
    (OUT / "evidence.json").write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8",
                                       newline="\n")

    def show(r):
        p = "-" if r["p"] is None else ("< " if r["p_below_floor"] else "") + str(r["p"])
        if "value" in r:
            return (f"result {r['result']} {r['key']:34} {str(r['value'][M1]):>6} | {str(r['value'][M2]):<6} "
                    f"n {r['n'][M1]}/{r['n'][M2]:<4} p {p:8} {r['level']}")
        d = r["difference_median_s"]
        return (f"result {r['result']} {r['key']:34} {r['first']} {d[r['first']]} s | {r['second']} {d[r['second']]} s "
                f"change {r['change_median_s']} s over {r['matched']:<4} p {p:8} {r['level']}")
    for r in rows:
        print(show(r))
    if missing:
        print("no record of: " + ", ".join(missing))
    if R:
        print("retests, planned before their calls:")
        for r in out["retest"]["rows"]:
            print(show(r))
        print(f"EVIDENCE_RETEST=PASS {out['retest']['count']}")
    if "retest2" in out:
        print("second retests, planned before their calls:")
        for r in out["retest2"]["rows"]:
            print(show(r))
        print(f"EVIDENCE_RETEST2=PASS {out['retest2']['count']}")
    if "claims" in out:
        print("OpenAI's statements, planned before their calls:")
        for r in out["claims"]["rows"]:
            print(show(r) + "  " + r["verdict"])
        print(f"EVIDENCE_CLAIMS=PASS {out['claims']['verdicts']}")
    print(f"EVIDENCE=PASS {out['count']}")
    return out


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
