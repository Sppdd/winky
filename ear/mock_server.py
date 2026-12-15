#!/usr/bin/env python3
"""Tiny stand-in for the QNX core's HTTP API (SPEC.md), for testing the ear without QNX.
Issues a new prompt every --every seconds; logs heartbeats (count per second) and intents."""
import argparse, json, time, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

S = {"phase": "idle", "lamp": "off", "prompt": None, "lamp_by": "none", "winky_on": True, "hb": 0, "last_hb": 0.0, "t0": time.monotonic()}
L = threading.Lock()


def now_ms():
    return round((time.monotonic() - S["t0"]) * 1000)


def state():
    hb_age = round((time.monotonic() - S["last_hb"]) * 1000) if S["last_hb"] else 99999
    alive = hb_age < 1000
    return {"t_ms": now_ms(), "phase": S["phase"], "lamp": S["lamp"], "lit": False, "prompt": S["prompt"], "lamp_by": S["lamp_by"], "winky_on": S["winky_on"],
                    "ear": {"alive": alive, "hb_age_ms": hb_age, "muted": False}, "mode": "voice" if alive else "quiet"}


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urlparse(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        with L:
            if u.path == "/hb":
                S["hb"] += 1
                S["last_hb"] = time.monotonic()
                body = {"ok": True}
            elif u.path == "/state":
                body = state()
            elif u.path == "/intent":
                body = intent(q)
                print(f"mock: intent {q} -> {body}", flush=True)
            else:
                self.send_error(404)
                return
        b = json.dumps(body).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


def intent(q):
    cmd, p = q.get("cmd"), S["prompt"]
    if q.get("src") == "stalk":  # the stalk always wins
        S["lamp"], S["lamp_by"] = {"left": ("L", "stalk"), "right": ("R", "stalk"), "off": ("off", "none")}[cmd]
        return {"accepted": True, "reason": "", "phase": S["phase"]}
    if S["lamp_by"] == "stalk":
        return {"accepted": False, "reason": "stalk_on", "phase": S["phase"]}
    age = int(q.get("age_ms", 0))
    if cmd == "yes":
        if S["phase"] != "prompt" or age > 1500 or now_ms() - age < p["issued_ms"]:
            return {"accepted": False, "reason": "late_rejected", "phase": S["phase"]}
        S["phase"], S["lamp"] = "on", p["side"]
    elif cmd in ("left", "right"):
        S["phase"], S["lamp"] = "on", cmd[0].upper()
    elif cmd in ("no", "cancel"):
        S["phase"], S["lamp"] = "cancelled", "off"
    else:
        return {"accepted": False, "reason": "bad cmd", "phase": S["phase"]}
    return {"accepted": True, "reason": "", "phase": S["phase"]}


def ticker(every):
    n = 0
    while True:
        time.sleep(every)
        with L:
            n += 1
            side = "R" if n % 2 else "L"
            S["prompt"] = {"id": n, "text": f"{'Right' if side == 'R' else 'Left'} turn ahead. Signal?",
                           "side": side, "issued_ms": now_ms(), "window_ms": 8000}
            S["phase"], S["lamp"] = "prompt", "off"
            print(f"mock: prompt #{n} issued; heartbeats so far {S['hb']}", flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--every", type=float, default=6.0, help="seconds between prompts")
    a = ap.parse_args()
    threading.Thread(target=ticker, args=(a.every,), daemon=True).start()
    print(f"mock: listening on http://localhost:{a.port}", flush=True)
    ThreadingHTTPServer(("127.0.0.1", a.port), H).serve_forever()
