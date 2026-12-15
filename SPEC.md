# Winky: shared contract for every part

Winky is a turn-signal assistant on QNX 8.0. The route knows a turn is coming, Winky asks the
driver out loud, the driver answers in English ("yes"), and QNX switches the indicator on, keeps it
blinking at a legal rate and cancels it the moment it would lie (turn done, or the driver went
another way). **The AI listens. The driver decides. QNX keeps the promise.**

Hackathon: QNX Global Hackathon, category Automotive & Mobility, deadline 2026-12-15 14:00 ET.

## Assistant, never a replacement (overrides anything below that disagrees)

Winky is an optional feature beside the normal indicator stalk. The stalk always works and always
wins; with Winky off, stopped or crashed, the car behaves like any car.

- `GET /intent?cmd=left|right|off&src=stalk` is the physical stalk. Honoured instantly, always,
  in every phase, even when Winky is off. It sets `lamp_by="stalk"`.
- While the stalk is on, Winky never prompts and never changes the lamp. If the driver already
  signalled with the stalk before Winky's prompt for that maneuver, Winky stays quiet and logs
  `driver_signalled` (count it in `metrics.driver_signalled`): the best case, Winky not needed.
- Winky's own lamp request (`lamp_by="winky"`) is dropped the instant the stalk moves.
- Ear lost or muted → `mode="quiet"` (not "tap"): Winky stops asking out loud, the prompt still
  shows on screen, and `src=tap` still works as a screen button. Nothing else changes.
- `/cmd?a=winky_off` / `winky_on`: switch the assistant off/on (`winky_on` field in `/state`).
  Off = no prompts, no Winky lamp requests; the stalk works as always.
- New `/state` fields: `"lamp_by": "none|stalk|winky"`, `"winky_on": true`,
  `metrics.driver_signalled`. New events: `stalk_left`, `stalk_right`, `stalk_off`,
  `driver_signalled`, `winky_off`, `winky_on`.

## Phase 2 (after the core works): intent prediction AI

A small model guesses whether the driver is about to take the next turn, so Winky asks only when
it matters and stays quiet when the driver is clearly going another way.

- `intentd`: its own QNX process, low priority (15) and capped CPU, untrusted like the ear. Every
  100 ms it reads the car state (speed, deceleration, yaw rate, heading change, distance and time
  to the maneuver) and outputs `p_turn` (0..1) with a timestamp.
- Model: a small MLP or logistic regression trained on the Mac, weights exported to a C header
  and run in plain C on QNX (same pattern as Balance Bot's `tools/train_policy.c` →
  `src/policy_weights.h`). Training data: simulated drives with varied driver behaviour (turners
  brake earlier, deviators keep speed), plus real phone drives later if recorded. Say which in
  the README.
- Use: advisory only. Winky prompts when `p_turn ≥ 0.6`, stays quiet below 0.3, prompts as before
  between. A prediction older than 300 ms, or `intentd` dead, is ignored: Winky falls back to
  route-only prompting. The lamp never depends on `p_turn`.
- `/state` gains `"intent": {"p_turn": 0.82, "age_ms": 40, "alive": true}`; events
  `intent_quiet` (Winky skipped a prompt because the driver is going straight).
- Replay detail the model needs: with `deviate`, the simulated driver keeps cruising speed
  through the maneuver instead of slowing, as a real driver going straight would.

## Parts and owners (each worker touches only its own files)

| Part | Files | Runs on |
|---|---|---|
| QNX core | `src/*.c`, `src/*.h`, `Makefile`, `run.sh`, `qmora.json` | QNX 8.0 target `smart-board` (QEMU aarch64le) |
| Ear (voice) | `ear/**` | the Mac |
| Dashboard | `web/dashboard.html` (single file), `web/mock.js` | browser; served by the QNX core |
| Route (done) | `tools/make_route.py`, `data/route.json`, `data/route.txt` | generated on the Mac |

## Network

QEMU forwards only one app port: target port **8790** = host `http://localhost:8791`.
So everything goes over HTTP GET to the QNX core on 8790 (same pattern as Balance Bot's
`src/plant.c` `http()` thread, at `~/Developer/qMora/balance-bot`). All responses are JSON
(`Content-Type: application/json`, `Access-Control-Allow-Origin: *`) except `/` (HTML).

| Request | Meaning | Reply |
|---|---|---|
| `GET /` | the dashboard (file `dashboard.html` next to the program) | HTML |
| `GET /route` | `route.json` next to the program | JSON file |
| `GET /state` | live state, see below | JSON |
| `GET /intent?cmd=C&src=S&age_ms=A&conf=F&seq=N` | a driver command. `C` = `yes`, `no`, `left`, `right`, `cancel`. `S` = `voice` or `tap`. `A` = ms since the driver stopped speaking (0 for tap). | `{"accepted":true/false,"reason":"...","phase":"..."}` |
| `GET /hb?src=ear` | ear heartbeat, every 250 ms | `{"ok":true}` |
| `GET /cmd?a=ACTION` | demo controls, see below | `/state` JSON |

Demo actions (`/cmd?a=`): `play`, `pause`, `reset` (back to start), `speed&x=1..8`,
`seek&s=<metres>` (jump to 200 m before that point), `deviate` (at the next maneuver the
simulated driver goes straight instead of turning), `load_on` / `load_off` (CPU hog at a priority
below the signal logic), `ear_mute` / `ear_unmute` (QNX ignores the ear's heartbeats, as if the
voice process died).

## `/state` JSON (the dashboard and the ear both read it; keep the names)

```json
{
  "t_ms": 123456,                 // QNX monotonic clock, ms
  "playing": true, "speed_x": 2,
  "car": {"lat": 33.34, "lon": 44.40, "hdg": 220.0, "spd": 11.1, "s": 812.4, "off_route": false},
  "next": {"i": 1, "s": 983.8, "side": "R", "type": "right", "name": "...", "dist": 171.4},
  "phase": "idle",                // idle | prompt | on | cancelled | expired | rerouting
  "lamp": "off",                  // off | L | R   (what the driver asked for)
  "lit": false,                   // the lamp bulb right now (blink phase)
  "prompt": {"id": 3, "text": "Right turn ahead. Signal?", "side": "R", "issued_ms": 120000, "window_ms": 8000},
  "ear": {"alive": true, "hb_age_ms": 120, "muted": false},
  "mode": "voice",                // voice | tap  (tap when the ear is dead or muted)
  "load": false,
  "metrics": {
    "confirm_to_lamp_ms": {"last": 0.8, "max": 1.2, "n": 4},
    "cancel_ms":          {"last": 21.0, "max": 24.0, "n": 2},
    "blink_period_ms":    {"min": 666.1, "max": 667.9, "n": 50},
    "late_rejected": 1, "wrong_side_rejected": 0, "false_signal_ms": 0
  },
  "events": [ {"t_ms": 119000, "kind": "prompt", "text": "Right turn ahead. Signal?"} ]   // last 20, newest last
}
```

Event kinds: `prompt`, `confirm`, `lamp_on`, `lamp_off`, `cancel_turn_done`, `cancel_deviation`,
`cancel_driver`, `expired`, `late_rejected`, `wrong_side_rejected`, `ear_lost`, `ear_back`,
`load_on`, `load_off`, `deviate`, `reroute`.

## Signal rules (QNX core)

- **Prompt** when the car is within `max(150 m, 8 s × speed)` of the next maneuver. Text:
  "Left turn ahead. Signal?" / "Right turn ahead. Signal?" / "U-turn ahead. Signal left?".
- **Window**: a confirmation counts only if spoken after the prompt was issued
  (`receive_time − age_ms ≥ issued_ms`) and before the car is 15 m from the maneuver, and
  `age_ms ≤ 1500`. Otherwise reject as `late_rejected` and leave the lamp off: a late signal is
  worse than none.
- `yes` confirms the prompted side (rejected as `late_rejected` if no prompt is open).
  `left`/`right` is a manual request: honoured any time, because the driver is in control; if it
  contradicts the prompted side the event says so, but it still switches. `no`/`cancel` switches off.
  (`wrong_side_rejected` stays 0 for now; keep the field.)
- **Lamp**: 90 flashes per minute (UN R48 allows 60–120): period 667 ms, 50 % lit, driven by a
  periodic timer pulse in a `SCHED_FIFO` thread at the highest priority in the system's app range.
  The lamp itself is a separate process, `lampd`, owning `/dev/indicator` (write `L`, `R` or `0`,
  read the current bulb state). Only the signal process writes to it.
- **Cancel** within one control period (20 ms) when: the turn is done (passed the maneuver point
  and heading changed by more than half the maneuver's heading change); or **deviation** (passed
  the maneuver point by 10 m with heading change < 20°); or the driver says no/cancel.
  Measure `cancel_ms` from the moment the condition became true in the replay to the lamp write.
- After a deviation: `phase=rerouting` for 3 s, then continue the route from the next maneuver
  (the replay may jump the car back onto the route; the dashboard shows "Rerouting").
- **Ear lost**: no heartbeat for 1000 ms (or `ear_mute`) → `mode=tap`, event `ear_lost`; prompts
  still appear on the dashboard and `src=tap` intents work. Heartbeat back → `mode=voice`.
- **Replay**: the car follows `route.txt` at the speed profile (city 40 km/h = 11.1 m/s, slows to
  5 m/s in the 30 m around a maneuver) at 50 Hz × `speed_x`, heading from the polyline.
- **Priorities** (`SCHED_FIFO`): lamp blink 40, signal logic 35, replay 30, load hog 20, http 12.

## Ear rules (Mac)

Always listening, English only, offline, small grammar only: `yes`, `no`, `cancel`,
`signal left`, `signal right` (plus `[unk]`). Sends intents with `src=voice` and `age_ms`; sends
`/hb` every 250 ms; polls `/state` at 5–10 Hz and speaks each new `prompt.id` once with macOS `say`
(never while the mic would hear itself: pause recognition while speaking). Audio never leaves the
Mac and is never saved; only the five words are sent. Keyboard fallback in the same terminal:
`y`, `n`, `l`, `r`, `c`. Base URL default `http://localhost:8791`.

Driver-only voice: the ear checks each command's speaker against an enrolled driver voiceprint
(Vosk speaker x-vector, cosine similarity) and drops commands from anyone else (passengers,
radio). It adds `spk=<similarity>` to `/intent`; the QNX core may ignore it.

## Dashboard rules

One self-contained HTML file, no network libraries (it is served offline from QNX). Polls `/state`
at 10 Hz and `/route` once. Shows: the route map with the car and next maneuver; **Winky**, a cute
original amber character whose left or right eye winks in time with `lit` on the active side;
the prompt text; mode (voice/tap); the live metrics; the event log; buttons for every demo action
and tap buttons (Yes, No, Left, Right). `?mock=1` runs on `web/mock.js` with no server.
