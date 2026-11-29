"""Create what a cost control needs for alerts and usage data (Learn, "Create and manage cost controls", Prerequisites).

    python scripts/setup_alert_path.py           # create, or update to the same settings
    python scripts/setup_alert_path.py --check   # then send one test event through the path and read it back

In ALERT_RESOURCE_GROUP (default AZURE_RESOURCE_GROUP; created when missing), region ALERT_LOCATION (default: the
region of the Foundry resource):
1 Log Analytics workspace LOG_ANALYTICS and workspace-based Application Insights APPINSIGHTS, for "Usage data".
2 Event Grid custom topic EVENTGRID_TOPIC with the CloudEvents v1.0 input schema and key authentication allowed (Learn
  requires both), and a system-assigned identity.
3 Service Bus namespace SERVICEBUS_NAMESPACE (Basic) with the queue SERVICEBUS_QUEUE (default costcontrol-alerts).
4 The role Azure Service Bus Data Sender for the topic's identity, and an event subscription that delivers the event
  type costControl.alert to the queue with that identity. Delivery with the namespace's keys fails when a policy turns
  off local authentication on the namespace, as it did in our test (every delivery: Unauthorized).
5 The role Azure Service Bus Data Receiver for the signed-in user, so that read_alerts.py can read the queue.
Nothing here bills by the hour: the workspace bills per ingested GB, the topic and the namespace per operation.
The result is saved to out/setup_alert_path.json.
"""
import argparse
import datetime as dt
import json
import sys
import time
import uuid

import common as c
import read_alerts

SENDER = "69a216fc-b8fb-44d8-bc22-1f3c2cd27a39"    # Azure Service Bus Data Sender
RECEIVER = "4f6d3b9b-027b-4f4c-9142-0e5a2a2247e0"  # Azure Service Bus Data Receiver


def assign(scope, role, principal, kind):
    """Create a role assignment with a stable name; returns True when it was created now."""
    name = uuid.uuid5(uuid.NAMESPACE_URL, scope + principal + role)
    body = {"properties": {"roleDefinitionId": f"/subscriptions/{c.cfg('AZURE_SUBSCRIPTION_ID')}/providers/"
                           f"Microsoft.Authorization/roleDefinitions/{role}", "principalId": principal,
                           "principalType": kind}}
    for _ in range(8):
        s, b, _ = c.arm("PUT", f"{scope}/providers/Microsoft.Authorization/roleAssignments/{name}", "2022-04-01", body)
        if s in (200, 201):
            return True
        if "RoleAssignmentExists" in str(b):
            return False
        time.sleep(10)  # a new identity can take a few seconds to appear (PrincipalNotFound)
    raise SystemExit(f"role assignment on {scope.rsplit('/', 1)[-1]} failed: {str(b)[:400]}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="publish one test event and read it from the queue")
    ap.add_argument("--check-wait", type=int, default=900, help="seconds to wait for the test event")
    a = ap.parse_args()
    group = c.cfg("ALERT_RESOURCE_GROUP", c.cfg("AZURE_RESOURCE_GROUP"))
    location = c.cfg("ALERT_LOCATION", "") or c.account()["location"]
    rg = c.rg_id(group)
    out = {"time": c.utcnow().isoformat(timespec="seconds"), "resource_group": group, "location": location}

    s, _, _ = c.arm("GET", rg, "2021-04-01")
    if s == 404:
        s, b, _ = c.arm("PUT", rg, "2021-04-01", {"location": location})
        print(f"resource group {group}: created (HTTP {s})", flush=True)

    law_id = f"{rg}/providers/Microsoft.OperationalInsights/workspaces/{c.cfg('LOG_ANALYTICS')}"
    c.put_and_wait(law_id, "2022-10-01", {"location": location,
                   "properties": {"sku": {"name": "PerGB2018"}, "retentionInDays": 30}}, "Log Analytics workspace")
    appi_id = f"{rg}/providers/Microsoft.Insights/components/{c.cfg('APPINSIGHTS')}"
    c.put_and_wait(appi_id, "2020-02-02", {"location": location, "kind": "web", "properties": {
        "Application_Type": "web", "WorkspaceResourceId": law_id, "IngestionMode": "LogAnalytics"}}, "Application Insights")

    topic_id = f"{rg}/providers/Microsoft.EventGrid/topics/{c.cfg('EVENTGRID_TOPIC')}"
    topic = c.put_and_wait(topic_id, c.EVENTGRID_API, {"location": location, "identity": {"type": "SystemAssigned"},
                           "properties": {"inputSchema": "CloudEventSchemaV1_0", "disableLocalAuth": False,
                                          "publicNetworkAccess": "Enabled"}}, "Event Grid topic")
    principal = (topic.get("identity") or {}).get("principalId")
    if not principal:
        raise SystemExit("the topic has no system-assigned identity")

    ns_id = f"{rg}/providers/Microsoft.ServiceBus/namespaces/{c.cfg('SERVICEBUS_NAMESPACE')}"
    c.put_and_wait(ns_id, c.SERVICEBUS_API, {"location": location, "sku": {"name": "Basic", "tier": "Basic"},
                   "properties": {"publicNetworkAccess": "Enabled"}}, "Service Bus namespace")
    queue_id = f"{ns_id}/queues/{c.cfg('SERVICEBUS_QUEUE', 'costcontrol-alerts')}"
    s, b, _ = c.arm("PUT", queue_id, c.SERVICEBUS_API, {"properties": {"defaultMessageTimeToLive": "P7D"}})
    if s not in (200, 201):
        raise SystemExit(f"queue: PUT HTTP {s} {str(b)[:300]}")
    print("Service Bus queue: ready", flush=True)

    if assign(ns_id, SENDER, principal, "ServicePrincipal"):
        print("role Azure Service Bus Data Sender for the topic's identity: created; waiting 60 s", flush=True)
        time.sleep(60)
    sub_id = f"{topic_id}/eventSubscriptions/{c.cfg('EVENT_SUBSCRIPTION', 'costcontrol-to-queue')}"
    sub = c.put_and_wait(sub_id, c.EVENTGRID_API, {"properties": {
        "deliveryWithResourceIdentity": {"identity": {"type": "SystemAssigned"}, "destination": {
            "endpointType": "ServiceBusQueue", "properties": {"resourceId": queue_id}}},
        "filter": {"includedEventTypes": ["costControl.alert"]},
        "eventDeliverySchema": "CloudEventSchemaV1_0"}}, "event subscription (identity delivery)")

    s, me, _, _ = c.http("GET", "https://graph.microsoft.com/v1.0/me?$select=id", "https://graph.microsoft.com")
    if s != 200 or not (me or {}).get("id"):
        raise SystemExit(f"signed-in user: HTTP {s}")
    created = assign(ns_id, RECEIVER, me["id"], "User")
    print(f"role Azure Service Bus Data Receiver for you: {'created' if created else 'already there'}", flush=True)

    out.update({"log_analytics": law_id, "app_insights": appi_id, "topic": topic_id, "service_bus": ns_id,
                "queue": queue_id, "event_subscription": sub_id,
                "topic_settings": {k: topic.get("properties", {}).get(k) for k in ("inputSchema", "disableLocalAuth")},
                "event_subscription_state": sub.get("properties", {}).get("provisioningState")})
    print(f"\nIn the Foundry portal, when you create the cost control:\n  Send alert -> Azure Event Grid topic: "
          f"{c.cfg('EVENTGRID_TOPIC')}\n  Usage data -> Application Insights: {c.cfg('APPINSIGHTS')}", flush=True)

    if a.check:
        s, keys, _ = c.arm("POST", f"{topic_id}/listKeys", c.EVENTGRID_API)
        event_id = str(uuid.uuid4())
        event = {"specversion": "1.0", "type": "costControl.alert", "source": "setup_alert_path.py", "id": event_id,
                 "time": dt.datetime.now(dt.timezone.utc).isoformat(), "subject": "setup check, not a Foundry alert",
                 "datacontenttype": "application/json", "data": {"note": "test event of setup_alert_path.py --check"}}
        s, b, _, _ = c.http("POST", topic.get("properties", {}).get("endpoint"), None, raw_body=json.dumps([event]).encode(),
                            headers={"aeg-sas-key": (keys or {}).get("key1", ""),
                                     "Content-Type": "application/cloudevents-batch+json; charset=utf-8"})
        published = c.utcnow()
        print(f"\ncheck: test event published to the topic: HTTP {s}", flush=True)
        found, waited = None, 0
        while not found and waited < a.check_wait:
            events = read_alerts.read_queue(wait_s=60, quiet_s=10)
            for e in events:
                c.append_jsonl("setup_check_events.jsonl", e)
                if isinstance(e["event"], dict) and e["event"].get("id") == event_id:
                    found = e
            waited = (c.utcnow() - published).total_seconds()
            if not found:
                print(f"check: not in the queue yet after {waited:.0f} s", flush=True)
        out["check"] = {"published_utc": published.isoformat(timespec="seconds"), "status": s,
                        "received_utc": found["received_utc"] if found else None,
                        "result": "PASS" if found else "FAIL"}
        print(f"SETUP_CHECK={out['check']['result']} (published {out['check']['published_utc']}, "
              f"read {out['check']['received_utc']})", flush=True)
    c.save("setup_alert_path.json", out)
    return 0 if out.get("check", {}).get("result", "PASS") == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
