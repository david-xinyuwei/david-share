"""What opening a new HTTPS connection to the project's host costs from this PC, and after how long a pause the
connection that the other scripts reuse is gone. Read only and free: it times sockets and GETs the project's agent
list (first entry only).

Usage: python scripts/connection_probe.py <out_dir> [--pauses 60,120,180,230,250,300,330]

Writes <out_dir>/connection_probe.jsonl:
  kind=handshake  a fresh socket, 5 times: DNS lookup, TCP connect and TLS handshake, in milliseconds
  kind=pair       a new HTTP session, 5 times: one GET that has to open a connection, one GET right after it
  kind=pause      one HTTP session per pause: a GET, the pause, another GET. new_socket tells whether the second
                  GET went out on a different local port, that is, on a newly opened connection
"""
import json
import socket
import ssl
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

import requests

from ha_call import EP, Tok, now

HOST = urlparse(EP).hostname


def handshake():
    t0 = time.perf_counter()
    ip = socket.getaddrinfo(HOST, 443, type=socket.SOCK_STREAM)[0][4][0]
    t1 = time.perf_counter()
    sock = socket.create_connection((ip, 443), timeout=30)
    t2 = time.perf_counter()
    tls = ssl.create_default_context().wrap_socket(sock, server_hostname=HOST)
    t3 = time.perf_counter()
    version = tls.version()
    tls.close()
    return {"dns_ms": round((t1 - t0) * 1000, 1), "tcp_ms": round((t2 - t1) * 1000, 1),
            "tls_ms": round((t3 - t2) * 1000, 1), "tls_version": version}


def local_ports(sess):
    """Local ports of the open sockets in the session's connection pool for the project's host."""
    pm = sess.get_adapter(EP).poolmanager
    ports = set()
    for key in pm.pools.keys():
        pool = pm.pools[key]
        if pool.host != HOST:
            continue
        for conn in list(pool.pool.queue):
            sock = getattr(conn, "sock", None)
            if sock is not None:
                try:
                    ports.add(sock.getsockname()[1])
                except OSError:
                    pass
    return ports


def get(sess, tok, url):
    before = local_ports(sess)
    rec = {"start_utc": now()}
    t0 = time.perf_counter()
    r = sess.get(url, headers={"Authorization": f"Bearer {tok.get()}"}, timeout=60)
    rec["t_s"] = round(time.perf_counter() - t0, 4)
    after = local_ports(sess)
    rec.update(status=r.status_code, new_socket=not (after & before))
    return rec


def main():
    out = Path(sys.argv[1])
    pauses = [60, 120, 180, 230, 250, 300, 330]
    if "--pauses" in sys.argv:
        pauses = [int(x) for x in sys.argv[sys.argv.index("--pauses") + 1].split(",")]
    url = f"{EP}/agents?api-version=v1&limit=1"
    out.mkdir(parents=True, exist_ok=True)
    tok = Tok()
    tok.get()  # token fetched before any timed request
    with (out / "connection_probe.jsonl").open("a", encoding="utf-8") as f:
        def write(rec):
            f.write(json.dumps(rec) + "\n")
            f.flush()

        for i in range(1, 6):
            h = handshake()
            write({"kind": "handshake", "i": i, "at_utc": now(), **h})
            print(f"{now()} handshake {i}: dns={h['dns_ms']} ms tcp={h['tcp_ms']} ms tls={h['tls_ms']} ms", flush=True)
            time.sleep(1)
        for i in range(1, 6):
            sess = requests.Session()
            first, second = get(sess, tok, url), get(sess, tok, url)
            sess.close()
            write({"kind": "pair", "i": i, "first": first, "second": second})
            print(f"{now()} pair {i}: first {first['t_s']} s (new socket {first['new_socket']}), "
                  f"second {second['t_s']} s (new socket {second['new_socket']})", flush=True)
            time.sleep(1)
        # One session per pause, all started together, so the longest pause sets the wall time.
        sessions = []
        for p in sorted(pauses):
            sess = requests.Session()
            before = get(sess, tok, url)
            sessions.append((p, sess, before, time.monotonic()))
        for p, sess, before, ended in sessions:
            time.sleep(max(0.0, ended + p - time.monotonic()))
            idle = round(time.monotonic() - ended, 1)
            after = get(sess, tok, url)
            sess.close()
            write({"kind": "pause", "pause_s": p, "idle_s": idle, "before": before, "after": after})
            print(f"{now()} pause {p} s (idle {idle} s): next GET {after['t_s']} s, new socket {after['new_socket']}",
                  flush=True)
    print(f"{now()} DONE {out / 'connection_probe.jsonl'}", flush=True)


if __name__ == "__main__":
    main()
