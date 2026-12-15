"""Trains the intent model (6-8-1 MLP) on tools/sim_drives.py output and writes src/intent_weights.h.
The training data is simulated, not recorded.

    tools/.venv/bin/python tools/sim_drives.py && tools/.venv/bin/python tools/train_intent.py
"""
import sys
import numpy as np

H = 8
EMA = 0.5  # must match intentd.c
NAMES = ["spd", "acc", "yaw_toward", "dist", "ttm", "hfrac"]


def angdiff(a, b):
    return (a - b + 540.0) % 360.0 - 180.0


def features(spd, acc, yaw, dist, hdg, hin, hout):
    """Same arithmetic as intent_features() in src/intentd.c: keep them in step."""
    turn = angdiff(hout, hin)
    side = np.where(turn < 0, -1.0, 1.0)
    turn = np.where(np.abs(turn) < 1, side, turn)
    # before the turn zone, yaw and heading are the road's own bends, not the driver's choice
    near = dist <= 15
    return np.stack([spd, acc, np.where(near, yaw * side, 0), np.clip(dist, -20, 250),
                     np.clip(dist / np.maximum(spd, 1.0), -5, 30),
                     np.where(near, np.clip(angdiff(hdg, hin) / turn, -2, 2), 0)], axis=1)


def forward(p, x):
    h = np.tanh(x @ p["W1"].T + p["b1"])
    return h, 1 / (1 + np.exp(-(h @ p["W2"] + p["b2"])))


def train(x, y, rng, steps=6000, batch=4096, lr=0.01):
    p = {"W1": rng.normal(0, 0.5, (H, x.shape[1])), "b1": np.zeros(H), "W2": rng.normal(0, 0.5, H), "b2": np.zeros(1)}
    m = {k: np.zeros_like(v) for k, v in p.items()}
    v = {k: np.zeros_like(v) for k, v in p.items()}
    for t in range(1, steps + 1):
        i = rng.integers(0, len(x), batch)
        xb, yb = x[i], y[i]
        h, out = forward(p, xb)
        d = (out - yb) / batch               # d(logloss)/d(logit)
        dh = np.outer(d, p["W2"]) * (1 - h ** 2)
        g = {"W2": h.T @ d, "b2": np.array([d.sum()]), "W1": dh.T @ xb, "b1": dh.sum(0)}
        for k in p:
            m[k] = 0.9 * m[k] + 0.1 * g[k]
            v[k] = 0.999 * v[k] + 0.001 * g[k] ** 2
            p[k] -= lr * (m[k] / (1 - 0.9 ** t)) / (np.sqrt(v[k] / (1 - 0.999 ** t)) + 1e-8)
    return p


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "build/drives.npz"
    d = np.load(path)
    raw, drive = d["raw"].astype(np.float64), d["drive"]
    spd, acc, yaw, dist, hdg_rel, theta, y = raw.T
    # sim headings are relative to the in-heading, toward the turn; give them a random frame and side
    rng = np.random.default_rng(1)
    nd = drive.max() + 1
    hin = rng.uniform(0, 360, nd)[drive]
    side = np.where(rng.random(nd) < 0.5, -1.0, 1.0)[drive]
    hout = (hin + side * theta) % 360
    hdg = (hin + side * hdg_rel) % 360
    x = features(spd, acc, yaw * side, dist, hdg, hin, hout)
    mu, sd = x.mean(0), x.std(0) + 1e-6
    xn = (x - mu) / sd

    test = np.isin(drive, rng.permutation(nd)[: nd // 5])
    p = train(xn[~test], y[~test], np.random.default_rng(2))
    _, pt = forward(p, xn[test])
    yt, dt, dvt = y[test], dist[test], drive[test]
    for i in range(1, len(pt)):  # intentd's smoothing, so one noisy sample cannot silence Winky
        if dvt[i] == dvt[i - 1]:
            pt[i] = EMA * pt[i] + (1 - EMA) * pt[i - 1]
    before = dt > 15  # Winky only uses p_turn while a prompt can still be answered
    print(f"held-out drives: {len(np.unique(dvt))} ({len(pt)} samples). Training data is simulated.")
    print(f"held-out accuracy, 15-250 m before the maneuver: {((pt > 0.5) == yt)[before].mean():.3f}")
    print(" dist(m)   acc   p_turn turners  p_turn straight   turners<0.3  straight<0.3")
    edges = [250, 200, 150, 120, 100, 80, 60, 45, 30, 15]
    sep = None
    for hi, lo in zip(edges, edges[1:]):
        b = (dt <= hi) & (dt > lo)
        tu, st = pt[b & (yt == 1)], pt[b & (yt == 0)]
        accb = ((pt[b] > 0.5) == yt[b]).mean()
        print(f" {hi:3d}-{lo:<3d}  {accb:.3f}   {np.median(tu):.2f} (p10 {np.percentile(tu,10):.2f})"
              f"     {np.median(st):.2f} (p90 {np.percentile(st,90):.2f})      {(tu<0.3).mean():.3f}       {(st<0.3).mean():.3f}")
        if sep is None and np.median(tu) >= 0.6 and np.median(st) < 0.3:
            sep = hi
    print(f"separation (median turner >= 0.6 and median straight < 0.3) from {sep} m before the maneuver")
    # What Winky does with it: straight drivers it goes quiet for, turners it wrongly goes quiet for
    win = before & (dt < 120)
    quiet = {k: (pt[win & (dvt == k)] < 0.3).any() for k in np.unique(dvt[win])}
    lab = {k: yt[dvt == k][0] for k in quiet}
    st_q = np.mean([quiet[k] for k in quiet if lab[k] == 0])
    tu_q = np.mean([quiet[k] for k in quiet if lab[k] == 1])
    print(f"drives with smoothed p_turn < 0.3 somewhere 15-120 m out: straight {st_q:.3f} (good), turners {tu_q:.3f} (missed prompts)")

    # self-check vectors for intentd -t: raw inputs -> p from this script
    k = rng.choice(np.flatnonzero(test), 8, replace=False)
    vec = np.stack([spd[k], acc[k], yaw[k] * side[k], dist[k], hdg[k], hin[k], hout[k], forward(p, xn[k])[1]], 1)  # unsmoothed
    f = open("src/intent_weights.h", "w")
    w = lambda a: ", ".join(f"{float(v):.9g}" for v in np.ravel(a))
    f.write("/* Generated by tools/train_intent.py from simulated drives (tools/sim_drives.py).\n"
            f" * Features: {', '.join(NAMES)}. 6-8-1 MLP, tanh hidden, sigmoid out. */\n"
            f"#define INTENT_NF 6\n#define INTENT_EMA {EMA}\n#define INTENT_NH {H}\n"
            f"static const double INTENT_MU[6] = {{ {w(mu)} }};\n"
            f"static const double INTENT_SD[6] = {{ {w(sd)} }};\n"
            f"static const double INTENT_W1[{H}][6] = {{\n" +
            "".join(f"    {{ {w(r)} }},\n" for r in p["W1"]) + "};\n"
            f"static const double INTENT_B1[{H}] = {{ {w(p['b1'])} }};\n"
            f"static const double INTENT_W2[{H}] = {{ {w(p['W2'])} }};\n"
            f"static const double INTENT_B2 = {float(p['b2'][0]):.9g};\n"
            "/* spd, acc, yaw, dist, hdg, hin, hout -> p_turn, for intentd -t */\n"
            f"static const double INTENT_TEST[{len(vec)}][8] = {{\n" +
            "".join(f"    {{ {w(r)} }},\n" for r in vec) + "};\n")
    f.close()
    print("wrote src/intent_weights.h")


if __name__ == "__main__":
    main()
