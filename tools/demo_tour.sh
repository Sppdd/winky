#!/bin/sh
# A narrated tour of Winky on the live QNX target, to watch on the dashboard (http://localhost:8791/).
# Starts the ear with --no-mic so Winky speaks its prompts; the driver's answers are sent for you.
#   tools/demo_tour.sh [base-url]
B=${1:-http://localhost:8791}
c() { curl -s -m 2 --retry 2 --retry-all-errors "$B/$1"; }
phase() { c state | python3 -c "import json,sys; print(json.load(sys.stdin)['phase'])" 2>/dev/null; }
until_phase() { n=0; while [ "$(phase)" != "$1" ] && [ $n -lt 400 ]; do sleep 0.1; n=$((n + 1)); done
                [ $n -ge 400 ] && echo "   (no $1 after 40 s; phase $(phase))"; }
tell() { echo "-- $(date +%T) $1"; say -v Daniel -r 190 "$1"; }
drive() { c "cmd?a=pause" >/dev/null; c "intent?cmd=off&src=stalk" >/dev/null; c "cmd?a=seek&s=$1" >/dev/null
          c "cmd?a=speed&x=${2:-2}" >/dev/null; c "cmd?a=play" >/dev/null; }

here=$(cd "$(dirname "$0")/.." && pwd)
"$here/ear/run.sh" --no-mic --url "$B" </dev/null >/tmp/winky-ear-tour.log 2>&1 & EAR=$!
trap 'kill $EAR 2>/dev/null; c "cmd?a=pause" >/dev/null; c "cmd?a=load_off" >/dev/null; c "cmd?a=winky_on" >/dev/null' EXIT
c "cmd?a=reset" >/dev/null; c "cmd?a=load_off" >/dev/null; c "cmd?a=winky_on" >/dev/null; c "cmd?a=clear" >/dev/null; sleep 2

tell "One. A right turn is coming. Winky asks, the driver says yes."
drive 984; until_phase prompt; sleep 2.5
tell "Yes."; c "intent?cmd=yes&src=voice&age_ms=400" >/dev/null
until_phase cancelled; tell "Turn done. Winky switched the signal off by itself."

c "cmd?a=pause" >/dev/null; tell "Two. The driver says yes, then goes straight instead."
drive 1816; c "cmd?a=deviate" >/dev/null; until_phase prompt; sleep 2
tell "Yes."; c "intent?cmd=yes&src=voice&age_ms=400" >/dev/null
until_phase rerouting; tell "Signal cancelled the moment it would mislead. Rerouting."; sleep 2

c "cmd?a=pause" >/dev/null; tell "Three. Winky signals right, the driver flicks the stalk left. The stalk always wins."
drive 984; until_phase prompt; sleep 2; c "intent?cmd=yes&src=voice&age_ms=400" >/dev/null; sleep 2
c "intent?cmd=left&src=stalk" >/dev/null; sleep 3; c "intent?cmd=off&src=stalk" >/dev/null

tell "Four. Every processor flooded with work below the signal's priority. Watch the blink."
c "cmd?a=load_on" >/dev/null; c "cmd?a=clear" >/dev/null
drive 984; until_phase prompt; sleep 2; c "intent?cmd=yes&src=voice&age_ms=400" >/dev/null; sleep 7
c state | python3 -c "import json,sys; b=json.load(sys.stdin)['metrics']['blink_period_ms']; print('   blink under load %.2f to %.2f ms' % (b['min'], b['max']))"
c "cmd?a=load_off" >/dev/null; c "cmd?a=pause" >/dev/null

tell "Five. The voice process dies. Winky goes quiet. Nothing else changes."
kill $EAR; sleep 2.5

tell "Six. Winky switched off. The stalk works as always."
c "cmd?a=winky_off" >/dev/null; c "intent?cmd=right&src=stalk" >/dev/null; sleep 4
c "intent?cmd=off&src=stalk" >/dev/null; c "cmd?a=winky_on" >/dev/null
tell "The AI listens. The driver decides. QNX keeps the promise."
