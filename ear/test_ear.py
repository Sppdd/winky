"""Run: .venv/bin/python test_ear.py   (WAVs in testdata/ are made with macOS `say` + ffmpeg, see README)."""
import glob, json, os, unittest, wave
from vosk import Model, SpkModel, SetLogLevel
import ear

HERE = os.path.dirname(os.path.abspath(__file__))
SetLogLevel(-1)
MODEL = Model(ear.MODEL_DIR)
SPK = SpkModel(ear.SPK_DIR)


def recognise(name, min_conf=0.6):
    rec = ear.make_recognizer(MODEL)
    out = []
    with wave.open(os.path.join(HERE, "testdata", name + ".wav")) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (16000, 1, 2)
        while data := w.readframes(1600):
            if rec.AcceptWaveform(data):
                out.append(json.loads(rec.Result()))
    out.append(json.loads(rec.FinalResult()))
    got = [(r.get("text"),) + ear.parse(r, min_conf) for r in out]
    print(f"  {name:18} -> " + "; ".join(f'"{t}" {c} {conf:.2f} {why or ""}' for t, c, conf, _, _, why in got if t))
    return [c for _, c, *_ in got if c]


class Recognition(unittest.TestCase):
    def test_phrases(self):
        for name, cmd in [("yes", "yes"), ("no", "no"), ("cancel", "cancel"),
                          ("signal_left", "left"), ("signal_right", "right")]:
            self.assertEqual(recognise(name), [cmd], name)

    def test_other_speech_ignored(self):
        self.assertEqual(recognise("turn_the_radio_on"), [])


class Logic(unittest.TestCase):
    def w(self, word, conf, end=1.2):
        return {"word": word, "conf": conf, "start": end - 0.3, "end": end}

    def test_parse(self):
        self.assertEqual(ear.parse({"text": ""}, 0.6), (None, 0.0, 0.0, 0.0, None))
        r = {"text": "signal left", "result": [self.w("signal", 0.9, 0.8), self.w("left", 0.8)]}
        self.assertEqual(ear.parse(r, 0.6), ("left", 0.8, 0.5, 1.2, None))
        self.assertIsNone(ear.parse(r, 0.85)[0])  # min word conf below threshold
        self.assertEqual(ear.parse({"text": "[unk]", "result": [self.w("[unk]", 1.0)]}, 0.6)[4], "not a command")
        blip = {"text": "[unk] no", "result": [self.w("[unk]", 0.5, 0.06) | {"start": 0}, self.w("no", 1.0)]}
        self.assertEqual(ear.parse(blip, 0.6)[0], "no")
        talk = lambda gap: {"text": "[unk] yes", "result": [self.w("[unk]", 1.0, 1.0) | {"start": 0},
                                                             self.w("yes", 1.0, 1.3 + gap) | {"start": 1.0 + gap}]}
        self.assertEqual(ear.parse(talk(0.5), 0.6)[0], "yes")  # pause after other talk: command counts
        self.assertIsNone(ear.parse(talk(0.0), 0.6)[0])         # run together ("...yes") is not a command
        self.assertEqual(ear.parse({"text": "yes yes", "result": [self.w("yes", 1), self.w("yes", 1)]}, 0.6)[4],
                         "not a command")

    def test_should_speak(self):
        self.assertIsNone(ear.should_speak({"winky_on": True, "lamp_by": "none", "mode": "voice"}))
        self.assertIsNone(ear.should_speak({}))  # older server without the new fields
        self.assertEqual(ear.should_speak({"winky_on": False}), "winky off")
        self.assertEqual(ear.should_speak({"lamp_by": "stalk"}), "driver used the stalk")

    def test_words_pcm(self):
        pcm = bytes(range(256)) * 250  # 2 s of s16 at 16 kHz = 64000 bytes
        self.assertEqual(len(ear.words_pcm(pcm, 0.0, 0.5, 1.0)), 16000)
        self.assertEqual(ear.words_pcm(pcm, 10.0, 10.5, 11.0), ear.words_pcm(pcm, 0.0, 0.5, 1.0))
        self.assertAlmostEqual(ear.cosine([1, 0], [1, 0]), 1.0)
        self.assertEqual(ear.cosine([0, 0], [1, 0]), 0.0)

    def test_age(self):
        self.assertEqual(ear.age_ms(2.0, 1.5, 0.1), 600)  # 0.5 s trailing audio + 0.1 s capture lag
        self.assertEqual(ear.age_ms(1.0, 1.2, 0.0), 0)    # never negative


class Speaker(unittest.TestCase):
    """Driver = macOS voice Samantha, enrolled at speech rates 160 and 210; Samantha at 185 is unseen.
    Passengers = Daniel (UK), Karen (AU), Moira (IE). WAVs in testdata/spk/<voice>_<phrase>_<rate>.wav."""
    TH = 0.75  # ear.py --spk-threshold default

    def test_driver_only(self):
        f = lambda v, r: sorted(glob.glob(os.path.join(HERE, "testdata", "spk", f"{v}_*_{r}.wav")))
        driver = ear.enroll_wavs(MODEL, SPK, f("Samantha", 160) + f("Samantha", 210))
        self.assertEqual(sorted(driver), sorted(ear.ENROLL.values()))

        def sims(voice, rate):
            out = {}
            for w in f(voice, rate):
                with wave.open(w) as wf:
                    pcm = wf.readframes(wf.getnframes())
                rec = ear.make_recognizer(MODEL)
                rec.AcceptWaveform(pcm)
                cmd, _, a, b, _ = ear.parse(json.loads(rec.FinalResult()), 0.6)
                self.assertIsNotNone(cmd, w)
                v = ear.xvector(MODEL, SPK, ear.words_pcm(pcm, 0.0, a, b))
                out[cmd] = round(ear.cosine(v, driver[cmd]), 2) if v else 0.0
            print(f"  {voice:8} rate {rate}: {out}")
            return list(out.values())

        same = sims("Samantha", 185)
        others = [s for v in ("Daniel", "Karen", "Moira") for r in (160, 185, 210) for s in sims(v, r)]
        print(f"  same speaker min {min(same)}, other speakers max {max(others)}, threshold {self.TH}")
        self.assertTrue(all(s >= self.TH for s in same))
        self.assertTrue(all(s < self.TH for s in others))


if __name__ == "__main__":
    unittest.main(verbosity=2)
