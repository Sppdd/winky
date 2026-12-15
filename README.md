# Winky

**A turn-signal assistant on QNX 8.0.** The route knows a turn is coming, so Winky asks one
short question: "Right turn ahead. Signal?" The driver says "yes", or uses the stalk as always.
QNX switches the indicator on, blinks it at a legal 90 flashes a minute, and cancels it the
moment it would mislead: the turn is done, or the driver went straight on. Winky is an
assistant, never a replacement. The stalk always wins, and with Winky off the car is a normal car.

**The AI listens. The driver decides. QNX keeps the promise.**

**Project page:** https://sppdd.github.io/winky/ (demo video, and a practice dashboard that runs in the browser)

![The driver view on the live QNX target: Winky winks right in time with the lamp, the right arrow is lit, the bubble says "Signalling right. It goes off after the turn.", and the navigation tile shows a right turn in 113 m, "Likely turning · 74%"](docs/screenshot.jpg)

## How it works

1. **The route asks.** A real 10.4 km drive in Baghdad replays on QNX; near each turn Winky asks one yes/no question.
2. **The driver answers.** Offline speech, five phrases, the driver's voice only, or the stalk. Untrusted AI, advisory only.
3. **QNX keeps the promise.** Real-time threads switch the lamp in under 0.1 ms, hold the blink rate under full CPU load, and cancel a signal that no longer tells the truth.

## Why QNX

A turn signal is a promise to everyone around the car. A late signal, a signal left on after
the turn, or a signal for a turn the driver did not take is worse than none. So the part that
keeps the promise must not depend on the parts that guess:

- **The highest-priority ready thread always runs.** The blink and the signal logic sit above
  everything else, so a busy CPU cannot stretch the blink or delay a cancel. Measured with every
  core loaded: blink period 666.9–667.9 ms (target 666.7).
- **The AI runs in its own processes, at low priority.** Speech, speaker check and intent
  prediction can crash, stall or be wrong. Winky notices within a heartbeat, falls back, and the
  lamp keeps working.
- **The lamp is a resource manager.** `/dev/indicator` admits one writer. A bug or a stray
  script cannot fake a signal: `echo R1 > /dev/indicator` gets "Resource busy".
- **Message passing carries priority.** A driver's "yes" arrives from a priority-12 network
  thread and is handled at 35; the blink thread's writes are served by `lampd` at 40.

The cars QNX already runs in have exactly this mix: a cockpit with voice and AI features on the
same processor as functions that must not slip. Winky is a small, complete example of keeping
them apart.

## The problem

- Drivers skip the turn signal often. One SAE study estimated they fail to signal on about 25%
  of turns and 48% of lane changes (Ponziani, SAE 2012-01-0261; the author sells a signalling
  product, so treat the numbers as an estimate).
- Voice assistants distract. AAA and the University of Utah (2015) found that distraction
  lingers for up to 27 seconds after a voice command. So Winky never holds a conversation: one
  question, one word back, and only when a turn is coming.

## What the driver sees and does

The dashboard (`web/dashboard.html`) is an instrument cluster: speed, the two arrows, the next
turn, and Winky, an amber character whose eye winks in time with the lamp.

| Situation | What happens |
|---|---|
| A turn is coming | Winky asks out loud and on screen: "Right turn ahead. Signal?" |
| Driver says "yes" | The arrow blinks; it goes off by itself when the turn is done |
| A passenger says "yes" | Ignored: the voice does not match the enrolled driver |
| Driver says "yes" too late (more than 1.5 s ago, or within 15 m of the turn) | Refused. A late signal is worse than none |
| Driver flicks the stalk, either way, at any time | The lamp follows at once. Winky lets go and never touches a lamp the stalk set |
| Driver already signalled before Winky asked | Winky stays quiet: the best case, it was not needed |
| Driver goes straight instead of turning | The lamp goes off as soon as that is clear, then "Rerouting" |
| The intent AI thinks the driver is going straight | Winky withdraws its question (or never asks). A "yes" to a withdrawn question still counts: the driver overrules the AI. "Signal right" and the stalk work any time |
| The voice process dies or is muted | Quiet mode: the question still shows on screen, nothing else changes |
| Winky switched off | No questions, no Winky lamps. The stalk works as always |

## The AI: three untrusted helpers

None of them can switch the lamp. They can only suggest; the QNX core checks every suggestion.

**1. Offline speech recognition** (`ear/ear.py`, on the Mac). Vosk with a closed grammar: *yes*,
*no*, *cancel*, *signal left*, *signal right*, plus a few accent variants ("left" alone, "turn
right"). Anything else is ignored. Audio is recognised in memory, never saved, never sent; only
the command word goes to QNX, with how many milliseconds ago it was spoken. It runs on the Mac
because the QEMU target has no microphone.

**2. Driver-only voice** (`ear/ear.py`). Vosk speaker x-vectors, one averaged voiceprint per
phrase (a one-word x-vector depends on the word as much as on the voice). Tested with synthetic
macOS voices only: the enrolled voice scored 0.95–0.98, other voices 0.10–0.68; threshold 0.75.
Real people vary more, so the threshold must be tuned in a car with a real driver and passenger.

**3. Intent prediction** (`src/intentd.c`, on QNX). A 6-8-1 neural network (MLP) guesses whether
the driver is about to take the next turn, from speed, deceleration, yaw rate, distance and time
to the turn, and heading change. It was trained on **4000 simulated approaches, not real
drives** (`tools/sim_drives.py`: turners brake earlier or later, straight drivers keep speed or
slow for traffic), then exported to a C header and run in its own QNX process at priority 15.

- It separates turners from straight drivers about 45 m before the turn.
- Held-out accuracy 0.855 from 250 m to 15 m out (always guessing "turn": 0.80), 0.98 at 30–15 m.
- Winky goes quiet correctly for 94.9% of straight drivers, and wrongly for 5.6% of turners.
- Winky uses it only to stay quiet (p_turn < 0.3). A prediction older than 300 ms, or a dead
  `intentd`, is ignored: Winky falls back to asking on the route alone. The lamp never depends on it.

## QNX design

```
                         QNX 8.0 target (QEMU aarch64le, 8 CPUs)
 ┌───────────────────────────────────────────────────────────────────────┐
 │ winky (all threads SCHED_FIFO)                                        │
 │   blink   40 ◀── periodic timer pulse, 333.5 ms half period           │
 │      │ write("L1"/"L0") ──────────────────────▶ lampd: /dev/indicator │
 │   logic   35 ◀── replay tick pulses                (resource manager, │
 │      ▲          driver commands by MsgSend on       one writer only)  │
 │      │          a _NTO_CHF_FIXED_PRIORITY channel                     │
 │   replay  30    moves the car along route.txt, 50 Hz                  │
 │   hog     20    one per CPU, only when "Load on" (demo load)          │
 │   intent  15 ◀── MsgReceive/MsgReply only ◀── MsgSend ── intentd (15) │
 │      │          disconnect pulse = AI dead      name_open("winky"),   │
 │      │                                          MLP every 100 ms      │
 │   http    12    port 8790: /state /intent /hb /cmd /route /           │
 └──────┼────────────────────────────────────────────────────────────────┘
        │ QEMU forwards Mac :8791 → target :8790
 ┌──────┴──────────────────────────── Mac ───────────────────────────────┐
 │ browser: dashboard (driver view, E = engineer view)                   │
 │ ear: microphone → Vosk (5 phrases) → speaker check → GET /intent      │
 │      heartbeat every 250 ms, speaks each new prompt with `say`        │
 └───────────────────────────────────────────────────────────────────────┘
```

- **`lampd`** is the lamp: a resource manager that owns `/dev/indicator`. It does not blink
  by itself; `winky` drives each half period. Its `io_open` refuses a second writer with `EBUSY`.
  Its receive thread runs at the writer's priority, so the blink is served at 40, not at 10.
- **`winky`** is the signal core. Every timestamp that matters is a `ClockCycles()` count:
  *confirm → lamp* runs from the moment the HTTP request is read to the moment `lampd` has taken
  the write; *cancel* runs from the replay tick in which the cancel condition became true.
- **The logic thread never waits on the AI.** `intentd` is the client: it asks for the car state
  and sends back `p_turn`. `winky`'s intent thread only receives and replies. When `intentd`
  dies, the kernel's disconnect pulse marks it dead at once.
- **`intentd`** connects with `name_open("winky")`, runs every 100 ms on an absolute
  `clock_nanosleep`, and reconnects by itself when `winky` restarts. `intentd -t` checks the C
  network against the Python one on 8 stored vectors (`run.sh` runs it on every start).

### Where QNX 8.0 is used

| What | QNX APIs | File |
|---|---|---|
| The lamp as a device, one writer | Resource manager: `resmgr_attach`, `iofunc_func_init`, custom `io_open` (`EBUSY` when `attr.wcount > 0`), `io_write`, `io_read` | [`src/lampd.c`](src/lampd.c) |
| 90 flashes a minute | `ChannelCreate(_NTO_CHF_PRIVATE)`, `SIGEV_PULSE_INIT` at priority 40, `timer_create` / `timer_settime`, `MsgReceivePulse` | [`src/winky.c`](src/winky.c) `blink()`, `lamp_set_locked()` |
| Driver command handled at 35, not 12 | `ChannelCreate(_NTO_CHF_FIXED_PRIORITY)`, `ConnectAttach(..., _NTO_SIDE_CHANNEL, ...)`, `MsgSend` / `MsgReceive` / `MsgReply` | [`src/winky.c`](src/winky.c) `main()`, `logic()`, `intent()` |
| 50 Hz replay and control tick | Timer pulse at 30, `MsgSendPulse` to the logic channel | [`src/winky.c`](src/winky.c) `replay()` |
| AI process, never waited on | `name_attach` / `name_open`, `_PULSE_CODE_DISCONNECT`, `clock_nanosleep(TIMER_ABSTIME)` | [`src/winky.c`](src/winky.c) `intent_srv()`, [`src/intentd.c`](src/intentd.c) `main()`, [`src/intent.h`](src/intent.h) |
| Priorities | `SCHED_FIFO` threads with `PTHREAD_EXPLICIT_SCHED`; priority-inheriting mutex for shared state | [`src/winky.c`](src/winky.c) `start()` |
| Timing | `ClockCycles()`, `SYSPAGE_ENTRY(qtime)->cycles_per_sec` | [`src/winky.c`](src/winky.c) `cc_ms()` |
| Demo load on every core | `_syspage_ptr->num_cpu` busy threads at 20 | [`src/winky.c`](src/winky.c) `hog()` |

## Measured on QNX 8.0

On the `smart-board` target: QNX 8.0 in QEMU on an Apple-silicon Mac, 8 CPUs. These are virtual
machine numbers; compare them with each other, not with real hardware.

| Measure | Result |
|---|---|
| Confirm → lamp on | 0.02–0.07 ms |
| Turn done → lamp off | 0.03 ms |
| Went straight → lamp off | 0.02–0.06 ms |
| Stalk takes over from Winky | 0.07 ms |
| Blink period, no load (target 666.7 ms) | 666.9–668.0 ms |
| Blink period, every core loaded at priority 20 (85% of 800% CPU) | 666.9–667.9 ms |
| `intentd` CPU use | about 0.03% |
| Age of the prediction Winky uses | 0–99 ms |

| Fault (`tools/fault_demo.sh`) | Result |
|---|---|
| A "yes" spoken 5 s ago | Refused: `spoken too long ago` |
| Voice process dies | Quiet mode within about 1.5 s; nothing else changes |
| `slay intentd` | `alive=false`; Winky asks on the route alone; reconnects when restarted |
| Stalk moved while Winky's lamp is on | The stalk wins at once |
| Voice "no" while the stalk holds the lamp | Refused: `the stalk has the indicator` |
| Winky switched off | The stalk still works |
| `echo R1 > /dev/indicator` from a shell | `sh: cannot create /dev/indicator: Resource busy` |

## Build and run

**Tested with:** QNX SDP 8.0 (free QNX Everywhere license) · target **QEMU, aarch64le, 8 CPUs**
(qMora's `smart-board` target) · toolchain **`qcc -Vgcc_ntoaarch64le`** from the SDP ·
the ear on macOS with Python 3.11 and Vosk.

### On a Mac with qMora

QNX SDP 8.0 has no macOS host tools. Winky was built with
[qMora](https://github.com/crjstobal/qmora), an independent open-source app that runs the SDP's
`qcc` in a Linux container and QNX targets in QEMU. qMora is not part of this project.

1. Copy this folder to `~/Developer/qMora/winky` and press **Run** in qMora's Projects page
   (or call `run_project` on project `winky` from its MCP server). qMora runs `make`, copies the
   files listed in `qmora.json` (`winky`, `lampd`, `intentd`, `dashboard.html`, `route.json`,
   `route.txt`) to `/data/home/root/qmora/winky` on the target and runs `run.sh` there.
   `run.sh` stops Balance Bot's `plant` if it is running, because it also uses port 8790.
2. Open **http://localhost:8791/** (QEMU forwards the Mac's 8791 to the target's 8790).
   Press **E** or the **QNX** button for the engineer view: live metrics, the intent AI,
   the event log and the demo controls.
3. Start the ear (see [`ear/README.md`](ear/README.md) for setup and the microphone permission):

   ```sh
   cd ear
   ./run.sh --enroll   # once: say each of the five phrases 3 times
   ./run.sh            # listen; talks to http://localhost:8791
   ```

   Without a microphone, `./run.sh --no-mic` still speaks the prompts and takes keys:
   `y` `n` `l` `r` `c` (screen tap) and `a` `d` `s` (stalk left / right / off).

### Any host with QNX SDP 8.0 (Linux or Windows)

```sh
source ~/qnx800/qnxsdp-env.sh
make                                   # build/aarch64le/{winky,lampd,intentd,dashboard.html,route.*}
scp build/aarch64le/* run.sh root@<target>:/tmp/winky/
ssh root@<target> 'cd /tmp/winky && sh run.sh'
```

Open `http://<target>:8790/` and start the ear with `./run.sh --url http://<target>:8790`.
`run.sh` must run as root: `lampd` registers `/dev/indicator` and `winky` raises thread
priorities. It starts everything in the background and returns; run it again to restart.

### Without QNX: practice mode

The dashboard has a built-in simulation that walks through every state:

```sh
python3 -m http.server 8793            # in the project root
```

then open http://localhost:8793/web/dashboard.html?mock=1.

### Fault scenarios

```sh
tools/fault_demo.sh                    # against http://localhost:8791; fakes the ear's heartbeat
```

It runs seven scenarios (normal turn, deviation, late yes, stalk takeover, ear dies, CPU load,
Winky off) and prints what QNX measured. To see the AI fall back, on the target:
`slay intentd`, watch the engineer view, then
`cd /data/home/root/qmora/winky && nohup ./intentd > intentd.log 2>&1 &`.

From the Mac, qMora's target shell is `ssh -p 2222 -i ~/.qmora/ssh/id_ed25519 root@localhost`
(2222 for the first target).

### Retrain the intent model

```sh
uv venv tools/.venv && uv pip install --python tools/.venv/bin/python numpy
tools/.venv/bin/python tools/sim_drives.py      # 4000 simulated approaches -> build/drives.npz
tools/.venv/bin/python tools/train_intent.py    # prints the held-out results, writes src/intent_weights.h
```

Run both from the project root, then rebuild. `run.sh` checks the new C model against Python
(`intentd -t`).

### HTTP API

`winky` serves everything on port 8790: `/` (dashboard), `/route`, `/state` (JSON),
`/intent?cmd=yes|no|left|right|cancel&src=voice|tap|stalk&age_ms=N`, `/hb?src=ear`, and
`/cmd?a=play|pause|reset|speed&x=N|seek&s=METRES|deviate|load_on|load_off|ear_mute|ear_unmute|winky_on|winky_off|clear` (`clear` resets the metrics).
[`SPEC.md`](SPEC.md) has the full contract.

## Known limits

- **The ear runs on the Mac**, because the QEMU target has no microphone. Running speech
  recognition on QNX itself (Vosk or Whisper) is future work.
- **The intent model was trained on simulated drives.** Real recorded drives would be the next step.
- **The speaker check was tested only with synthetic voices.** The threshold must be tuned with real people.
- **About 1–3% of HTTP connections are reset by QEMU's port forward.** The dashboard and the ear retry.
- **No vehicle bus yet.** The lamp is a resource manager, not a CAN message to a body controller,
  and the car is a replay of a real route, not a real car.
- **Not certified.** A production version would need an ISO 26262 safety case.

## Layout

```
src/winky.c          signal core: blink, logic, replay, load, intent server, HTTP
src/lampd.c          the lamp: resource manager for /dev/indicator
src/intentd.c        intent prediction process (6-8-1 MLP)
src/intent.h         winky <-> intentd messages
src/intent_weights.h trained weights (generated by tools/train_intent.py)
web/dashboard.html   driver view and engineer view, one file, no libraries
web/mock.js          practice mode (?mock=1)
ear/                 offline voice and speaker check (Mac)
tools/make_route.py  OSRM route -> data/route.json, data/route.txt
tools/sim_drives.py  simulated approaches for training
tools/train_intent.py trains the MLP, exports C
tools/fault_demo.sh  fault scenarios against the live target
data/                the Baghdad route (Tahrir Square to Mansour, 10.4 km, 8 indicator maneuvers)
run.sh               starts lampd, winky, intentd on the target
qmora.json           project file for qMora (optional)
SPEC.md              design and contract
```

## Credits and license

Code: MIT, see [LICENSE](LICENSE).

Route data © OpenStreetMap contributors, available under the Open Database License (ODbL);
routed with the OSRM demo server. `data/` is derived from it and stays under the ODbL.
Speech and speaker models: [Vosk](https://alphacephei.com/vosk/) (toolkit Apache 2.0; check each
model's own license), downloaded at setup, not included.
