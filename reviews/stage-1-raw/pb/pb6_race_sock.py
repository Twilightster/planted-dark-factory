"""PB6 check, tightest race a client can make: same 1000-deployment setup as pb6_race_big.py,
then for each of days 1..10, 20 connections each send a full POST /plans except the last body
byte; after all 20 are waiting inside the server, the last bytes go out together."""
import json, os, socket, sys, threading
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import h1
from h1 import call, reset, rel, adv, key
host, port = h1.B.split("//")[1].split(":"); port = int(port)
N = 1000
reset(deps=[{"deployment_id": f"d{i:04d}", "team_id": "t1", "criticality": 1 + i % 5, "windows": [0, 1, 2, 3, 4, 5, 6]} for i in range(N)])
for p in ("pa", "pb", "pc"):
    rel(p, "1.0.0"); rel(p, "2.0.0")
for i in range(N):
    call("POST", f"/deployments/d{i:04d}/scans", {"day": 0, "packages": [{"package": p, "version": "1.0.0"} for p in ("pa", "pb", "pc")]}, "S", key())
for a in range(10):
    adv(f"A{a}", ("pa", "pb", "pc")[a % 3], [{"introduced": None, "fixed": "2.0.0"}], sev=10 * a)
bad = 0
for day in range(1, 11):
    socks = []
    for i in range(20):
        body = json.dumps({"day": day, "slots": 1000}).encode()
        head = (f"POST /plans HTTP/1.1\r\nHost: x\r\nAuthorization: Bearer O\r\nIdempotency-Key: s{day}-{i}\r\n"
                f"Content-Type: application/json\r\nContent-Length: {len(body)}\r\nConnection: close\r\n\r\n").encode()
        s = socket.create_connection((host, port), timeout=10); s.sendall(head + body[:-1]); socks.append((s, body[-1:]))
    import time; time.sleep(0.5)
    bar = threading.Barrier(20); out = [None] * 20
    def go(i):
        s, last = socks[i]; bar.wait(); s.sendall(last)
        data = b""
        while True:
            c = s.recv(65536)
            if not c: break
            data += c
        out[i] = int(data.split(b" ", 2)[1]) if data else None; s.close()
    ts = [threading.Thread(target=go, args=(i,)) for i in range(20)]
    [t.start() for t in ts]; [t.join(30) for t in ts]
    n201 = out.count(201); bad += n201 != 1
    print(f"day {day}: {n201} x 201, statuses {sorted(x for x in out if x)}", flush=True)
print(f"DAYS WITH MORE THAN ONE 201: {bad} of 10")
