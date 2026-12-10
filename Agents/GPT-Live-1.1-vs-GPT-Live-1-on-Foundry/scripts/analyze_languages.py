"""Per-language view of languages.json: input-transcript CER, answer check, pronunciation CER, latency, per model.
    python scripts/analyze_languages.py   reads languages.json from $GPTLIVE_OUT (default out/), prints the
                                          table and writes languages_table.json next to it
"""
import json
import os
import statistics
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(os.environ.get("GPTLIVE_OUT", "out")).resolve()
L = json.loads((HERE / "languages.json").read_text(encoding="utf-8"))
MODELS = ["gpt-live-1", "gpt-live-1.1"]
LANGS = list(dict.fromkeys(r["lang"] for r in L))


def mean(xs):
    xs = [x for x in xs if x is not None]
    return round(100 * sum(xs) / len(xs), 1) if xs else None


def med(xs):
    xs = [x for x in xs if x is not None]
    return round(statistics.median(xs), 2) if xs else None


def pick(lang=None, kind=None, model=None):
    return [r for r in L if (lang is None or r["lang"] == lang) and (kind is None or r["kind"] == kind)
            and (model is None or r["model"] == model)]


rows = []
for lang in LANGS + [None]:
    row = {"lang": lang or "ALL"}
    for m in MODELS:
        rs = pick(lang, None, m)
        cap, ship = pick(lang, "capital", m), pick(lang, "ship", m)
        row[m] = {"n": len(rs), "started": sum(1 for r in rs if r.get("started")),
                  "input_cer_pct": mean([r.get("input_cer") for r in rs]),
                  "input_cer_capital_pct": mean([r.get("input_cer") for r in cap]),
                  "input_cer_ship_pct": mean([r.get("input_cer") for r in ship]),
                  "answer_ok": f"{sum(1 for r in rs if r.get('answer_ok'))}/{len(rs)}",
                  "pron_cer_ship_pct": mean([r.get("pron_cer") for r in ship]),
                  "pron_cer_capital_pct": mean([r.get("pron_cer") for r in cap]),
                  "talked_during_user_turn": sum(1 for r in rs if r.get("agent_voice_during_user_turn")),
                  "first_voice_median_s": med([r.get("first_voice_after_user_end_s") for r in rs
                                               if not r.get("agent_speaking_at_user_end")]),
                  "first_voice_n": sum(1 for r in rs if r.get("first_voice_after_user_end_s") is not None
                                       and not r.get("agent_speaking_at_user_end")),
                  "usage_s": sum(r.get("final_usage_seconds") or 0 for r in rs)}
    rows.append(row)

# paired view: same clip, same rep, run at the same moment
pairs = {}
for r in L:
    pairs.setdefault((r["lang"], r["kind"], r["rep"]), {})[r["model"]] = r
wins = {"input_cer": [0, 0, 0], "pron_cer": [0, 0, 0]}  # 1 better, tie, 1.1 better
for k, p in pairs.items():
    a, b = p.get(MODELS[0]), p.get(MODELS[1])
    for key in wins:
        if a and b and a.get(key) is not None and b.get(key) is not None:
            wins[key][0 if a[key] < b[key] else 1 if a[key] == b[key] else 2] += 1

for row in rows:
    a, b = row[MODELS[0]], row[MODELS[1]]
    print(f"{row['lang']:6} | input CER cap/ship % {a['input_cer_capital_pct']}/{a['input_cer_ship_pct']} vs "
          f"{b['input_cer_capital_pct']}/{b['input_cer_ship_pct']} | answer {a['answer_ok']} vs {b['answer_ok']} | "
          f"pron CER ship % {a['pron_cer_ship_pct']} vs {b['pron_cer_ship_pct']} (cap {a['pron_cer_capital_pct']} vs "
          f"{b['pron_cer_capital_pct']}) | talked during user {a['talked_during_user_turn']} vs "
          f"{b['talked_during_user_turn']} | first voice s {a['first_voice_median_s']} (n{a['first_voice_n']}) vs "
          f"{b['first_voice_median_s']} (n{b['first_voice_n']})")
print("paired wins [gpt-live-1 lower, tie, gpt-live-1.1 lower]:", wins)
(HERE / "languages_table.json").write_text(json.dumps({"rows": rows, "paired_wins": wins}, ensure_ascii=False,
                                                      indent=1), encoding="utf-8")
