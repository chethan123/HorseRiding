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
[ $fake = 1 ] && short="dur=6&"   # the stand-in's Races last 6 s
check() {  # check <regex> <output>
  if ! grep -qE -- "$1" <<<"$2"; then
    echo "FAIL: expected /$1/ in:"
    echo "$2"
    exit 1
  fi
}
step() { echo "--- $*"; }

step preflight
out=$(hb preflight --headless --browser "$browser" --page "$page" || true)
check 'ready: yes' "$out"

step warmup
out=$(hb warmup "${common[@]}" --force --minutes 0.2 --query "$short" --foreground)
check 'Warm-up done' "$out"

step "run (normal)"
out=$(hb run d-full "${common[@]}" --query "$short" --foreground)
check 'frames: [0-9.]+% on time' "$out"
check 'cpu: average' "$out"
check 'GPU:' "$out"

step "note and best"
check 'noted on d-full' "$(hb note "smooth=smooth; wrong=no; picture=sharp")"
check 'best configuration: d-full' "$(hb best --set d-full)"

step "stress, from the best configuration"
out=$(hb run d-stress "${common[@]}" --best --query "${short}rivals=15&traffic=40" --criterion stress --foreground)
check 'frames:' "$out"

step "soak, two Races"
out=$(hb run d-soak "${common[@]}" --best --query "${short}races=2" --criterion soak --gc --foreground)
check 'heap growth first to last Race' "$out"

step "a run with a Chromium flag"
out=$(hb run d-nogpu "${common[@]}" --query "$short" --flag=--disable-gpu --foreground)
check 'gpu_compositing' "$out"

step "launch, then stop"
hb launch d-launch "${common[@]}" --allow-warm >/dev/null
check 'title screen after' "$(hb wait --max 60)"
check '^done: d-launch' "$(hb stop)"

step "key test"
keys_query=""
[ $fake = 1 ] && keys_query="demo=1"
hb keys d-keys "${common[@]}" --query "$keys_query" --seconds 30 >/dev/null
if [ $fake = 1 ]; then
  check '^seen:' "$(hb wait --max 20 --expect ArrowUp+ArrowLeft+KeyZ)"
else
  hb wait --max 5 >/dev/null || true
fi
check 'missing:' "$(hb stop)"

step "play, started without Enter"
out=$(hb play d-play "${common[@]}" --best --query "${short}autostart=1" --foreground)
check 'on time' "$out"

step "stop a run part-way"
long=""
[ $fake = 1 ] && long="dur=60"
hb run d-stop "${common[@]}" --query "$long" >/dev/null
sleep 8
check '^stopped: d-stop' "$(hb stop)"

step "results and report"
check 'd-full' "$(hb results d-)"
out=$(hb report d- 2>/dev/null)
check '\| d-full \|' "$out"
check 'Human: smooth=smooth' "$out"

echo "dry run passed; results in $HRBENCH_HOME"
