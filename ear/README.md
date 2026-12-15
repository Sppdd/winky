# Winky's ear (Mac)

Listens to the microphone all the time, offline, for five commands only: **yes**, **no**, **cancel**,
**signal left**, **signal right** (anything else is ignored). Sends them to the QNX core
(`/intent`, see `../SPEC.md`), sends a heartbeat every 250 ms and reads each new prompt aloud with
`say`, muting the mic while it speaks so it never hears itself.

**Privacy:** audio is recognised in memory on this Mac by Vosk. It is never saved and never sent
anywhere; only the recognised command word goes over HTTP to localhost. The driver's voice print
`driver.json` holds only averaged voice vectors (128 numbers per phrase), no audio, and is git-ignored.

## Setup (3 commands, from `ear/`)

```sh
uv venv --python 3.11 .venv && uv pip install --python .venv/bin/python vosk sounddevice
mkdir -p models && for m in vosk-model-small-en-us-0.15 vosk-model-spk-0.4; do curl -L -o models/m.zip https://alphacephei.com/vosk/models/$m.zip && unzip -q -d models models/m.zip && rm models/m.zip; done
./run.sh --enroll && ./run.sh   # enrol the driver once, then run (QNX core on http://localhost:8791)
```

**Microphone permission:** the first time, macOS asks whether Terminal (or iTerm, or whichever
app runs the command) may use the microphone. Click Allow. If you clicked Don't Allow, turn it on
in System Settings > Privacy & Security > Microphone, then restart the terminal app.

## Driver-only (speaker check)

`./run.sh --enroll` asks the driver, out loud and on screen, to say each of the five phrases 3 times,
and saves the averaged voice vectors to `driver.json` (one per phrase: a one-word x-vector depends on
the word as much as on the voice, so like is compared with like). After that, a command whose voice is
less similar than `--spk-threshold` (default 0.75) is ignored, e.g. a passenger saying "yes":
`heard "yes" 1.00 but not the driver (sim 0.45) -> ignored`. Accepted intents carry `spk=<similarity>`.
Without `driver.json` the ear warns at start and accepts any voice. `--enroll-wavs a.wav b.wav ...`
enrols from 16 kHz mono WAVs instead (used by the tests).

**Tradeoff:** the default was picked with macOS voices (driver Samantha: 0.95 to 0.98; Daniel, Karen,
Moira: 0.10 to 0.68). Synthetic voices are far more consistent than people, so a real driver will
score lower (cold, tired, road noise). Check the threshold in the car with the real driver and a real
passenger, read the `sim` values in the log, and set `--spk-threshold` between them. Too high and the
driver gets ignored (the stalk still works); too low and a passenger can signal.

## Use

Winky is an assistant beside the indicator stalk, never a replacement: the stalk always wins.
The ear stays quiet (does not speak a prompt) when `/state` shows `winky_on=false`,
`lamp_by="stalk"` or `mode="quiet"`.

**Test keys** (same terminal, no Enter; a test and demo aid, not the car's control):
`y` yes, `n` no, `l` left, `r` right, `c` cancel (sent as `src=tap`, like the dashboard buttons);
`a` / `d` / `s` simulate the stalk left / right / off (`src=stalk`); `q` quits.

| Flag | |
|---|---|
| `--url URL` | QNX core (default `http://localhost:8791`) |
| `--no-mic` | keyboard and spoken prompts only |
| `--list-devices`, `--device N` | pick the input device |
| `--min-conf 0.6` | drop voice results below this confidence |
| `--enroll`, `--enroll-wavs WAV...` | record the driver's voice print, then exit |
| `--spk-threshold 0.75` | min voice similarity to the driver |

Log, one line per event: `heard "signal left" 1.00 age 412ms -> left #3 accepted (phase on)`,
or `heard "[unk]" 1.00 -> rejected: not a command`.

## Test

```sh
.venv/bin/python test_ear.py                                   # recognition, speaker check, logic
.venv/bin/python mock_server.py --port 8799 &                  # fake QNX core, a prompt every 6 s
./run.sh --no-mic --url http://localhost:8799
```

Test WAVs were made with `say -o x.aiff "signal left"` then
`ffmpeg -i x.aiff -ar 16000 -ac 1 -sample_fmt s16 testdata/signal_left.wav`. Speaker WAVs
`testdata/spk/<voice>_<phrase>_<rate>.wav`: `say -v <voice> -r <rate>`, ffmpeg adds
`-af "adelay=300,apad=pad_dur=0.8"`.
