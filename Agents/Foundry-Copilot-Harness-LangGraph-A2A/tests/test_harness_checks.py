"""Offline tests of the checks in tools/harness.py, on a harness response and container log recorded by infra/verify.ps1
(tests/data, trimmed to the fields the checks read)."""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

try:
    import pytest
except ImportError:  # allow unittest discovery without pytest installed
    class _PytestStub:
        @staticmethod
        def fixture(fn):
            return fn

    pytest = _PytestStub()

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import harness  # noqa: E402

DATA = ROOT / "tests" / "data"


@pytest.fixture
def response() -> dict:
    return json.loads((DATA / "harness_response.json").read_text(encoding="utf-8"))["response"]


@pytest.fixture
def records() -> list[dict]:
    return harness.log_records((DATA / "container_log.txt").read_text(encoding="utf-8"))


def results(checks: list[dict]) -> dict[str, str]:
    return {c["name"]: c["status"] for c in checks}


def test_recorded_response_passes_every_check(response, records):
    checks = harness.check_response(response, records)
    assert len(checks) == 6
    assert all(c["status"] == "PASS" for c in checks), checks


def test_a2a_call_is_read_from_the_mcp_call_item(response):
    calls = harness.a2a_calls(response)
    assert len(calls) == 1
    assert calls[0]["name"].endswith("___SendMessage") and calls[0]["status"] == "completed"
    assert calls[0]["sent"] and harness.DATE.search(calls[0]["received"])


def test_rate_that_fx_desk_never_sent_fails(response, records):
    usd = next(r for r in harness.csv_rows(harness.final_text(response)) if r["currency"] == "USD")
    old, new = f"USD,{usd['rate']},", "USD,9.9999,"
    for item in response["output"]:
        for c in item.get("content") or []:
            c["text"] = c["text"].replace(old, new)
        if item["type"] == "shell_call_output":
            for part in item["output"]:
                part["stdout"] = part["stdout"].replace(old, new)
    checks = harness.check_response(response, records)
    failed = [c for c in checks if c["status"] == "FAIL"]
    assert [c["name"] for c in failed] == ["every rate, amount and date in the file comes from the A2A answer"]
    assert "USD rate 9.9999" in failed[0]["detail"]


def test_without_an_a2a_call_the_checks_fail(response):
    response["output"] = [o for o in response["output"] if o["type"] != "mcp_call"]
    got = results(harness.check_response(response))
    assert got["harness called FX Desk through the A2A tool"] == "FAIL"
    assert got["FX Desk answered with a rate date"] == "FAIL"
    assert got["every rate, amount and date in the file comes from the A2A answer"] == "FAIL"


def test_a_failed_a2a_call_does_not_count(response):
    for o in response["output"]:
        if o["type"] == "mcp_call":
            o["status"] = "failed"
    assert results(harness.check_response(response))["harness called FX Desk through the A2A tool"] == "FAIL"


def test_container_record_of_another_call_fails(response, records):
    for r in records:
        r["answer"] = "EUR 1 converts to USD 1.10."
    assert results(harness.check_response(response, records))["the container logged the same A2A call"] == "FAIL"


def test_without_container_records_the_log_check_is_skipped(response):
    assert len(harness.check_response(response)) == 5


def test_numbers_and_dates_in_free_text():
    assert {Decimal("1314840.00"), Decimal("1.0957"), Decimal("7.2912")} <= harness.numbers_in(
        "USD 1,314,840.00 at 1.0957,7.2912")
    assert harness.DATE.findall("根据2026-11-27的欧洲央行参考汇率") == ["2026-11-27"]
    assert harness.csv_rows("x\ncurrency,rate,amount,rate_date\nUSD,1.0957,1314840.00,2026-11-27\n```") == [
        {"currency": "USD", "rate": "1.0957", "amount": "1314840.00", "rate_date": "2026-11-27"}]


def test_file_rows_are_found_in_the_shell_output_when_the_answer_omits_them(response):
    for item in response["output"]:
        for c in item.get("content") or []:
            c["text"] = c["text"].replace(harness.CSV_HEADER, "(table omitted)")
    assert harness.csv_rows(harness.final_text(response)) == []
    got = harness.check_response(response)
    assert {c["name"]: c["status"] for c in got}["file printed with USD and CNY rows"] == "PASS"
