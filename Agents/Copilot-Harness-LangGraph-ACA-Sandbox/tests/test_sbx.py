"""Pure helpers of the controller (tools/sbx.py). Importing it needs no Azure package."""
import pytest

import sbx

OUTPUTS = {"foundryEndpoint": "https://contoso-ai.openai.azure.com",
           "allowHosts": ["api.frankfurter.dev", "contoso-ai.openai.azure.com", "api.frankfurter.dev"]}


def test_allow_list_puts_the_model_endpoint_first_without_repeats():
    assert sbx.allow_list(OUTPUTS) == ["contoso-ai.openai.azure.com", "api.frankfurter.dev"]
    assert sbx.allow_list({"foundryEndpoint": "https://contoso-ai.openai.azure.com"}) == ["contoso-ai.openai.azure.com"]


def test_policy_body_denies_by_default_and_allows_each_host():
    body = sbx.policy_body("Deny", sbx.allow_list(OUTPUTS))
    assert body["defaultAction"] == "Deny" and body["trafficInspection"] == "Full"
    assert [(r["name"], r["match"]["host"], r["action"]["type"]) for r in body["rules"]] == [
        ("allow-model-endpoint", "contoso-ai.openai.azure.com", "Allow"), ("allow-host-1", "api.frankfurter.dev", "Allow")]
    assert sbx.policy_body("Allow", []) == {"defaultAction": "Allow", "trafficInspection": "Full", "rules": []}


def test_parse_codes_reads_url_and_status():
    text = "https://example.com 403\nhttps://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD 200\ncurl: (28) timed out\n"
    assert sbx.parse_codes(text) == {"https://example.com": "403",
                                     "https://api.frankfurter.dev/v1/latest?base=EUR&symbols=USD": "200"}


def test_last_json_takes_the_last_json_line():
    assert sbx.last_json('noise\n{"a": 1}\n{"turn": 2, "answer": "ok"}\n') == {"turn": 2, "answer": "ok"}
    with pytest.raises(ValueError):
        sbx.last_json("no json here")


def test_continuity_tells_an_older_state_from_a_continuing_conversation():
    last = {"pid": 1326, "process_started_utc": "2026-12-01T08:36:29+00:00", "turn": 3}
    same = {"pid": 1326, "process_started_utc": "2026-12-01T08:36:29+00:00", "turns_served": 3}
    assert sbx.continuity(last, same, False, False)[0] == "continues"
    # the same process, but with fewer turns than this machine recorded
    assert sbx.continuity(last, {**same, "turns_served": 1}, False, False)[0] == "older"
    # what one resume returned while this sample was built: the process of an earlier conversation
    earlier = {"pid": 1180, "process_started_utc": "2026-12-01T08:34:40+00:00", "turns_served": 1}
    kind, sentence = sbx.continuity(last, earlier, False, False)
    assert kind == "older" and "1180" in sentence and "1326" in sentence
    # a process started later, or turns sent from another machine: not ours, and not older
    later = {"pid": 1400, "process_started_utc": "2026-12-01T09:00:00+00:00", "turns_served": 2}
    assert sbx.continuity(last, later, False, False)[0] == "other"
    assert sbx.continuity(last, {**same, "turns_served": 5}, False, False)[0] == "other"
    # --new, or a service this call had to start
    assert sbx.continuity(last, same, False, True)[0] == "new"
    assert sbx.continuity(last, {**later, "turns_served": 0}, True, False)[0] == "new"
    # nothing recorded on this machine yet
    assert sbx.continuity(None, {"pid": 9, "turns_served": 0}, False, False)[0] == "continues"
    assert sbx.continuity(None, {"pid": 9, "turns_served": 4}, False, False)[0] == "other"


def test_harness_command_passes_the_deployment_values():
    outputs = {"foundryEndpoint": "https://contoso-ai.openai.azure.com", "harnessModel": "gpt-5.5", "agentModel": "gpt-4.1-mini"}
    command = sbx.harness_command(outputs, "run")
    assert command == ("cd /root/app && /root/venv/bin/python run_once.py run --foundry https://contoso-ai.openai.azure.com "
                       "--harness-model gpt-5.5 --agent-model gpt-4.1-mini --out /root/out")
