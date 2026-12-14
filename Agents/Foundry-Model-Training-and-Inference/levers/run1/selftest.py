"""Offline checks of bench.py's summaries (no service call). Usage: py -3.13 selftest.py"""
import bench as b

# tokens inside the window: 100 tokens from t=10 to t=20, window 0..15 -> 50
assert abs(b.tokens_in_window({"tFirst": 10, "tEnd": 20, "completionTokens": 100}, 0, 15) - 50) < 1e-9
assert b.tokens_in_window({"tFirst": 30, "tEnd": 40, "completionTokens": 100}, 0, 15) == 0
assert b.tokens_in_window({"tFirst": None, "tEnd": 40, "completionTokens": 100}, 0, 15) == 0

recs = [{"http": 200, "tFirst": 1, "tEnd": 11, "completionTokens": 101, "tokensPerSecond": 10, "firstTokenSeconds": 1},
        {"http": 200, "tFirst": 2, "tEnd": 12, "completionTokens": 101, "tokensPerSecond": 10, "firstTokenSeconds": 2},
        {"http": 500, "tFirst": None, "tEnd": 3, "completionTokens": None}]
s = b.window_summary(recs, 0, 10, 2, 7.91)
assert s["answered"] == 2 and s["notAnswered"] == {"500": 1}, s
# tokens in 0..10: 90.9 + 80.8 = 171.7 -> 17.17 per second; 7.91 / (17.17 * 3600) * 1e6 = 127.97
assert abs(s["outputTokensPerSecondAllStreams"] - 17.2) < 0.06, s
assert abs(s["usdPerMillionOutputTokens"] - 127.97) < 0.5, s

assert b.hit({"http": 200, "promptTokens": 6000, "cachedTokens": 5984}) is True
assert b.hit({"http": 200, "promptTokens": 6000, "cachedTokens": 0}) is False
assert b.hit({"http": 200, "promptTokens": 6000, "cachedTokens": None}) is None
h = b.hit_summary([{"http": 200, "promptTokens": 6000, "cachedTokens": 5984, "firstTokenSeconds": 0.2},
                   {"http": 200, "promptTokens": 6000, "cachedTokens": 0, "firstTokenSeconds": 0.9}])
assert h["hits"] == 1 and h["withCacheInfo"] == 2 and h["firstTokenSecondsHit"] == 0.2 and h["firstTokenSecondsMiss"] == 0.9, h

hc = b.header_candidates([{"headers": {"x-pod": "a", "x-req": str(i)}} for i in range(5)] +
                         [{"headers": {"x-pod": "b", "x-req": str(i + 9)}} for i in range(5)])
assert list(hc) == ["x-pod"], hc

d1, d2 = b.document("seed-1", 8000), b.document("seed-2", 8000)
assert d1 == b.document("seed-1", 8000) and d1 != d2 and d1.split(".")[0] != d2.split(".")[0]
assert 7500 <= len(d1.split()) <= 8400, len(d1.split())  # about one token per word; usage reports the real count
p1, p2 = b.unique_prompt("t", 1, 1), b.unique_prompt("t", 1, 1)
assert p1[0]["content"][:15] != p2[0]["content"][:15]
print("SELFTEST=PASS")
