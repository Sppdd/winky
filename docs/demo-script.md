# Winky demo video: shot-by-shot script

Target length 2:30 (hard limit: under 3:00). Recorded on the Mac with screen capture and a voice-over.
No music, or only music you made yourself. No third-party logos on screen.

**Windows on screen**

- **Dashboard**: browser, full screen or large, at http://localhost:8791/ (driver view; **E** or the QNX button opens the engineer view).
- **Ear terminal**: `ear/` folder, running `./run.sh`. Its log lines (`heard "yes" ... accepted`) are part of the story.
- **QNX terminal**: an SSH shell on the target (`ssh -p 2222 -i ~/.qmora/ssh/id_ed25519 root@localhost`), `cd /data/home/root/qmora/winky`.
- **Control terminal** (Mac, off camera or small): for `seek`, see the checklist.

Keys in the dashboard: `E` engineer view, `Y` `N` `L` `R` tap answers, `A` `S` `D` stalk left / off / right.
"Seek N" below means `seek N` in the control terminal: it jumps the car to 200 m before route metre N.

## Shots

| # | Time | On screen | Action | Narration |
|---|---|---|---|---|
| 1 | 0:00–0:10 | Driver view, car paused on a Baghdad street. Title card overlay: "Winky · a turn-signal assistant on QNX 8.0" | None | "One SAE study estimated drivers skip the turn signal on a quarter of their turns, and half of their lane changes." |
| 2 | 0:10–0:20 | Driver view | Seek 984. Engineer view closed. Play (it keeps playing from here) | "Winky knows the route. When a turn is coming, it asks one question. Never a conversation: voice assistants distract." |
| 3 | 0:20–0:42 | Driver view + ear terminal side by side | Winky says "Right turn ahead. Signal?". **Passenger** says "yes": ear log shows `not the driver (sim 0.xx) -> ignored`. **Driver** says "yes": right arrow blinks, Winky winks right. Car turns, arrow goes off by itself | "Right turn ahead. Signal?" ... "A passenger says yes. Ignored: only the driver's voice counts. The driver says yes. QNX switches the lamp on, and switches it off when the turn is done." |
| 4 | 0:42–0:58 | Driver view, stalk strip at the bottom visible | Seek 1494. Driver says "yes" (right arrow). Then press **A** (stalk left): left arrow blinks at once, the bubble says the driver is signalling. Driver says "no": ear log shows it refused (`the stalk has the indicator`). Press **S** (stalk off) | "The stalk always wins. Flick it the other way and the lamp follows instantly. While the driver holds the stalk, Winky keeps out of it." |
| 5 | 0:58–1:22 | Driver view; nav tile shows "Likely turning" falling | Set speed 1x. Seek 1896 (lands 120 m before the fork at 1816). Open engineer view briefly and click **Deviate**, close it. Prompt appears. Do not answer. The intent AI withdraws the prompt ("Winky stays quiet"). Driver says "yes" right away anyway: arrow on, log says the driver overrules the AI. Car goes straight: arrow off, "Rerouting…" | "A small neural network on QNX watches how the driver approaches. This one isn't slowing down, so Winky takes the question back. The driver says yes anyway, and the driver wins. Then goes straight on: the signal would now be a lie, so QNX cancels it, and Winky reroutes." |
| 6 | 1:22–1:38 | Engineer view (press **E**) | Point at the tiles: Confirm → lamp, Cancel, Blink period, Intent AI | "This is QNX's side. Confirm to lamp: hundredths of a millisecond. Cancel: the same. The blink is a timer pulse in the highest-priority thread: 90 flashes a minute." |
| 7 | 1:38–1:52 | Engineer view | Pause. Press **L** (lamp on). Click **Load on**: chip says CPU load ON | "Now a busy-loop on every core. The blink thread sits above it, so the period stays within a millisecond of target." |
| 8 | 1:52–2:02 | Engineer view + ear terminal | Click **Load off**. In the ear terminal press **q** (quits the ear). Status turns "Quiet". Restart `./run.sh` | "Kill the voice process. Winky goes quiet within a second and a half. The questions stay on screen, the stalk still works, nothing else changes." |
| 9 | 2:02–2:14 | QNX terminal + engineer view (Intent AI tile) | `slay intentd`: tile shows the AI dead. Then `nohup ./intentd > intentd.log 2>&1 &`: tile comes back | "Kill the AI on QNX. Winky notices at once and goes back to asking on the route alone. Restart it and it reconnects." |
| 10 | 2:14–2:22 | QNX terminal | `echo R1 > /dev/indicator` → `Resource busy` | "And nothing else can fake a signal. The lamp is a QNX resource manager with exactly one writer." |
| 11 | 2:22–2:30 | Driver view, Winky winking | Press **S**, play | "Winky. The AI listens. The driver decides. QNX keeps the promise." |

Narration totals about 290 words: a calm reading fits in 2:30. If a shot runs long, cut shot 6 to one sentence first.

## Before recording

1. **Clean numbers.** Just before the load shot, run `curl -s "http://localhost:8791/cmd?a=clear"` so the metrics
   cover only the loaded run (otherwise blink min/max are kept since `winky` started).
2. **Enroll the driver's voice** in the room you record in: `cd ear && ./run.sh --enroll`.
3. **Check the passenger.** Start `./run.sh`, have the second person say "yes" and read the `sim` value in the log.
   It must be below 0.75 and the driver's above it; if not, pick `--spk-threshold` between them.
   No second person: play a second voice from the Mac, e.g. `say -v Daniel yes`, and say "a second voice" in the narration instead of "a passenger".
4. **Start the ear**: `./run.sh`. The dashboard status must say "Voice · listening". Allow the microphone if macOS asks.
5. **Seek helper** in the control terminal:
   ```sh
   seek() { curl -s "http://localhost:8791/cmd?a=seek&s=$1" >/dev/null; }
   ```
6. **Reset and speed.** Engineer view: **Reset**, then **2x** (use **1x** for shot 5). Close the engineer view.
7. **Practice the first turn, or skip it.** After Reset the first maneuver is a *left* turn 39 m from the start:
   the question comes at once and leaves about 2 s to answer at 1x (less at 2x). The script starts from `seek 984` instead.
8. **Rehearse shot 5 twice.** After the AI withdraws, there are about 30 m (under 3 s at 1x) to say "yes" before the
   15 m cutoff. If the withdrawal comes too late, answer before it: the deviation cancel and "Rerouting" still show.
9. **QNX terminal ready**: logged in, in `/data/home/root/qmora/winky`, font large.
10. **Dry run** `tools/fault_demo.sh` once to see every number is sane, then run the project again (step 1).
11. Notifications off, browser zoom so the cluster fills the frame, terminal fonts readable at 1080p.
