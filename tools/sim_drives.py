"""Simulated approaches to a maneuver, for tools/train_intent.py. All of this data is simulated.

Each drive starts 250 m before a maneuver and ends 20 m past it. Turners brake (earlier or later,
softer or harder) and yaw through the turn; straight-on drivers keep speed with noise, and some
brake for traffic and speed up again. Every 100 ms we record what intentd sees from winky:
speed, acceleration, yaw rate, distance to the maneuver, heading, and the maneuver's in/out heading.

    tools/.venv/bin/python tools/sim_drives.py [n_drives] [out.npz]
"""
import sys
import numpy as np

DT = 0.1
SIM_DT = 0.02  # integrate at winky's 50 Hz, sample at intentd's 10 Hz


def route_angles(path="data/route.txt"):
    out = []
    for line in open(path, encoding="utf-8"):
        if line.startswith("M "):
            f = line.split()
            d = (float(f[5]) - float(f[4]) + 540) % 360 - 180
            out.append(abs(d))
    return out


def drive(rng, turn, theta):
    """One approach. theta: the maneuver's heading change in degrees (> 0, toward its side)."""
    v = float(np.clip(rng.normal(11.1, 1.5), 7, 15))
    v_cruise = v
    s = -250.0  # distance past the maneuver point (negative = before it)
    hdg = 0.0   # heading relative to the maneuver's in-heading, positive toward the turn's side
    road = 0.0  # slow wander of the road's own heading (curves, lane changes)
    if turn:
        v_turn = rng.uniform(3.5, 7.0)
        # late brakers exist, but most lift off well before a city turn
        d_on = rng.choice([rng.uniform(30, 55), rng.uniform(55, 160)], p=[0.2, 0.8])
        a_need = (v ** 2 - v_turn ** 2) / (2 * max(d_on - 8, 5))
        a_brk = max(a_need, rng.uniform(0.5, 3.5))
        r = rng.uniform(6, 22)                  # turn radius
        d_yaw = rng.uniform(0, 8)               # starts steering this far before the point
    else:
        traffic = rng.random() < 0.35
        t_on = rng.uniform(-220, 10)            # where a traffic slowdown starts
        v_low = rng.uniform(0.0, 8.0)
        a_tr = rng.uniform(1.0, 3.5)
        hold = rng.uniform(0, 4)
        held = 0.0
    turned = 0.0
    rows, t, next_sample = [], 0.0, 0.0
    acc_f = yaw_f = 0.0
    while s < 20:
        v0, h0 = v, hdg
        if turn:
            if -s < d_on and turned < theta:
                v = max(v_turn, v - a_brk * SIM_DT)
            elif turned >= theta:
                v = min(v_cruise, v + rng.uniform(1.0, 2.5) * SIM_DT)
            else:  # cruising like everyone else, so speed noise alone gives nothing away
                v += (v_cruise - v) * 0.3 * SIM_DT + rng.normal(0, 0.15) * np.sqrt(SIM_DT)
            if -s < d_yaw and turned < theta:
                dpsi = min(theta - turned, np.degrees(v / r) * SIM_DT)
                turned += dpsi
                hdg += dpsi
        else:
            if traffic and s > t_on and held < hold:
                v = max(v_low, v - a_tr * SIM_DT)
                if v <= v_low + 1e-6:
                    held += SIM_DT
            else:
                v += (v_cruise - v) * 0.3 * SIM_DT + rng.normal(0, 0.15) * np.sqrt(SIM_DT)
                v = min(v, v_cruise + 1.5)
            if v < 0.3 and held >= hold:
                v = 0.3
        road += rng.normal(0, 3.0) * np.sqrt(SIM_DT) - road * 0.2 * SIM_DT
        v = max(v, 0.0)
        s += v * SIM_DT
        hdg_meas = hdg + road
        # winky smooths acc and yaw over a few ticks; same here
        acc_f = 0.8 * acc_f + 0.2 * (v - v0) / SIM_DT
        yaw_f = 0.8 * yaw_f + 0.2 * (hdg - h0) / SIM_DT
        t += SIM_DT
        if t >= next_sample - 1e-9:
            next_sample += DT
            rows.append((v + rng.normal(0, 0.1), acc_f + rng.normal(0, 0.25),
                         yaw_f + rng.normal(0, 1.5), -s, hdg_meas, theta, float(turn)))
        if t > 300:
            break
    return rows


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 4000
    out = sys.argv[2] if len(sys.argv) > 2 else "build/drives.npz"
    rng = np.random.default_rng(7)
    angles = route_angles()
    rows, ids = [], []
    for k in range(n):
        # a driver following the route mostly takes its turns: deviations are the exception
        turn = rng.random() < 0.8
        theta = rng.choice(angles) if rng.random() < 0.3 else rng.uniform(15, 180)
        r = drive(rng, turn, float(theta))
        rows += r
        ids += [k] * len(r)
    a = np.array(rows, dtype=np.float32)
    np.savez_compressed(out, raw=a, drive=np.array(ids, dtype=np.int32))
    print(f"{n} simulated drives, {len(a)} samples at 10 Hz -> {out}")


if __name__ == "__main__":
    main()
