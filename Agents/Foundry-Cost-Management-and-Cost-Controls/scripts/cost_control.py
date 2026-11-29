"""Read or change a cost control through Azure Resource Manager (API version 2026-11-15-preview).

    python scripts/cost_control.py list              # the cost controls on FOUNDRY_RESOURCE
    python scripts/cost_control.py show              # COST_CONTROL: budget, period, filter, thresholds
    python scripts/cost_control.py set-amount 0.07   # PATCH the budget amount, then read it back

Cost controls are ARM resources of type Microsoft.CognitiveServices/accounts/costControls (Learn, "Create cost
controls programmatically"). Each call saves the response to out/cost_control_<action>_<UTC time>.json.
"""
import argparse
import json
import sys

import common as c


def summary(cc):
    p = cc.get("properties", {})
    f = (p.get("filter") or {}).get("additionalInfo") or {}
    notes = [f"alert {n.get('threshold')}{'%' if n.get('thresholdType') == 'Percentage' else ''}"
             f" (Event Grid connection {str(n.get('eventGridConnectionId', '-')).rsplit('/', 1)[-1]})"
             for n in (p.get("notifications") or {}).values()]
    acts = [f"{a.get('type', '').lower()} {a.get('threshold')}{'%' if a.get('thresholdType') == 'Percentage' else ''}"
            for a in ((p.get("providerProperties") or {}).get("actions") or {}).values()]
    sd = cc.get("systemData", {})
    return (f"{cc.get('name')}: {p.get('category')} {p.get('amount')} per {str(p.get('timeGrain', '')).lower()} period, "
            f"{(p.get('timePeriod') or {}).get('startDate')} to {(p.get('timePeriod') or {}).get('endDate')}; "
            f"applies to {f.get('name', 'everything')} {f.get('operator', '')} {f.get('values', '')}; "
            f"{', '.join(notes + acts) or 'no threshold actions'}; created {sd.get('createdAt')}, "
            f"last modified {sd.get('lastModifiedAt')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["list", "show", "set-amount"])
    ap.add_argument("amount", nargs="?", type=float, help="the new budget, for set-amount")
    a = ap.parse_args()
    if a.action == "list":
        s, b, _ = c.arm("GET", f"{c.account_id()}/costControls", c.COST_CONTROL_API)
        items = (b or {}).get("value", []) if isinstance(b, dict) else []
        for cc in items:
            print(summary(cc))
        print(f"COST_CONTROLS={len(items)} HTTP {s}")
    elif a.action == "show":
        s, b, _ = c.arm("GET", c.cost_control_id(), c.COST_CONTROL_API)
        print(summary(b) if s == 200 else f"HTTP {s} {json.dumps(b)[:400]}")
    else:
        if a.amount is None or a.amount <= 0:
            raise SystemExit("set-amount needs a positive amount, for example 0.07")
        s, b, _ = c.arm("PATCH", c.cost_control_id(), c.COST_CONTROL_API, {"properties": {"amount": a.amount}})
        print(f"PATCH amount={a.amount}: HTTP {s}")
        if s not in (200, 201, 202):
            print(json.dumps(b)[:600])
            return 1
        s, b, _ = c.arm("GET", c.cost_control_id(), c.COST_CONTROL_API)
        print(summary(b))
    path = c.save(f"cost_control_{a.action}_{c.stamp()}.json", {"status": s, "body": b})
    print(f"saved {path}")
    return 0 if s == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
