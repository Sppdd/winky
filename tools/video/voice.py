"""Speech for the demo video: macOS `say` voices go through the ear's own recognizer and speaker check."""
import json, os, subprocess, sys, wave
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "ear"))
import ear  # noqa: E402

OUT = os.path.join(HERE, "out")
DRIVER_VOICE, PASSENGER_VOICE = "Eddy (English (US))", "Flo (English (US))"
_models = None


def models():
    global _models
    if not _models:
        from vosk import Model, SpkModel, SetLogLevel
        SetLogLevel(-1)
        _models = Model(ear.MODEL_DIR), SpkModel(ear.SPK_DIR)
    return _models


def speak(text, voice, name, rate=None, wav=True):
    """Render `text` to out/name.wav (16 kHz mono, what the ear hears) and out/name.aiff (for the soundtrack)."""
    aiff = os.path.join(OUT, name + ".aiff")
    r = ["-r", str(rate)] if rate else []
    subprocess.run(["say", "-v", voice, *r, "-o", aiff, text], check=True)
    if wav:
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", aiff, "-ar", "16000", "-ac", "1",
                        "-sample_fmt", "s16", os.path.join(OUT, name + ".wav")], check=True)
    return aiff


def hear(name, driver, threshold=0.75):
    """Run out/name.wav through the ear: (cmd or None, conf, sim, log line)."""
    model, spk = models()
    with wave.open(os.path.join(OUT, name + ".wav")) as w:
        pcm = w.readframes(w.getnframes())
    rec = ear.make_recognizer(model)
    rec.AcceptWaveform(pcm)
    res = json.loads(rec.FinalResult())
    cmd, conf, a, b, why = ear.parse(res, 0.6)
    heard = f'heard "{res.get("text", "")}" {conf:.2f}'
    if cmd is None:
        return None, conf, None, f"{heard} -> rejected: {why}"
    v = ear.xvector(model, spk, ear.words_pcm(pcm, 0.0, a, b))
    sim = ear.cosine(v, driver[cmd]) if v and cmd in driver else 0.0
    if sim < threshold:
        return None, conf, sim, f"{heard}, not the driver (voice match {sim:.2f}) -> ignored"
    return cmd, conf, sim, f"{heard}, driver (voice match {sim:.2f}) -> {cmd}"


def enroll(path=os.path.join(OUT, "driver.json")):
    files = []
    for phrase in ear.ENROLL:
        for i, rate in enumerate((150, 180, 210)):
            n = f"enroll_{phrase.replace(' ', '_')}_{i}"
            speak(phrase, DRIVER_VOICE, n, rate)
            files.append(os.path.join(OUT, n + ".wav"))
    model, spk = models()
    vecs = ear.enroll_wavs(model, spk, files)
    ear.save_driver(vecs, path)
    return vecs


def load_driver_or_enroll():
    return ear.load_driver(os.path.join(OUT, "driver.json")) or enroll()


if __name__ == "__main__":  # self-check: the driver is accepted, the passenger ignored
    d = enroll()
    for who, voice in (("driver", DRIVER_VOICE), ("passenger", PASSENGER_VOICE)):
        for p in ("yes", "no", "signal right"):
            n = f"t_{who}_{p.replace(' ', '_')}"
            speak(p, voice, n)
            cmd, conf, sim, line = hear(n, d)
            print(who, "|", line)
            assert (cmd is not None) == (who == "driver"), line
    print("PASS")
