| Measurement (median, min–max in brackets) | Client in Beijing (laptop) | Client in East Asia (a sandbox) | Runs (laptop + East Asia) |
|---|---|---|---|
| New: create call returns (sandbox already Running) | 0.88 s (0.81–1.16) | 0.82 s (0.72–1.47) | 10 + 10 |
| New: create → first command done | 1.23 s (1.13–1.50) | 0.92 s (0.81–1.56) | 10 + 10 |
| Resume, Memory mode → Running | 0.58 s (0.54–0.87) | 0.39 s (0.33–0.46) | 10 + 10 |
| Resume, Memory mode → first command | 0.76 s (0.72–1.06) | 0.44 s (0.38–0.54) | 10 + 10 |
| Stop, Memory mode (memory + disk snapshot) | 1.75 s (1.62–3.22) | 1.44 s (1.38–2.46) | 10 + 10 |
| Resume, Disk mode → Running (guest reboots) | 0.97 s (0.91–0.99) | 0.76 s (0.71–0.83) | 10 + 10 |
| Fork 10 from one snapshot (first restore after the snapshot): create call each | 3.58 s (3.43–3.76) | 0.62 s (0.38–1.45) | 10 + 10 |
| Fork 25 from the same snapshot: create call each | 0.54 s (0.41–1.54) | 0.52 s (0.31–1.67) | 25 + 25 |
| HTTP request to a stopped sandbox → response | 0.81 s (0.66–1.33) | not measured | 10 + 0 |

| Burst (client in East Asia, tier XS) | Burst size: 10 | Burst size: 100 | Burst size: 1,000 |
|---|---|---|---|
| All Running after | 1.05 s | 4.02 s | 29.68 s |
| Create call per sandbox (median) | 0.79 s | 0.77 s | 0.76 s |
| Returned within 1 s | 10/10 | 92/100 | 889/1000 |
| All create requests sent within | 0.3 s | 2.8 s | 28.5 s |
| Failed / HTTP 429 retries | 0 / 0 | 0 / 0 | 0 / 0 |
| Delete all took | 2.0 s | 3.3 s | 29.0 s |
