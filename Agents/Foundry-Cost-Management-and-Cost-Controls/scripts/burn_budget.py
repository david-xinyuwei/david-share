"""Send chat completions to the deployment a cost control covers until the cost control blocks them.

    python scripts/burn_budget.py --label run1
    python scripts/burn_budget.py --label run2 --wait-until admitted --probe-every 10

A  Probe with a 5-token request every --probe-every seconds until the condition holds: `headers` (default) waits until
   a response carries the cost control's headers (x-ms-budget-state), `admitted` waits until a request is answered
   with HTTP 200 again, for example after you raised the budget.
B  Send output-heavy requests (39 input and up to 800 output tokens each) until one is rejected with HTTP 429 and
   the header x-ms-budget-cause: budget_exceeded. Stops without a block once the estimate passes --max-usd.
B2 Three more requests, 10 s apart, after the block.
C  One request to UNCOVERED_DEPLOYMENT, when it is set: a deployment the cost control does not cover.
D  Read the alert events from the Service Bus queue (read_alerts.py), when SERVICEBUS_NAMESPACE is set.

Every request is appended to out/<label>_requests.jsonl with its status, tokens and the cost-control headers; the
console lines also go to out/<label>_console.log. Requests are sent one at a time with no automatic retry, as Learn
advises for cost-control blocks. Exit code 0: blocked as expected; 2: no headers or not admitted in time; 3: no block
before --max-usd.
"""
import argparse
import os
import sys
import time

import common as c
import read_alerts

BURN_PROMPT = ("Write a 600-word plain-prose explanation of why a team would set a daily spending budget on a "
               "large language model deployment. No lists, no headings.")
PROBE_PROMPT = "Reply with the single word OK."
HEADERS = {"x-ms-budget-state": "state", "x-ms-available-pre-call-budget": "pre_call_budget",
           "x-ms-allotted-budget": "allotted_budget", "x-ms-cost-control-type": "control_type",
           "x-ms-budget-cause": "cause", "x-ms-budget-window-reset": "window_reset", "retry-after": "retry_after"}


class Run:
    def __init__(self, a):
        self.a, self.n, self.total, self.url = a, 0, 0.0, c.chat_url()
        self.log = os.path.join(c.out_dir(), f"{a.label}_console.log")

    def say(self, line=""):
        print(line, flush=True)
        with open(self.log, "a", encoding="utf-8", newline="\n") as f:
            f.write(line + "\n")

    def call(self, phase, deployment, prompt, max_out):
        self.n += 1
        body = {"model": deployment, "messages": [{"role": "user", "content": prompt}], "max_completion_tokens": max_out}
        s, b, h, el = c.http("POST", self.url, c.COGNITIVE_RESOURCE, body)
        usage = b.get("usage", {}) if isinstance(b, dict) else {}
        pin, pout = usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0)
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0) or 0
        cost = ((pin - cached) * self.a.price_in + cached * self.a.price_cached + pout * self.a.price_out) / 1000
        self.total += cost
        policy = h.get("x-ms-applicable-policy-id") or h.get("x-ms-applied-cost-control-id") or ""
        rec = {"label": self.a.label, "phase": phase, "n": self.n, "utc": c.utcnow().isoformat(timespec="seconds"),
               "deployment": deployment, "status": s, "elapsed_s": round(el, 2), "prompt_tokens": pin,
               "completion_tokens": pout, "cached_tokens": cached, "est_cost_usd": round(cost, 6),
               "budget": {v: h[k] for k, v in HEADERS.items() if k in h}, "cost_control": policy.rsplit("/", 1)[-1],
               "error_code": (b.get("error") or {}).get("code") if isinstance(b, dict) and b.get("error") else None}
        c.append_jsonl(f"{self.a.label}_requests.jsonl", rec)
        self.say(self.line(rec))
        return rec

    def line(self, r):
        b = r["budget"]
        head = f"[{r['utc'][11:19]}Z] #{r['n']:02d} {r['deployment']:<16} HTTP {r['status']}  {r['elapsed_s']:5.1f} s"
        if b.get("cause"):
            return (f"{head}  BLOCKED  x-ms-budget-cause={b['cause']}  type={b.get('control_type', '-')}  "
                    f"reset={b.get('window_reset', '-')}  Retry-After={b.get('retry_after', '-')}")
        if r["status"] != 200:
            return f"{head}  error={r['error_code']}  retry-after={b.get('retry_after', '-')}"
        budget = (f"budget-state={b['state']}  pre-call budget left=${float(b['pre_call_budget']):.4f}"
                  if "state" in b and "pre_call_budget" in b else "no budget headers")
        return (f"{head}  in {r['prompt_tokens']:>3} out {r['completion_tokens']:>3}  ~${r['est_cost_usd']:.4f} "
                f"(sum ~${self.total:.4f})  | {budget}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", required=True, help="prefix of the output files, for example run1")
    ap.add_argument("--wait-until", choices=["headers", "admitted"], default="headers")
    ap.add_argument("--probe-every", type=float, default=30, help="seconds between probes in phase A")
    ap.add_argument("--max-probes", type=int, default=40)
    ap.add_argument("--max-usd", type=float, default=0.15, help="stop phase B when the estimate passes this")
    ap.add_argument("--max-output", type=int, default=800)
    # Retail USD per 1,000 tokens of gpt-4.1-mini, Global, Sweden Central (Retail Prices API, 2026-11-28); they only feed
    # the console estimate. The cost control's own count is the x-ms-available-pre-call-budget header.
    ap.add_argument("--price-in", type=float, default=0.0004)
    ap.add_argument("--price-cached", type=float, default=0.0001)
    ap.add_argument("--price-out", type=float, default=0.0016)
    ap.add_argument("--alerts-wait", type=int, default=180, help="seconds to wait for alert events; 0 skips phase D")
    a = ap.parse_args()
    dep, other = c.cfg("COVERED_DEPLOYMENT"), os.environ.get("UNCOVERED_DEPLOYMENT", "").strip()
    run = Run(a)
    run.say(f"Cost control {c.cfg('COST_CONTROL')} on {c.cfg('FOUNDRY_RESOURCE')}: covered deployment {dep}; "
            f"started {c.utcnow().isoformat(timespec='seconds')}")
    run.say("")
    run.say(f"A. Probe every {a.probe_every:g} s until " +
            ("responses carry the budget headers" if a.wait_until == "headers" else "requests are admitted again"))
    for _ in range(a.max_probes):
        r = run.call("A", dep, PROBE_PROMPT, 5)
        if (a.wait_until == "headers" and ("state" in r["budget"] or r["budget"].get("cause"))) or \
                (a.wait_until == "admitted" and r["status"] == 200):
            break
        time.sleep(a.probe_every)
    else:
        run.say("The condition did not hold in time; stopping.")
        return 2
    run.say("")
    run.say(f"B. Spend until the cost control blocks ({a.max_output} output tokens per request)")
    blocked = None
    while run.total <= a.max_usd:
        r = run.call("B", dep, BURN_PROMPT, a.max_output)
        if r["budget"].get("cause") == "budget_exceeded":
            blocked = r
            break
        if r["status"] == 429:  # a quota or rate limit, not the cost control
            time.sleep(float(r["budget"].get("retry_after", 10)))
    if not blocked:
        run.say(f"Estimated spend passed ${a.max_usd} without a block; stopping.")
        return 3
    run.say("")
    run.say("B2. Three more requests after the block, 10 s apart")
    for _ in range(3):
        time.sleep(10)
        run.call("B2", dep, PROBE_PROMPT, 5)
    if other:
        run.say("")
        run.say(f"C. Deployment {other}, which the cost control does not cover")
        run.call("C", other, PROBE_PROMPT, 5)
    if a.alerts_wait and os.environ.get("SERVICEBUS_NAMESPACE", "").strip():
        run.say("")
        run.say("D. Alert events that Event Grid delivered to the Service Bus queue")
        events = read_alerts.read_queue(a.alerts_wait)
        for e in events:
            c.append_jsonl(f"{a.label}_alerts.jsonl", e)
            run.say("  " + read_alerts.describe(e))
        run.say(f"  {len(events)} alert event(s) read from the queue")
    run.say("")
    run.say(f"Done {c.utcnow().isoformat(timespec='seconds')}. Requests: {run.n}; estimated model spend ~${run.total:.4f}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
