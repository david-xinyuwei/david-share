"""Read the alert events that Event Grid delivered to the Service Bus queue, one line per event.

    python scripts/read_alerts.py --label run1 [--wait 180]

Each message is received and deleted (Service Bus REST, Entra token of the signed-in Azure CLI user, who needs the
role Azure Service Bus Data Receiver on the namespace; setup_alert_path.py assigns it). The events are appended to
out/<label>_alerts.jsonl. The script keeps reading until the queue has stayed empty for 60 s, or until --wait seconds
have passed without a first event.
"""
import argparse
import json
import sys
import time

import common as c


def queue_url():
    ns = c.cfg("SERVICEBUS_NAMESPACE")
    return f"https://{ns}.servicebus.windows.net/{c.cfg('SERVICEBUS_QUEUE', 'costcontrol-alerts')}/messages/head?timeout=5"


def read_queue(wait_s=180, quiet_s=60):
    """Receive-and-delete every message; returns [{received_utc, enqueued_utc, event}]."""
    events, start, last = [], time.time(), None
    while True:
        s, body, hdrs, _ = c.http("DELETE", queue_url(), c.SERVICEBUS_RESOURCE)
        if s in (200, 201):
            broker = json.loads(hdrs.get("brokerproperties", "{}") or "{}")
            events.append({"received_utc": c.utcnow().isoformat(timespec="seconds"),
                           "enqueued_utc": broker.get("EnqueuedTimeUtc"), "event": body})
            last = time.time()
            continue
        if s != 204:
            print(f"Service Bus read: HTTP {s} {str(body)[:200]}", flush=True)
            if s in (401, 403) and time.time() - start < wait_s:
                time.sleep(15)  # a new role assignment can take a few minutes to apply
                continue
            break
        idle_since = last or start
        limit = quiet_s if last else wait_s
        if time.time() - idle_since >= limit:
            break
        time.sleep(10)
    return events


def describe(e):
    ev = e["event"] if isinstance(e["event"], dict) else {}
    d = ev.get("data", {}) if isinstance(ev.get("data"), dict) else {}
    return (f"{str(ev.get('time', '?'))[:19]}Z  {ev.get('type')}  {ev.get('subject')}  threshold={d.get('threshold')}  "
            f"consumed=${d.get('totalConsumed')}  limit=${d.get('limit')}  remaining=${d.get('remaining')}  "
            f"callCost=${d.get('callCost')}  deployment={d.get('deploymentName')}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--label", required=True, help="prefix of the output file")
    ap.add_argument("--wait", type=int, default=180, help="seconds to wait for a first event")
    a = ap.parse_args()
    events = read_queue(a.wait)
    for e in events:
        c.append_jsonl(f"{a.label}_alerts.jsonl", e)
        print("  " + describe(e), flush=True)
    print(f"ALERTS={len(events)} read from the queue", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
