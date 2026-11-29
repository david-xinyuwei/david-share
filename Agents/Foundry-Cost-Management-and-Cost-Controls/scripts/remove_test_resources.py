"""List, or delete, what the steps created.

    python scripts/remove_test_resources.py                  # list what exists
    python scripts/remove_test_resources.py --delete         # delete it, in this order
    python scripts/remove_test_resources.py --delete --connections

1 the cost control COST_CONTROL; its alerts and blocks stop
2 the event subscription, the Event Grid topic, the two Service Bus role assignments and the namespace
3 Application Insights and the Log Analytics workspace
4 with --connections: the two connections that the Foundry portal created on the Foundry resource for cost controls
  (Event Grid and Application Insights). Every cost control on the resource shares them, so they are kept by default.
The Foundry resource, its deployments and the resource groups are never deleted.
"""
import argparse
import sys
import time
import uuid

import common as c
from setup_alert_path import RECEIVER, SENDER


def items(with_connections):
    rg = c.rg_id(c.cfg("ALERT_RESOURCE_GROUP", c.cfg("AZURE_RESOURCE_GROUP")))
    topic = f"{rg}/providers/Microsoft.EventGrid/topics/{c.cfg('EVENTGRID_TOPIC')}"
    ns = f"{rg}/providers/Microsoft.ServiceBus/namespaces/{c.cfg('SERVICEBUS_NAMESPACE')}"
    out = [("cost control", c.cost_control_id(), c.COST_CONTROL_API),
           ("event subscription", f"{topic}/eventSubscriptions/{c.cfg('EVENT_SUBSCRIPTION', 'costcontrol-to-queue')}",
            c.EVENTGRID_API)]
    s, t, _ = c.arm("GET", topic, c.EVENTGRID_API)
    principal = ((t or {}).get("identity") or {}).get("principalId") if s == 200 else None
    out.append(("Event Grid topic", topic, c.EVENTGRID_API))
    if principal:
        name = uuid.uuid5(uuid.NAMESPACE_URL, ns + principal + SENDER)
        out.append(("role Data Sender (topic)", f"{ns}/providers/Microsoft.Authorization/roleAssignments/{name}",
                    "2022-04-01"))
    s, me, _, _ = c.http("GET", "https://graph.microsoft.com/v1.0/me?$select=id", "https://graph.microsoft.com")
    if s == 200:
        name = uuid.uuid5(uuid.NAMESPACE_URL, ns + me["id"] + RECEIVER)
        out.append(("role Data Receiver (you)", f"{ns}/providers/Microsoft.Authorization/roleAssignments/{name}",
                    "2022-04-01"))
    out += [("Service Bus namespace", ns, c.SERVICEBUS_API),
            ("Application Insights", f"{rg}/providers/Microsoft.Insights/components/{c.cfg('APPINSIGHTS')}", "2020-02-02"),
            ("Log Analytics workspace",
             f"{rg}/providers/Microsoft.OperationalInsights/workspaces/{c.cfg('LOG_ANALYTICS')}", "2022-10-01")]
    if with_connections:
        s, b, _ = c.arm("GET", f"{c.account_id()}/connections", c.ACCOUNT_API)
        for conn in (b or {}).get("value", []) if s == 200 else []:
            if "costcontrol" in str((conn.get("properties") or {}).get("metadata", {}).get("purpose", "")).lower():
                out.append((f"connection {conn['name']}", conn["id"], c.ACCOUNT_API))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--delete", action="store_true")
    ap.add_argument("--connections", action="store_true", help="include the portal's cost-control connections")
    a = ap.parse_args()
    found = 0
    for label, path, api in items(a.connections):
        s, _, _ = c.arm("GET", path, api)
        exists = s == 200
        found += exists
        state = "exists" if exists else f"not found (HTTP {s})"
        if exists and a.delete:
            s, b, _ = c.arm("DELETE", path, api)
            for _ in range(60):
                g, _, _ = c.arm("GET", path, api)
                if g == 404:
                    break
                time.sleep(5)
            state = f"deleted (DELETE HTTP {s}, then GET {g})"
        print(f"{label:<28} {state:<34} {path.rsplit('/', 1)[-1]}", flush=True)
    print(f"REMOVE_TEST_RESOURCES={'DELETED' if a.delete else 'LISTED'} found={found}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
