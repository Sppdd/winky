#!/bin/sh
# Runs Winky's fault scenarios against the live QNX target and prints what QNX measured.
#   tools/fault_demo.sh [base-url]        default http://localhost:8791 (QEMU forwards it to the target's 8790)
# It fakes the ear's heartbeat itself, so the ear need not run. Each scenario resets the replay.
B=${1:-http://localhost:8791}
c() { curl -s -m 2 --retry 2 --retry-all-errors "$B/$1"; }
j() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }
st() { c state | j "$1"; }
wait_for() {  # wait_for <python expr on d> <seconds>
    n=0; while [ $n -lt $(($2 * 10)) ]; do
        [ "$(c state | j "bool($1)" 2>/dev/null)" = True ] && return 0; sleep 0.1; n=$((n + 1)); done
    echo "  (timed out waiting for: $1)"; return 1
}
start() { c "cmd?a=reset" >/dev/null; c "cmd?a=load_off" >/dev/null; c "cmd?a=winky_on" >/dev/null
          c "cmd?a=ear_unmute" >/dev/null; c "intent?cmd=off&src=stalk" >/dev/null
          c "cmd?a=seek&s=$1" >/dev/null; c "cmd?a=speed&x=${2:-2}" >/dev/null; c "cmd?a=play" >/dev/null; }
last() { st "' | '.join(e['kind']+': '+e['text'] for e in d['events'][-${1:-3}:])"; }

( while :; do c "hb?src=ear" >/dev/null; sleep 0.25; done ) & HB=$!
trap 'kill $HB 2>/dev/null; wait $HB 2>/dev/null; c "cmd?a=pause" >/dev/null; c "cmd?a=load_off" >/dev/null' EXIT

echo "1. Driver says yes: lamp on, then off when the turn is done"
start 984; wait_for "d['phase']=='prompt'" 30 && sleep 1 && c "intent?cmd=yes&src=voice&age_ms=300" >/dev/null
wait_for "any(e['kind']=='cancel_turn_done' for e in d['events'])" 40
echo "   $(st "'confirm->lamp %.3f ms, turn-done cancel %.3f ms' % (d['metrics']['confirm_to_lamp_ms']['last'], d['metrics']['cancel_ms']['last'])")"

echo "2. Driver confirms, then goes straight: signal cancelled, Winky reroutes"
start 1816; c "cmd?a=deviate" >/dev/null
wait_for "d['phase']=='prompt'" 30 && c "intent?cmd=yes&src=tap&age_ms=0" >/dev/null
wait_for "d['phase']=='rerouting'" 40
echo "   $(st "'deviation cancel %.3f ms, lamp now %s' % (d['metrics']['cancel_ms']['last'], d['lamp'])")"

echo "3. A late yes (spoken 5 s ago) is refused: a late signal is worse than none"
start 984; wait_for "d['phase']=='prompt'" 30 && echo "   $(c "intent?cmd=yes&src=voice&age_ms=5000")"

echo "4. The stalk takes the indicator from Winky"
start 984; wait_for "d['phase']=='prompt'" 30 && c "intent?cmd=yes&src=tap&age_ms=0" >/dev/null
echo "   $(c "intent?cmd=left&src=stalk")  -> $(st "d['lamp']+' by '+d['lamp_by']")"
echo "   voice no while the stalk holds it: $(c "intent?cmd=no&src=voice&age_ms=300")"

echo "5. Voice process dies: Winky goes quiet, nothing else changes"
kill $HB; wait $HB 2>/dev/null; sleep 1.5; echo "   mode $(st "d['mode']") | $(last 1)"
( while :; do c "hb?src=ear" >/dev/null; sleep 0.25; done ) & HB=$!

echo "6. CPU hog on every core at priority 20, below the signal threads: the blink holds"
start 984; c "cmd?a=load_on" >/dev/null; c "cmd?a=clear" >/dev/null
wait_for "d['phase']=='prompt'" 30 && c "intent?cmd=yes&src=tap&age_ms=0" >/dev/null; sleep 8
echo "   $(st "'blink period %.2f-%.2f ms (n %d, target 666.7), confirm->lamp max %.3f ms' % (d['metrics']['blink_period_ms']['min'], d['metrics']['blink_period_ms']['max'], d['metrics']['blink_period_ms']['n'], d['metrics']['confirm_to_lamp_ms']['max'])")"
c "cmd?a=load_off" >/dev/null

echo "7. Winky switched off: the stalk works as always"
c "cmd?a=winky_off" >/dev/null; echo "   $(c "intent?cmd=right&src=stalk") -> $(st "d['lamp']+' by '+d['lamp_by']")"
c "intent?cmd=off&src=stalk" >/dev/null; c "cmd?a=winky_on" >/dev/null
