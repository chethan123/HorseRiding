#!/usr/bin/env bash
# Dry run of the Pi runner, covering every command the playbooks use, without
# a Pi: headless Chromium and a throwaway results folder. It uses the stand-in
# page (about 2 minutes) or the real bench (about 20 minutes).
#
#   prototype/bench/test/dry-run.sh <chromium-binary> [page.html]
#
# Every run is marked INVALID, because headless isn't the Pi's screen; the
# point is that each command works end to end. Chromium's sandbox is off by
# default (DRY_RUN_FLAGS=--no-sandbox), since some systems block it; on the
# Pi, set DRY_RUN_FLAGS= to keep it on. Not covered: hb audio and hb display,
# which need the Pi's desktop.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
browser=${1:?usage: dry-run.sh <chromium-binary> [page.html]}
page=$(realpath "${2:-$here/fake-bench.html}")
fake=0
[ "$page" = "$(realpath "$here/fake-bench.html")" ] && fake=1
HRBENCH_HOME=$(mktemp -d)
export HRBENCH_HOME
flags=${DRY_RUN_FLAGS---no-sandbox}
hb() { python3 "$here/../hrbench.py" "$@"; }
common=(--headless --browser "$browser" --page "$page")
[ -n "$flags" ] && common+=("--flag=$flags")
short=""
long=""
if [ $fake = 1 ]; then
  short="dur=6&"   # the stand-in's Races last 6 s
  long="dur=60"
fi
check() {  # check <regex> <output>
  if ! grep -qE -- "$1" <<<"$2"; then
    echo "FAIL: expected /$1/ in:"
    echo "$2"
    exit 1
  fi
}
step() { echo "--- $*"; }

step "no test started yet"
check 'no test started' "$(hb run full "${common[@]}" || true)"

step "pi-setup-check: preflight and setup notes"
check 'test: pi-setup-check' "$(hb begin pi-setup-check)"
check 'ready: yes' "$(hb preflight --headless --browser "$browser" --page "$page" || true)"
check 'noted for the Pi' "$(hb note --env "psu=dry run")"
out=$(hb report)
check "The Pi's setup" "$out"
check 'psu=dry run' "$out"

step "detail-and-resolution: warmup, a run, notes, best"
hb begin detail-and-resolution >/dev/null
check 'Warm-up done' "$(hb warmup "${common[@]}" --force --minutes 0.2 --query "$short" --foreground)"
out=$(hb run full "${common[@]}" --query "$short" --foreground)
check 'frames: [0-9.]+% on time' "$out"
check 'cpu: average' "$out"
check 'GPU:' "$out"
check 'noted on full' "$(hb note "smooth=smooth; wrong=no; picture=sharp")"
check 'noted for the detail-and-resolution test' "$(hb note --agent "dry run: nothing to report")"
check 'best configuration: full' "$(hb best --set full)"

step "crowd-stress, from the best configuration"
hb begin crowd-stress >/dev/null
check 'frames:' "$(hb run stress "${common[@]}" --best --query "${short}rivals=15&traffic=40" --criterion stress --foreground)"

step "five-race-soak, two Races"
hb begin five-race-soak >/dev/null
check 'heap growth first to last Race' "$(hb run soak "${common[@]}" --best --query "${short}races=2" --criterion soak --gc --foreground)"

step "gpu-acceleration, with a Chromium flag"
hb begin gpu-acceleration >/dev/null
check 'gpu_compositing' "$(hb run best-nogpu "${common[@]}" --best --query "$short" --flag=--disable-gpu --foreground)"

step "launch-time: launch, then stop"
hb begin launch-time >/dev/null
hb launch warm "${common[@]}" --allow-warm >/dev/null
check 'title screen after' "$(hb wait --max 60)"
check '^done: warm' "$(hb stop)"

step "keyboard-combos"
hb begin keyboard-combos >/dev/null
keys_query=""
[ $fake = 1 ] && keys_query="demo=1"
hb keys combos "${common[@]}" --query "$keys_query" --seconds 30 >/dev/null
if [ $fake = 1 ]; then
  check '^seen:' "$(hb wait --max 20 --expect ArrowUp+ArrowLeft+KeyZ)"
else
  hb wait --max 5 >/dev/null || true
fi
check 'missing:' "$(hb stop)"

step "play-it-yourself, started without Enter"
hb begin play-it-yourself >/dev/null
check 'on time' "$(hb play race "${common[@]}" --best --query "${short}autostart=1" --foreground)"

step "low-end-mode: stop a run part-way"
hb begin low-end-mode >/dev/null
hb run normal "${common[@]}" --query "$long" >/dev/null
sleep 8
check '^stopped: normal' "$(hb stop)"

step "results, report, tests and handback"
hb begin detail-and-resolution >/dev/null
check '^full: ' "$(hb results)"
out=$(hb report)
check 'Pi test results: Detail and resolution sweep' "$out"
check '\| full \|' "$out"
check 'What the human said' "$out"
check 'What the agent noticed' "$out"
check 'copy it with: mkdir -p hr-pi-results && scp' "$out"
ls "$HRBENCH_HOME"/reports/*-detail-and-resolution.md >/dev/null
check 'Title screen' "$(hb report launch-time)"
check 'detail-and-resolution: Detail and resolution sweep .*run' "$(hb tests)"
out=$(hb handback)
check 'every test so far' "$out"
check 'all-tests.md' "$out"

echo "dry run passed; results in $HRBENCH_HOME"
