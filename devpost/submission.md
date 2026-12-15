# Winky: Devpost submission (QNX Global Hackathon)

Deadline: **Tue 15 Dec 2026, 2:00 pm ET = 22:00 Baghdad.** One field per form field, in form order.
The repo URL below assumes you create **github.com/Sppdd/winky**. If you use another name, change it here, in `README.md`, and on the end card of the video.

---

## 1. Elevator pitch

```
Winky asks "Right turn ahead. Signal?", the driver says yes, and QNX blinks the lamp and cancels it the moment the turn is done.
```

Shorter:

```
A voice turn-signal assistant on QNX 8.0: the AI listens, the driver decides, QNX keeps the promise.
```

## 2. Thumbnail

Upload `devpost/thumbnail.jpg` (2250×1500, 3:2, 250 KB). It shows a real frame from the live target: Winky winking right, the lamp lit, and the ear's log with the second voice ignored and the driver accepted.

## 3. Project Story / About the project

```markdown
## Inspiration

Drivers skip the turn signal often: one SAE study estimated about 25% of turns and 48% of lane changes (Ponziani, SAE 2012-01-0261, an estimate). The car already knows the route, so it knows a turn is coming. But voice assistants distract: AAA found distraction lingers for up to 27 seconds after a voice command. We wanted one short question, one word back, and nothing else. And it should be an **assistant, never a replacement**: the stalk always wins, and with Winky switched off, the car is a normal car.

## What it does

Before each turn on the route, Winky asks out loud and on screen: **"Right turn ahead. Signal?"** The driver says "yes", or uses the stalk as always. QNX switches the indicator on, blinks it at 90 flashes a minute, and **cancels it the moment it would mislead**: the turn is done, or the driver went straight on.

| Situation | What happens |
|---|---|
| A turn is coming | Winky asks one question, out loud and on screen |
| A passenger says "yes" | Ignored: the voice doesn't match the enrolled driver |
| The driver says "yes" | The lamp blinks, then turns off by itself after the turn |
| The driver flicks the stalk, any time | The lamp follows at once; Winky lets go and stays out of it |
| The intent AI thinks the driver is going straight | Winky withdraws the question. A "yes" still counts: the driver overrules the AI |
| The driver goes straight after saying yes | QNX cancels the signal, then "Rerouting" |
| A "yes" spoken too late (> 1.5 s ago or < 15 m before the turn) | Refused: a late signal is worse than none |
| The voice process or the AI dies | Winky goes quiet or asks on the route alone; nothing else changes |
| Winky switched off | No questions. The stalk works as always |

## How we built it

**On QNX 8.0** (QEMU aarch64le target, 8 CPUs, built with `qcc -Vgcc_ntoaarch64le`):

- **`lampd`**: the lamp is a **resource manager**, `/dev/indicator`. Its custom `io_open` refuses a second writer with `EBUSY`, so no other program can fake a signal (`src/lampd.c`).
- **`winky`**: the route, the prompts and the signal logic. The threads use `SCHED_FIFO` with explicit priorities:
  - **blink 40**: a periodic timer pulse with a 333.5 ms half period.
  - **logic 35**: commands arrive by `MsgSend` on a `_NTO_CHF_FIXED_PRIORITY` channel, so a request from the low-priority HTTP thread is handled at 35.
  - **replay 30**, **HTTP 12**.
  - Timing uses `ClockCycles()`.
- **`intentd`**: a 6-8-1 neural network, in its own process at priority 15. Every 100 ms it asks `winky` for the car state through `name_open` and `MsgSend`, and sends back p(turn). If it dies, `winky` sees the disconnect pulse and simply ignores it.

**On the Mac (the car's microphone; QEMU has none):**

- **The ear**: offline **Vosk** speech recognition with a closed grammar (yes, no, cancel, signal left/right).
- **Speaker check**: x-vector **voiceprint** cosine similarity, so only the enrolled driver counts.
- It sends one word over HTTP, with how many milliseconds ago it was spoken, plus a heartbeat every 250 ms.

**Three AIs, none of which can switch the lamp.** They only suggest, and the QNX core checks every suggestion.

The intent model was trained on 4000 simulated approaches (`tools/sim_drives.py`, `tools/train_intent.py`) and exported to a C header:

- Held-out accuracy: 0.855 from 250 m to 15 m out, and 0.98 at 30–15 m.
- Straight drivers: Winky correctly stays quiet for 94.9% of them.
- Turners: it wrongly stays quiet for 5.6% of them.

**The route is real**: Tahrir Square to Mansour, Baghdad, 10.4 km, 8 maneuvers, from OpenStreetMap via OSRM.

**The dashboard** is a car-style instrument cluster. Its engineer view shows live QNX metrics, the AI's prediction and an event log.

## Challenges we ran into

- **The AI and the driver disagreed.** If the network withdrew a question, the driver's "yes" was refused as "no open prompt", and the question flip-flopped. Now the driver's yes overrules a withdrawal. After a withdrawal, Winky asks again only when the AI is at least 60% sure.
- **Accents.** In a real-microphone test, "signal right" was heard as "[unk] right" and rejected. A direction word alone now counts.
- **A blink that looked unsteady.** The blink period seemed to wander by 5 ms, but the bug was ours: "clear metrics" didn't reset the maximum. After the fix, it measured 666.95–667.02 ms with every core loaded.
- **QEMU's port forward resets a few connections.** The ear and the dashboard retry quietly.

## Accomplishments that we're proud of

- With every CPU core busy, the blink holds within a millisecond of its 667 ms target. In the video it stays within 1 ms while the Mac is also recording.
- Confirm → lamp takes hundredths of a millisecond, and cancel takes about 0.01 ms (emulator figures).
- Every failure is safe:
  - The ear dies → quiet.
  - The AI dies → Winky asks on the route alone.
  - A second writer → "Resource busy".
  - Winky off → the stalk works as always.
- The rule holds everywhere: **the AI listens, the driver decides, QNX keeps the promise.**

## What we learned

- QNX priorities make "the blink must never be late" a design decision rather than a hope. A fixed-priority channel and a resource manager gave us an exact answer to "who may switch the lamp".
- An AI in a car should be allowed to stay quiet, never to act alone.
- One question and one word is the most voice a driver should need.

## What's next for Winky

- Speech on QNX itself, plus a real microphone array.
- The speaker threshold tuned with real drivers and passengers. So far it has been tested with synthetic voices only.
- The intent model retrained on recorded drives.
- The lamp as a CAN message to a body controller.
- Lane changes, from the navigation lane guidance.
```

## 4. Built with

```
qnx, qnx-sdp-8.0, qnx-neutrino, qcc, qemu, qmora, c, resource-manager, message-passing, sched-fifo, python, vosk, speaker-verification, neural-network, numpy, javascript, html5, canvas, openstreetmap, osrm, macos-speech
```

21 tags, all lowercase and under 64 characters.

## 5. "Try it out" links

```
https://sppdd.github.io/winky/
https://github.com/Sppdd/winky
```

The project page has the video and a practice dashboard that runs in the browser without QNX.

## 6. Image gallery (upload in this order)

| File (`devpost/gallery/`) | Caption |
|---|---|
| `g1_driver_yes_accepted.jpg` | A second voice says "yes" and is ignored (voice match 0.38). The driver's "yes" (0.96) is accepted, and QNX blinks the right lamp. |
| `g2_stalk_wins.jpg` | The stalk always wins. The driver flicks left, the lamp follows at once, and a voice "no" is refused because the stalk has the indicator. |
| `g3_ai_withdraws_driver_overrules.jpg` | The intent AI on QNX (p(turn) 0.30) withdraws the question. The driver says yes anyway, and the driver wins. |
| `g4_went_straight_cancel_reroute.jpg` | The driver went straight, so QNX cancels the signal before it misleads anyone, and Winky reroutes. |
| `g5_why_qnx_fits.jpg` | Why QNX fits: hard priorities, message passing, a single-writer resource manager and process isolation, each with what we measured. |
| `g6_blink_under_full_cpu_load.jpg` | Engineer view: every CPU core busy at priority 20, and the blink at priority 40 still holds its period. |
| `g7_faults_resource_busy.jpg` | Fault tests on the live target: the AI is killed and restarted, a second writer gets "Resource busy", and with Winky off the stalk still works. |
| `g8_how_its_built.jpg` | How it's built: three AIs as untrusted helpers, with QNX processes and priorities around the lamp. |

## 7. Category

```
Automotive & Mobility
```

## 8. Public code repository URL

```
https://github.com/Sppdd/winky
```

## 9. Build and run instructions

```
QNX version: QNX SDP 8.0 (free QNX Everywhere license).
Target: QEMU, aarch64le, 8 CPUs (qMora's "smart-board" image). Real aarch64le hardware should work too; untested.
Toolchain: qcc -Vgcc_ntoaarch64le from SDP 8.0 (-lsocket). Host: macOS via qMora (SDP qcc in a Linux container); any Linux/Windows host with SDP 8.0 works with plain make.

Any SDP 8.0 host:
  source ~/qnx800/qnxsdp-env.sh
  make                                   # build/aarch64le/{winky,lampd,intentd,dashboard.html,route.*}
  scp build/aarch64le/* run.sh root@<target>:/tmp/winky/
  ssh root@<target> 'cd /tmp/winky && sh run.sh'    # as root: lampd registers /dev/indicator
  open http://<target>:8790/  (E = engineer view)

On a Mac with qMora: copy the folder to ~/Developer/qMora/winky, press Run (or run_project), open http://localhost:8791/.

Voice (on the host, Python 3.11 + Vosk): cd ear && ./run.sh --enroll, then ./run.sh --url http://<target>:8790
No microphone: ./run.sh --no-mic (keys y/n = answer, a/d/s = stalk). Fault tests: tools/fault_demo.sh. Full details in README.md.
```

## 10. How the project meets the main technology requirement

```
- QNX SDP 8.0 + qcc: all target code is C built with qcc -Vgcc_ntoaarch64le (Makefile) and runs on a QNX 8.0 QEMU aarch64le target. The whole demo video is a live recording of that target.
- Resource manager: src/lampd.c main() (line 70), resmgr_attach of /dev/indicator; custom io_open() (line 49) returns EBUSY to a second writer. Demo 2:20–2:28: "echo R1 > /dev/indicator" -> "Resource busy".
- SCHED_FIFO priorities + timer pulses: src/winky.c start() (line 732) creates threads with PTHREAD_EXPLICIT_SCHED; blink() (line 168) is driven by a timer pulse at priority 40, above the logic (35), replay (30) and HTTP (12) threads. Demo 1:53–2:12: every core loaded at priority 20 by hog() (line 448); the blink stays within 1 ms of its 667 ms target on screen.
- Neutrino message passing: logic() (line 427) receives commands on a ChannelCreate(_NTO_CHF_PRIVATE | _NTO_CHF_FIXED_PRIORITY) channel (line 758), so a request from the low-priority HTTP thread is handled at 35. The AI process src/intentd.c main() (line 60) uses name_open + MsgSend to the winky intent_srv() (src/winky.c line 462, name_attach); the disconnect pulse marks it dead. Demo 1:18–1:52: the AI withdraws a question live; 2:16–2:20: slay intentd, then it reconnects.
- Process isolation: ear (host), intentd and lampd are separate processes; if the ear's heartbeat stops, Winky goes quiet within about 1 s. Demo 2:12.
- ClockCycles timing: cc_ms() (src/winky.c line 111) measures confirm->lamp and cancel times shown in the engineer view.
- qMora (third-party open-source Mac app) was used to run the SDP's qcc and the QEMU target from macOS.
```

## 11. Upstream project URL

Leave empty: this field is for the Open-Source Contribution & Ports category only.

## 12. Pull request URL

Leave empty: this field is for the Open-Source Contribution & Ports category only.

## 13. Link to your codelab

Leave empty: there is no codelab entry.

## 14. Which AI tools have you leveraged while working on this project?

```
- Claude Code (Anthropic, Claude Opus models): wrote most of the code (the QNX C programs, the ear, the dashboard, the training and fault-test scripts), the README and this text, under my direction. It also ran the builds and tests on the QNX target through qMora's MCP server, and recorded the demo video with a script (headless Chrome capture of the live dashboard).
- What I did: chose the idea and the rules. Winky must be an assistant, never a replacement; the stalk always wins; only the driver's voice counts; the intent AI comes after the core works. I picked the dashboard design from mockups, tested the ear with my own microphone (which found the accent bug), and reviewed the results.
- AI inside the product (not development tools): Vosk offline speech recognition and the Vosk speaker model (pretrained, open source), and our own small intent network, trained on simulated drives.
- Voices in the video are Kokoro neural text-to-speech (open-source kokoro-onnx; narrator af_heart, Winky af_bella, driver am_michael, second voice bf_emma). The driver's and the second voice's answers go through the real ear code (recognition + voiceprint check).
- Visuals: the screenshots and the video are real recordings of the running project. The mascot and the cards are HTML/CSS written with Claude Code; no AI image generation.
```

## 15. Demo video

Upload `devpost/winky-demo.mp4` to YouTube as **Public** or **Unlisted**, then paste the link.

- Length 2:58 (under 3:00). Order: the product working, the problem (footage + cited data), the solution live, measured data, then why QNX fits, 1920×1080, 30 fps.
- No music and no third-party logos.

Chapters, if you want them in the YouTube description:

```
0:00 Winky working: only the driver's voice counts
0:18 The problem: a turn with no signal, and the data (SAE 2012-01-0261, AAA 2015)
1:02 The stalk always wins
1:18 The intent AI on QNX
1:53 Measured live: every CPU core flooded, the blink holds
2:12 Measured live: when things fail
2:28 Why QNX fits
2:45 The AI listens. The driver decides. QNX keeps the promise.
```

---

## Before you press Submit

- [ ] Create the public repo **github.com/Sppdd/winky**, push, and check that GitHub shows **MIT** in the About section. LICENSE is already in the folder.
- [ ] Upload `winky-demo.mp4` to YouTube (2:58, under the limit), then paste the URL in field 15.
- [ ] Upload `thumbnail.jpg` and the 8 gallery images in order, with their captions.
- [ ] Category: **Automotive & Mobility**.
- [ ] Paste the project page and repo URL in field 5, and the repo URL in field 8.
- [ ] Optional: in the "Best use of QNX-specific Technologies" bonus, field 10 is your answer.
- [ ] Submit before **22:00 Baghdad (2:00 pm ET)**.
