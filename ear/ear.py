#!/usr/bin/env python3
"""Winky's ear: offline voice commands for the QNX turn-signal core (see ../SPEC.md).

Privacy: audio is processed in memory by Vosk on this Mac only. It is never written to disk and
never sent anywhere; only the recognised command word (yes/no/cancel/left/right) goes over HTTP.
Speaker check: driver.json holds only averaged x-vectors (128 numbers per phrase), never audio.
"""
import argparse, json, math, os, queue, subprocess, sys, threading, time, urllib.error, urllib.parse, urllib.request

RATE = 16000
HERE = os.path.dirname(os.path.abspath(__file__))
MODEL_DIR = os.path.join(HERE, "models", "vosk-model-small-en-us-0.15")
SPK_DIR = os.path.join(HERE, "models", "vosk-model-spk-0.4")
DRIVER = os.path.join(HERE, "driver.json")
ENROLL = {"yes": "yes", "no": "no", "cancel": "cancel", "signal left": "left", "signal right": "right"}
# accents often turn "signal" into [unk], so a direction word alone (or right after [unk]) also counts
PHRASES = {**ENROLL, "left": "left", "right": "right", "turn left": "left", "turn right": "right",
           "[unk] left": "left", "[unk] right": "right"}
GRAMMAR = json.dumps([p for p in PHRASES if not p.startswith("[unk]")] + ["[unk]"])
# test aid only: the car's real control is the indicator stalk (a/d/s simulate it)
KEYS = {"y": ("yes", "tap"), "n": ("no", "tap"), "c": ("cancel", "tap"), "l": ("left", "tap"), "r": ("right", "tap"),
        "a": ("left", "stalk"), "d": ("right", "stalk"), "s": ("off", "stalk")}


def should_speak(st):
    """Reason to stay quiet, or None. The stalk always wins and Winky may be switched off (SPEC)."""
    if st.get("winky_on") is False:
        return "winky off"
    if st.get("lamp_by") == "stalk":
        return "driver used the stalk"
    if st.get("mode") == "quiet":
        return "mode quiet"
    return None


def make_recognizer(model):
    from vosk import KaldiRecognizer
    rec = KaldiRecognizer(model, RATE, GRAMMAR)
    rec.SetWords(True)
    return rec


def parse(result, min_conf):
    """Vosk result -> (cmd, conf, start_s, end_s, reason). cmd None = rejected; reason None too = silence."""
    # a [unk] under 150 ms is a click or breath, not speech; longer [unk] means other talk -> reject
    words = [w for w in result.get("result", []) if not (w["word"] == "[unk]" and w["end"] - w["start"] < 0.15)]
    text = " ".join(w["word"] for w in words) if "result" in result else result.get("text", "").strip()
    if not text:
        return None, 0.0, 0.0, 0.0, None
    unk = [i for i, w in enumerate(words) if w["word"] == "[unk]"]
    if unk and unk[-1] + 1 < len(words) and words[unk[-1] + 1]["start"] - words[unk[-1]]["end"] >= 0.25:
        words = words[unk[-1] + 1:]  # other talk, a pause, then a command: keep the command
        text = " ".join(w["word"] for w in words)
    conf = min((w.get("conf", 0.0) for w in words), default=0.0)
    start_s, end_s = (words[0]["start"], words[-1]["end"]) if words else (0.0, 0.0)
    if text not in PHRASES:
        return None, conf, start_s, end_s, "not a command"
    if conf < min_conf:
        return None, conf, start_s, end_s, f"low confidence (< {min_conf})"
    return PHRASES[text], conf, start_s, end_s, None


def age_ms(fed_s, end_s, lag_s):
    """ms since the utterance ended: audio fed after the last word, plus how long ago that audio was captured."""
    return max(0, round((fed_s - end_s + lag_s) * 1000))


def xvector(model, spk_model, pcm):
    """Speaker x-vector of the spoken words (16 kHz s16 PCM) or None.
    Vosk only computes one from ~50 voiced frames, which a short "yes"/"no" lacks, so the words are
    repeated 3 times; the x-vector is pooled over frames, so this barely moves it (cos ~0.98 in tests)."""
    from vosk import KaldiRecognizer
    rec = KaldiRecognizer(model, RATE, GRAMMAR)
    rec.SetSpkModel(spk_model)
    best = (0, None)
    for r in ([rec.Result()] if rec.AcceptWaveform(pcm * 3) else []) + [rec.FinalResult()]:
        r = json.loads(r)
        if r.get("spk") and r.get("spk_frames", 0) > best[0]:
            best = (r["spk_frames"], r["spk"])
    return best[1]


def cosine(a, b):
    na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return sum(x * y for x, y in zip(a, b)) / (na * nb) if na and nb else 0.0


def words_pcm(pcm, buf_start_s, start_s, end_s):
    """Cut the spoken words out of an utterance buffer that began at buf_start_s (stream seconds)."""
    a, b = (max(0, round((t - buf_start_s) * RATE)) * 2 for t in (start_s, end_s))
    return pcm[a:b]


def average(vectors_by_cmd):
    """{cmd: [x-vector, ...]} -> {cmd: mean x-vector}. One mean per phrase: a 1-syllable x-vector depends
    on the word as much as on the voice, so comparing like with like separates speakers far better."""
    return {c: [sum(col) / len(vs) for col in zip(*vs)] for c, vs in vectors_by_cmd.items() if vs}


def enroll_wavs(model, spk_model, files):
    import wave
    got = {}
    for f in files:
        with wave.open(f) as w:
            assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (RATE, 1, 2), f"{f}: need 16 kHz mono s16"
            pcm = w.readframes(w.getnframes())
        rec = make_recognizer(model)
        rec.AcceptWaveform(pcm)
        cmd, _, a, b, why = parse(json.loads(rec.FinalResult()), 0.0)
        v = cmd and xvector(model, spk_model, words_pcm(pcm, 0.0, a, b))
        if not v:
            log(f"enrol: {f} skipped ({why or 'no voice vector'})")
            continue
        got.setdefault(cmd, []).append(v)
    return average(got)


def save_driver(vectors, path=DRIVER):
    with open(path, "w") as f:
        json.dump({"phrases": vectors}, f)
    log(f"saved {path}: averaged voice vectors for {', '.join(sorted(vectors))} (no audio)")


def load_driver(path=DRIVER):
    try:
        with open(path) as f:
            return json.load(f)["phrases"]
    except FileNotFoundError:
        return None


class Ear:
    def __init__(self, url):
        self.url = url.rstrip("/")
        self.seq = 0
        self.lock = threading.Lock()
        self.speaking = threading.Event()
        self.quiet_until = 0.0  # mic audio captured before this (monotonic s) is our own voice
        self.stop = threading.Event()

    def get(self, path, **q):
        u = f"{self.url}{path}" + ("?" + urllib.parse.urlencode(q) if q else "")
        for attempt in (0, 1):
            try:
                with urllib.request.urlopen(u, timeout=0.5) as r:
                    return json.loads(r.read() or b"{}")
            except (ConnectionResetError, urllib.error.URLError) as e:
                # shortcut: QEMU's port forward resets ~1-3% of connections at once; one retry hides it
                if attempt or not isinstance(getattr(e, "reason", e), ConnectionResetError):
                    raise

    def intent(self, cmd, src, age, conf, heard, spk=None):
        with self.lock:
            self.seq += 1
            seq = self.seq
        extra = {} if spk is None else {"spk": f"{spk:.2f}"}
        try:
            r = self.get("/intent", cmd=cmd, src=src, age_ms=age, conf=f"{conf:.2f}", seq=seq, **extra)
            verdict = "accepted" if r.get("accepted") else f"rejected: {r.get('reason', '?')}"
            log(f'{heard} {conf:.2f} age {age}ms -> {cmd} #{seq} {verdict} (phase {r.get("phase", "?")})')
        except Exception as e:
            log(f"{heard} -> {cmd} #{seq} not delivered: {e}")

    def heartbeat(self):
        down, fails = False, 0
        while not self.stop.wait(0.25):
            try:
                self.get("/hb", src="ear")
                if down:
                    log("server back")
                down, fails = False, 0
            except Exception as e:
                fails += 1
                if fails == 4 and not down:  # 1 s of failures, not one dropped connection
                    log(f"server unreachable: {e}")
                    down = True

    def prompts(self):
        last = None
        while not self.stop.wait(0.125):  # ~8 Hz
            try:
                st = self.get("/state")
            except Exception:
                continue
            p = st.get("prompt") or {}
            if p.get("id") is not None and p.get("id") != last:
                last = p["id"]
                quiet = should_speak(st)
                if quiet:
                    log(f'prompt #{last} not spoken: {quiet}')
                    continue
                log(f'prompt #{last}: "{p.get("text", "")}"')
                self.speaking.set()  # mic input is dropped while we talk
                try:
                    subprocess.run(["say", p.get("text", "")], check=False)
                finally:
                    self.quiet_until = time.monotonic() + 0.3  # let the speaker's tail die out
                    self.speaking.clear()

    def keyboard(self):
        while not self.stop.is_set():
            ch = sys.stdin.read(1)
            if ch == "":  # EOF on a pipe: keyboard just goes quiet
                return
            ch = ch.lower()
            if ch == "q":
                self.stop.set()
            elif ch in KEYS:
                self.intent(*KEYS[ch], 0, 1.0, f'key "{ch}"')

    def mic(self, model, device):
        """Yield (vosk result, utterance PCM, its start in stream seconds, fed seconds, capture time)."""
        import sounddevice as sd
        q = queue.Queue()

        def cb(data, frames, t, status):
            q.put((bytes(data), time.monotonic()))  # in memory only, never stored

        rec, fed, buf, buf_start = make_recognizer(model), 0, bytearray(), 0.0
        with sd.RawInputStream(samplerate=RATE, blocksize=1600, dtype="int16", channels=1, device=device, callback=cb):
            while not self.stop.is_set():
                try:
                    data, captured = q.get(timeout=0.2)
                except queue.Empty:
                    continue
                if self.speaking.is_set() or captured < self.quiet_until:
                    if fed:  # drop half-heard speech so we never react to our own voice
                        rec, fed, buf, buf_start = make_recognizer(model), 0, bytearray(), 0.0
                    continue
                fed += len(data) // 2
                buf += data
                if rec.AcceptWaveform(data):
                    yield json.loads(rec.Result()), bytes(buf), buf_start, fed / RATE, captured
                    buf, buf_start = bytearray(), fed / RATE

    def listen(self, device, min_conf, driver, threshold):
        from vosk import Model, SpkModel, SetLogLevel
        SetLogLevel(-1)
        model = Model(MODEL_DIR)
        spk_model = SpkModel(SPK_DIR) if driver else None
        log("listening (say: yes / no / cancel / signal left / signal right)")
        for res, pcm, buf_start, fed_s, captured in self.mic(model, device):
            cmd, conf, start_s, end_s, why = parse(res, min_conf)
            if cmd is None and why is None:
                continue  # silence
            heard = f'heard "{res.get("text", "")}"'
            if cmd is None:
                log(f"{heard} {conf:.2f} -> rejected: {why}")
                continue
            sim = None
            if driver:
                v = xvector(model, spk_model, words_pcm(pcm, buf_start, start_s, end_s))
                sim = cosine(v, driver[cmd]) if v and cmd in driver else 0.0
                if sim < threshold:
                    log(f"{heard} {conf:.2f} but not the driver (sim {sim:.2f}) -> ignored")
                    continue
            age = age_ms(fed_s, end_s, time.monotonic() - captured)
            threading.Thread(target=self.intent, args=(cmd, "voice", age, conf, heard, sim), daemon=True).start()

    def enroll(self, device, reps=3):
        from vosk import Model, SpkModel, SetLogLevel
        SetLogLevel(-1)
        model, spk_model = Model(MODEL_DIR), SpkModel(SPK_DIR)
        todo = [(p, c) for p, c in ENROLL.items() for _ in range(reps)]
        got, i = {}, 0

        def ask():
            p = todo[i][0]
            log(f'enrol {i + 1}/{len(todo)}: say "{p}"')
            self.speaking.set()
            subprocess.run(["say", f"Say: {p}"], check=False)
            self.quiet_until = time.monotonic() + 0.3
            self.speaking.clear()

        log("enrolment: only the driver speaks; each phrase 3 times, after the prompt")
        ask()
        for res, pcm, buf_start, _, _ in self.mic(model, device):
            cmd, conf, a, b, why = parse(res, 0.0)
            if why is None and cmd is None:
                continue
            want = todo[i][1]
            v = cmd == want and xvector(model, spk_model, words_pcm(pcm, buf_start, a, b))
            if not v:
                log(f'heard "{res.get("text", "")}", expected "{todo[i][0]}": again')
                ask()
                continue
            got.setdefault(cmd, []).append(v)
            i += 1
            if i == len(todo):
                break
            ask()
        if i == len(todo):
            save_driver(average(got))


def log(msg):
    print(time.strftime("%H:%M:%S ") + msg, flush=True)


def main():
    ap = argparse.ArgumentParser(description="Winky ear: offline voice commands for the turn signal",
                                 epilog="Test keys (no Enter): y n l r c = screen tap, a d s = stalk left/right/off, q quits. "
                                        "They are a test aid; the car's real control is the indicator stalk.")
    ap.add_argument("--url", default="http://localhost:8791")
    ap.add_argument("--no-mic", action="store_true", help="keyboard and spoken prompts only")
    ap.add_argument("--device", help="input device index or name (see --list-devices)")
    ap.add_argument("--list-devices", action="store_true")
    ap.add_argument("--min-conf", type=float, default=0.6, help="drop voice results below this confidence")
    ap.add_argument("--enroll", action="store_true", help="record the driver's voice print (driver.json) and exit")
    ap.add_argument("--enroll-wavs", nargs="+", metavar="WAV", help="enrol the driver from 16 kHz mono WAV files")
    ap.add_argument("--spk-threshold", type=float, default=0.75,
                    help="min similarity to the driver's voice (0..1); check it with the real driver and a passenger")
    a = ap.parse_args()
    if a.list_devices:
        import sounddevice as sd
        print(sd.query_devices())
        return
    dev = int(a.device) if a.device and a.device.isdigit() else a.device
    if a.enroll_wavs:
        from vosk import Model, SpkModel, SetLogLevel
        SetLogLevel(-1)
        save_driver(enroll_wavs(Model(MODEL_DIR), SpkModel(SPK_DIR), a.enroll_wavs))
        return
    if a.enroll:
        Ear(a.url).enroll(dev)
        return
    ear = Ear(a.url)
    tty_saved = None
    if sys.stdin.isatty():  # single keypresses, no Enter needed
        import termios, tty
        tty_saved = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin)
    log(f"winky ear -> {ear.url}  test keys: y n l r c (tap), a d s (stalk L/R/off), q quits")
    for f in (ear.heartbeat, ear.prompts, ear.keyboard):
        threading.Thread(target=f, daemon=True).start()
    try:
        if a.no_mic:
            log("no mic: keyboard and prompts only")
            ear.stop.wait()
        else:
            driver = load_driver()
            if driver:
                log(f"speaker check on: only the enrolled driver's voice counts (threshold {a.spk_threshold})")
            else:
                log("WARNING: no driver.json, so anyone's voice counts; run ./run.sh --enroll")
            ear.listen(dev, a.min_conf, driver, a.spk_threshold)
    except KeyboardInterrupt:
        pass
    finally:
        ear.stop.set()
        if tty_saved:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, tty_saved)
        log("bye")


if __name__ == "__main__":
    main()
