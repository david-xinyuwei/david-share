"""THR979's usage-times-price estimate for one deployment and one UTC day, next to the bill of the same deployment and day.

    python scripts/usage_vs_bill.py --day 2026-11-24 --deployment gpt-4.1-mini

1 Usage: Azure Monitor metrics of the Foundry resource for the day, filtered to the deployment: ModelRequests,
  InputTokens and OutputTokens, the metrics that THR979's src/dotnet/Program.cs reads.
2 Bill: Azure Cost Management, ActualCost of the day for the Foundry resource and the tag deployment=<name> that
  Foundry puts on model charges, grouped by meter, with cost and usage quantity.
3 Prices: the retail price of each billed meter from the public Retail Prices API (serviceName 'Foundry Models', the
  resource's region), the source that THR979's get-prices.ps1 reads.
4 THR979's estimate = input tokens x input price + output tokens x output price. The bill splits input tokens into an
  uncached and a cached meter; the cached meter is cheaper, so the estimate is higher than the bill when prompts hit
  the cache.
Cost Management data arrives 8 to 24 hours after usage. Saved to out/usage_vs_bill_<deployment>_<day>.json.
"""
import argparse
import datetime as dt
import sys
import time
import urllib.parse

import common as c

UNIT = {"1K": 1_000, "1M": 1_000_000}


def kind(meter):
    m = meter.lower()
    if "cached" in m or "cchd" in m or " cd " in f" {m} ":
        return "cached input"
    if "inp" in m:
        return "input"
    if "outp" in m or "opt" in m:
        return "output"
    return "other"


def retail(meter, region):
    f = f"serviceName eq 'Foundry Models' and armRegionName eq '{region}' and meterName eq '{meter}'"
    url = "https://prices.azure.com/api/retail/prices?currencyCode='USD'&$filter=" + urllib.parse.quote(f)
    items = []
    for _ in range(4):  # the public API sometimes answers an error or an empty page; on 2026-11-29 a retry fixed it
        s, b, _, _ = c.http("GET", url)
        items = (b or {}).get("Items", []) if isinstance(b, dict) else []
        if s == 200 and items:
            break
        time.sleep(5)
    item = next((i for i in items if i.get("type") == "Consumption"), items[0] if items else None)
    if not item:
        print(f"  retail price not found for {meter!r} in {region}", flush=True)
        return None
    return {"meter": meter, "retail_usd": item["retailPrice"], "unit": item["unitOfMeasure"],
            "usd_per_token": item["retailPrice"] / UNIT.get(item["unitOfMeasure"], 1), "sku": item.get("skuName")}


def bill(day, deployment):
    body = {"type": "ActualCost", "timeframe": "Custom",
            "timePeriod": {"from": f"{day}T00:00:00Z", "to": f"{day}T23:59:59Z"},
            "dataset": {"granularity": "None",
                        "aggregation": {"cost": {"name": "Cost", "function": "Sum"},
                                        "qty": {"name": "UsageQuantity", "function": "Sum"}},
                        "grouping": [{"type": "Dimension", "name": "Meter"}],
                        "filter": {"and": [
                            {"dimensions": {"name": "ResourceId", "operator": "In", "values": [c.account_id().lower()]}},
                            {"tags": {"name": "deployment", "operator": "In", "values": [deployment]}}]}}}
    url = f"{c.ARM}{c.rg_id()}/providers/Microsoft.CostManagement/query?api-version=2023-11-01"
    for _ in range(4):
        s, b, h, _ = c.http("POST", url, c.ARM_RESOURCE, body)
        if s != 429:
            break
        time.sleep(int(h.get("x-ms-ratelimit-microsoft.costmanagement-qpu-retry-after", "30")))
    if s != 200:
        raise SystemExit(f"Cost Management query: HTTP {s} {str(b)[:400]}")
    cols = [x["name"] for x in b["properties"]["columns"]]
    return [dict(zip(cols, r)) for r in b["properties"]["rows"]]


def metrics(day, deployment):
    start = dt.date.fromisoformat(day)
    q = urllib.parse.urlencode({
        "metricnamespace": "Microsoft.CognitiveServices/accounts",
        "metricnames": "ModelRequests,InputTokens,OutputTokens",
        "timespan": f"{start}T00:00:00Z/{start + dt.timedelta(days=1)}T00:00:00Z", "interval": "P1D",
        "aggregation": "Total", "$filter": f"ModelDeploymentName eq '{deployment}'"})
    s, b, _ = c.arm("GET", f"{c.account_id()}/providers/Microsoft.Insights/metrics?{q}", "2023-10-01")
    if s != 200:
        raise SystemExit(f"metrics: HTTP {s} {str(b)[:300]}")
    out = {}
    for m in b.get("value", []):
        out[m["name"]["value"]] = sum(p.get("total") or 0 for ts in m.get("timeseries", []) for p in ts.get("data", []))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--day", required=True, help="UTC day, for example 2026-11-24")
    ap.add_argument("--deployment", default=None, help="default: COVERED_DEPLOYMENT")
    a = ap.parse_args()
    dep = a.deployment or c.cfg("COVERED_DEPLOYMENT")
    acc = c.account()
    region = acc["location"]
    s, d, _ = c.arm("GET", f"{c.account_id()}/deployments/{dep}", c.ACCOUNT_API)
    model = (d or {}).get("properties", {}).get("model", {}) if s == 200 else {}
    use = metrics(a.day, dep)
    rows = bill(a.day, dep)
    meters = []
    for r in rows:
        p = retail(r["Meter"], region)
        unit = UNIT.get((p or {}).get("unit"), 1)
        meters.append({"meter": r["Meter"], "kind": kind(r["Meter"]), "bill_usd": r["Cost"],
                       "bill_quantity": r["UsageQuantity"], "tokens": round(r["UsageQuantity"] * unit),
                       "price": p})
    price = {m["kind"]: m["price"]["usd_per_token"] for m in meters if m["price"]}
    est = None
    if "input" in price and "output" in price:
        est = use.get("InputTokens", 0) * price["input"] + use.get("OutputTokens", 0) * price["output"]
    total = sum(m["bill_usd"] for m in meters)
    result = {"day": a.day, "deployment": dep, "model": {k: model.get(k) for k in ("name", "version")},
              "sku": (d or {}).get("sku", {}).get("name") if s == 200 else None, "region": region,
              "metrics": use, "bill_meters": meters, "bill_usd": round(total, 7),
              "thr979_estimate_usd": round(est, 7) if est is not None else None,
              "estimate_over_bill_pct": round((est / total - 1) * 100, 1) if est and total else None,
              "time": c.utcnow().isoformat(timespec="seconds")}
    print(f"{dep} ({model.get('name')} {model.get('version')}, {result['sku']}, {region}), UTC day {a.day}")
    print(f"  metrics: {use.get('ModelRequests', 0):,.0f} requests, {use.get('InputTokens', 0):,.0f} input tokens, "
          f"{use.get('OutputTokens', 0):,.0f} output tokens")
    for m in meters:
        pr = m["price"]
        print(f"  bill: {m['meter']:<40} {m['kind']:<13} {m['tokens']:>11,} tokens  ${m['bill_usd']:.6f}"
              f"   retail {pr['retail_usd'] if pr else '?'} per {pr['unit'] if pr else '?'}")
    if not meters:
        print("  bill: no charges yet for this deployment and day (Cost Management lags usage by 8 to 24 hours)")
    print(f"  THR979 estimate ${est:.6f}   bill ${total:.6f}   estimate - bill: "
          f"{result['estimate_over_bill_pct']:+.1f}%" if est and total else f"  bill ${total:.6f}")
    print(f"saved {c.save(f'usage_vs_bill_{dep}_{a.day}.json', result)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
