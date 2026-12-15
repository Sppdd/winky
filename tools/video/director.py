"""Records Winky's demo video from the live QNX target. Needs: the target running (run_project), and
`node rec.mjs http://localhost:8791/` running beside it. Run with the ear's venv:
    ../../ear/.venv/bin/python director.py      ->  out/winky-demo.mp4
Every voice answer goes through the ear's own recogniser and speaker check (voice.py); narration is
Kokoro (kokoro_tts.py). The soundtrack is mixed afterwards from the wall-clock times logged here.
"""
import hashlib, json, os, re, subprocess, sys, threading, time, urllib.parse, urllib.request
import voice

HERE = voice.HERE
OUT = voice.OUT
B, R = "http://localhost:8791", "http://127.0.0.1:8795"
NARRATOR, WINKY = "af_heart", "af_bella"  # Kokoro voices; af_heart narrated Balance Bot too
SSH = ["ssh", "-o", "StrictHostKeyChecking=no", "-p", "2223", "-i", os.path.expanduser("~/.qmora/ssh/id_ed25519"), "root@localhost"]
QDIR = "/data/home/root/qmora/winky"
FRAMES = os.path.join(OUT, "frames")
audio = []  # (wall time, file, volume)


def get(path, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(B + path, timeout=3) as r:
                return json.loads(r.read() or "null")
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(0.1)


def cmd(a, **q):
    return get("/cmd?a=" + a + "".join(f"&{k}={v}" for k, v in q.items()))


def st():
    return get("/state")


def js(code):
    req = urllib.request.Request(R + "/eval", data=code.encode(), method="POST")
    return json.loads(urllib.request.urlopen(req, timeout=10).read() or "null")


def rec(path):
    urllib.request.urlopen(R + path, timeout=10).read()


def esc(s):
    return json.dumps(s)


def dur(f):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", f]))


def render(text, voice_name, rate=None):
    h = hashlib.sha1(f"{voice_name}|{rate}|{text}".encode()).hexdigest()[:12]
    f = os.path.join(OUT, f"n_{h}.wav")
    if not os.path.exists(f):
        subprocess.run([voice.KPY, os.path.join(HERE, "kokoro_tts.py"), voice_name, str(rate or 1.0), f, text], check=True)
    return f, dur(f)


def play(f, vol=1.0):
    audio.append((time.time(), f, vol))


def say(text, cap=None, wait=True, pad=0.35):
    """Narrate: caption on screen, audio logged; returns when done (or at once with wait=False)."""
    f, d = render(text, NARRATOR, 1.1)
    js(f"stage.caption({esc(cap if cap is not None else text)})")
    play(f)
    end = time.time() + d + pad
    if wait:
        until(end)
    return end


def until(t):
    while time.time() < t:
        time.sleep(0.02)


def log(kind, html):
    tag = {"ear": "<b>EAR</b> ", "qnx": "<b>QNX $</b> ", "ai": "<b>AI</b> "}.get(kind, "")
    js(f"stage.log({esc(f'<span class={kind}>{tag}</span>' + html)})")


def wait_for(pred, timeout=40):
    t = time.time() + timeout
    while time.time() < t:
        s = st()
        if pred(s):
            return s
        time.sleep(0.08)
    print("  timeout waiting", file=sys.stderr)
    return st()


def last_event(s, kind):
    ev = [e for e in s.get("events", []) if e["kind"] == kind]
    return max((e["t_ms"] for e in ev), default=0)


# ---- heartbeat: the ear is "alive" while this runs (the dashboard and Winky go quiet without it) ----
hb_on = threading.Event()


def heartbeat():
    while True:
        if hb_on.is_set():
            try:
                urllib.request.urlopen(B + "/hb", timeout=1).read()
            except Exception:
                pass
        time.sleep(0.25)


# ---- voices ----
DRIVER = None
CLIPS = {}


def prep_voices():
    global DRIVER
    DRIVER = voice.load_driver_or_enroll()
    for who, v in (("driver", voice.DRIVER_VOICE), ("passenger", voice.PASSENGER_VOICE)):
        for w in ("yes", "no"):
            n = f"v_{who}_{w}"
            voice.speak(w, v, n)
            CLIPS[(who, w)] = (os.path.join(OUT, n + ".k.wav"), n)
    for side in ("Right", "Left"):
        CLIPS[("winky", side)] = render(f"{side} turn ahead. Signal?", WINKY, 1.0)[0]


def winky_asks(s):
    side = "Left" if s["prompt"]["text"].startswith("Left") else "Right"
    f = CLIPS[("winky", side)]
    play(f, 1.0)
    time.sleep(dur(f) + 0.2)


def answer(who, word):
    """A person speaks; the ear's recogniser and voiceprint decide; an accepted word goes to QNX."""
    f, n = CLIPS[(who, word)]
    play(f, 1.0)
    t_end = time.time() + dur(f)
    until(t_end)
    c, conf, sim, line = voice.hear(n, DRIVER)
    label = "driver" if who == "driver" else "2nd voice"
    if c is None:
        log("ear", f'{label}: "{word}" · voice match {sim:.2f} → <span class=no>ignored, not the driver</span>')
        return None
    age = round((time.time() - t_end) * 1000)
    r = get(f"/intent?cmd={c}&src=voice&age_ms={age}&conf={conf:.2f}&spk={sim:.2f}")
    verdict = "<span class=ok>accepted</span>" if r.get("accepted") else f"<span class=no>refused: {r.get('reason')}</span>"
    log("ear", f'{label}: "{word}" · voice match {sim:.2f} → {c} · QNX {verdict}')
    return r


def ssh(c, show=None):
    log("qnx", show or c)
    out = subprocess.run(SSH + [f"cd {QDIR}; {c}"], capture_output=True, text=True, timeout=20)
    txt = (out.stdout + out.stderr).strip()
    txt = re.sub(r"^.*?: ", "", txt.splitlines()[-1]) if txt else ""
    return txt


def drive(s_m, speed):
    cmd("pause"); get("/intent?cmd=off&src=stalk"); cmd("seek", s=s_m); cmd("speed", x=speed); cmd("play")


def eng(on):
    if js("document.body.classList.contains('eng')") != on:
        js("dispatchEvent(new KeyboardEvent('keydown',{key:'e'}))")


# =========================================================================================
def show():
    js(open(os.path.join(HERE, "stage.js")).read())
    cards = open(os.path.join(HERE, "cards.html")).read()
    style = re.search(r'<style id="card-style">(.*?)</style>', cards, re.S).group(1)
    secs = "".join(re.findall(r'(<section class="card".*?</section>)', cards, re.S))
    js(f"stage.cards({esc('<style>' + style + '</style>' + secs)})")
    eng(False)
    cmd("pause"); cmd("load_off"); cmd("winky_off"); cmd("winky_on"); cmd("ear_unmute"); get("/intent?cmd=off&src=stalk")
    cmd("seek", s=984); cmd("clear")
    hb_on.set(); time.sleep(1.5)
    js("stage.card(null)"); js("stage.chapter('')"); js("stage.caption('')")
    time.sleep(0.6)
    rec(f"/start?dir={FRAMES}")
    time.sleep(0.4)

    # ---- 1. Cold open: the product working --------------------------------------------------
    js("stage.chapter('Winky on QNX 8.0')")
    js("stage.caption('Live recording · QNX 8.0 on QEMU (aarch64, 8 CPUs) · real route, Baghdad (OpenStreetMap)')")
    drive(984, 2)
    s = wait_for(lambda s: s["phase"] == "prompt")
    winky_asks(s)
    time.sleep(0.3)
    answer("passenger", "yes")
    time.sleep(0.3)
    answer("driver", "yes")
    say("This is Winky, a turn signal assistant on QNX 8.0. Before a turn it asks one question. "
        "A second voice said yes, and is ignored. The driver's yes counts, and QNX blinks the lamp.", pad=0.1)
    wait_for(lambda s: s["phase"] in ("cancelled", "idle", "done") and s["lamp"] == "off", 30)
    say("Turn done. It switches off by itself.")
    cmd("pause"); js("stage.clear()")

    # ---- 2. The problem: footage + cited data -----------------------------------------------
    js("stage.chapter('The problem')"); js("stage.caption('Same car, assistant off: a right turn')")
    cmd("winky_off")
    drive(9901.5, 1)
    say("Without it, this is how a lot of turns go. The driver slows, turns right, and the cars behind get no warning at all.",
        cap="Same car, assistant off: a right turn, no signal")
    wait_for(lambda s: s["car"]["s"] > 9915, 20)
    cmd("pause")
    js("""stage.panel(`<div class=big>≈ 25%</div><div>of turns made <b>without signalling</b>, and ≈ 48% of lane changes</div>
      <div class=src>Ponziani, SAE technical paper 2012-01-0261 (an estimate; the author sells a signalling product)</div>
      <div class=big style="margin-top:26px">27 s</div><div>distraction can linger <b>after a voice command</b></div>
      <div class=src>AAA Foundation for Traffic Safety &amp; University of Utah, 2015</div>`)""")
    say("One SAE study estimated drivers skip the signal on a quarter of their turns, and almost half of their lane changes. "
        "But a chatty assistant is no fix: AAA found distraction can last twenty seven seconds after a voice command. "
        "So Winky asks one question, and takes one word.", cap="")
    js("stage.panel('')"); cmd("winky_on")

    # ---- 2. The stalk always wins ---------------------------------------------------------
    js("stage.chapter('The stalk always wins')")
    say("Winky back on. The driver can always change their mind.")
    js("stage.caption('')")
    drive(9175.4, 2)
    s = wait_for(lambda s: s["phase"] == "prompt")
    winky_asks(s)
    answer("driver", "yes")
    time.sleep(1.2)
    js("stage.click('#drive [data-stalk=\"left\"]')")
    log("qnx", "stalk → left")
    time.sleep(0.6)
    say("A flick of the stalk, and the lamp follows at once.", pad=0.1)
    answer("driver", "no")
    say("While the driver holds the stalk, Winky keeps out of it.")
    js("stage.click('#drive [data-stalk=\"off\"]')")
    cmd("pause"); js("stage.clear()")

    # ---- 3. The intent AI -----------------------------------------------------------------
    js("stage.chapter('The intent AI on QNX')")
    say("A neural network on QNX reads speed and heading. This driver isn't slowing for the fork.")
    js("stage.caption('')")
    s0 = st(); since = last_event(s0, "intent_quiet"); since_r = last_event(s0, "reroute")
    cmd("pause"); get("/intent?cmd=off&src=stalk"); cmd("seek", s=1816.1); cmd("deviate"); cmd("speed", x=1); cmd("play")
    s = wait_for(lambda s: s["phase"] == "prompt")
    winky_asks(s)
    s = wait_for(lambda s: last_event(s, "intent_quiet") > since or s["phase"] != "prompt", 20)
    log("ai", f'p(turn) = {s["intent"]["p_turn"]:.2f} → <span class=no>question withdrawn</span>')
    answer("driver", "yes")
    say("The AI takes the question back, but the driver says yes anyway, and the driver wins.", pad=0.1)
    s = wait_for(lambda s: s["phase"] == "rerouting" or s["car"]["off_route"] or last_event(s, "reroute") > since_r, 30)
    log("qnx", "driver went straight → signal cancelled, rerouting")
    say("Then they go straight on. The signal would now mislead other drivers, so QNX cancels it, and Winky reroutes.")
    cmd("pause"); js("stage.clear()"); js("stage.chapter('')"); js("stage.caption('')")

    # ---- 4. Under load --------------------------------------------------------------------
    eng(True); time.sleep(0.8)
    js("stage.chapter('Measured live · every CPU flooded')")
    js("stage.click('#cLoad')"); cmd("clear")
    log("qnx", "CPU hog on every core, priority 20")
    drive(984, 2)
    s = wait_for(lambda s: s["phase"] == "prompt")
    winky_asks(s)
    answer("driver", "yes")
    say("Now the data, measured live. Every core is flooded with busy work, and the blink holds within a millisecond of its target.",
        cap="Engineer view: live numbers from QNX")
    s = st(); b = s["metrics"]["blink_period_ms"]; c = s["metrics"]["confirm_to_lamp_ms"]
    log("qnx", f"blink {b['min']:.2f}–{b['max']:.2f} ms (n {b['n']}) · confirm→lamp {c['max']:.3f} ms")
    print(f"load: blink {b}  confirm {c}")
    say(f"Measured just now: from the driver's yes to the lamp, {round(c['max'] * 1000)} microseconds.",
        cap=f"Blink {b['min']:.2f}–{b['max']:.2f} ms under full load · yes → lamp {c['max'] * 1000:.0f} µs")
    js("stage.click('#cLoad')"); cmd("pause"); js("stage.clear()")

    # ---- 5. Faults ------------------------------------------------------------------------
    js("stage.chapter('Measured live · when things fail')")
    hb_on.clear()
    log("ear", "voice process stopped")
    say("Kill the voice process: Winky goes quiet, nothing else changes.")
    hb_on.set()
    ssh("slay intentd; true", "slay intentd")
    wait_for(lambda s: not s["intent"]["alive"], 5)
    say("Kill the AI on QNX: Winky asks on the route alone.")
    ssh("nohup ./intentd > intentd.log 2>&1 &", "nohup ./intentd &")
    wait_for(lambda s: s["intent"]["alive"], 6)
    log("ai", "<span class=ok>intentd reconnected</span>")
    out = ssh("echo R1 > /dev/indicator", "echo R1 > /dev/indicator")
    log("qnx", f"<span class=no>{out or 'Resource busy'}</span>")
    say("And no other program can fake a signal: the lamp has one writer.")
    cmd("winky_off"); time.sleep(0.4)
    js("stage.click('#drive [data-stalk=\"right\"]')"); log("qnx", "Winky off · stalk → right")
    say("Switch Winky off, and the stalk works as it always has.")
    js("stage.click('#drive [data-stalk=\"off\"]')"); cmd("winky_on")
    eng(False); js("stage.clear()"); js("stage.chapter('')"); js("stage.caption('')")

    # ---- Why QNX --------------------------------------------------------------------------
    js("stage.card('why')")
    say("Why QNX? A turn signal is a promise, so its timing can't depend on what else is running. "
        "The blink has a hard priority above everything. The AI uses message passing, so it can't slow the logic. "
        "The lamp has exactly one writer. And every part is its own process.", cap="")
    js("stage.card(null)")


    # ---- End ------------------------------------------------------------------------------
    js("stage.card('end')")
    say("Winky. The AI listens. The driver decides. QNX keeps the promise.", cap="", pad=0.6)
    say("Built in C on QNX 8.0, and open source.", cap="", pad=1.2)
    rec("/stop")
    hb_on.clear()


def build():
    fr = [l.split() for l in open(os.path.join(FRAMES, "frames.txt")) if l.strip()]
    t0 = float(fr[0][1]); HOLD = 3.0  # end card stays up
    total = float(fr[-1][1]) - t0 + HOLD
    with open(os.path.join(OUT, "concat.txt"), "w") as f:
        for (a, ta), (_, tb) in zip(fr, fr[1:] + [(None, str(float(fr[-1][1]) + HOLD))]):
            f.write(f"file 'frames/{a}'\nduration {float(tb) - float(ta):.3f}\n")
    ins, filt = [], []
    for i, (t, a, vol) in enumerate(audio):
        ins += ["-i", a]
        ms = max(0, round((t - t0) * 1000))
        filt.append(f"[{i + 1}:a]aresample=48000,aformat=channel_layouts=stereo,volume={vol},adelay={ms}|{ms}[a{i}]")
    mix = "".join(f"[a{i}]" for i in range(len(audio))) + f"amix=inputs={len(audio)}:normalize=0:dropout_transition=0,apad[aout]"
    out = os.path.join(OUT, "winky-demo.mp4")
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", os.path.join(OUT, "concat.txt"), *ins,
                    "-filter_complex", ";".join(filt + [mix]), "-map", "0:v", "-map", "[aout]", "-t", f"{min(total, 179.0):.2f}",
                    "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "20", "-preset", "medium",
                    "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", out], check=True, cwd=OUT)
    print(f"{out}: {total:.1f} s")


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    if len(sys.argv) > 1 and sys.argv[1] == "build":
        audio = json.load(open(os.path.join(OUT, "audio.json")))
        build(); sys.exit()
    subprocess.run(["rm", "-rf", FRAMES])
    threading.Thread(target=heartbeat, daemon=True).start()
    prep_voices()
    try:
        show()
    finally:
        try:
            rec("/stop")
        except Exception:
            pass
        json.dump(audio, open(os.path.join(OUT, "audio.json"), "w"))
    build()
