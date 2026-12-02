# Pi playbooks

There's one playbook per test of the race-feel prototype on the Raspberry Pi 3. Tell an agent which one to run, by name:

- The agent runs the test over SSH and measures.
- You watch the Pi's screen and answer by voice.
- At the end, the agent saves a results file you can give back to Claude.

Together, the playbooks answer [Measure the prototype on the real Raspberry Pi 3](https://github.com/chethan123/HorseRiding/issues/4). The playbooks fetch the bench from the tag `bench-v1`, which [Turn the prototype into a Pi benchmark](https://github.com/chethan123/HorseRiding/issues/14) made.

## The playbooks

| Playbook | What it tests | Your part | Time |
|---|---|---|---|
| [`pi-setup-check`](playbooks/pi-setup-check.md) | installs the bench; records the Pi, OS, Chromium, screen, power and cooling; checks for throttling | answer six questions | 5 min |
| [`launch-time`](playbooks/launch-time.md) | seconds from starting Chromium to the Title screen, cold and warm (#4 run 11) | watch it start; maybe restart the Pi | 5 min |
| [`detail-and-resolution`](playbooks/detail-and-resolution.md) | five detail and resolution settings (#4 runs 1–5) | rate each run, and pick the best-looking one that passes | 30 min |
| [`gpu-acceleration`](playbooks/gpu-acceleration.md) | the race with the graphics chip partly, then fully, off (#4 run 6) | rate each run | 15 min |
| [`crowd-stress`](playbooks/crowd-stress.md) | 15 Rivals and 40 cars (#4 run 7) | rate it | 5 min |
| [`five-race-soak`](playbooks/five-race-soak.md) | five Races in a row: memory growth, swapping and heat (#4 run 8) | compare the first and last Race | 17 min |
| [`sound-check`](playbooks/sound-check.md) | crackles and sound lag on HDMI and the headphone jack (#4 run 9) | listen | 10 min |
| [`keyboard-combos`](playbooks/keyboard-combos.md) | the eight three-key combinations the game needs (#4 run 10) | press keys when asked | 5 min |
| [`scenery-cost`](playbooks/scenery-cost.md) | what each piece of scenery costs (if time allows) | rate each run, and say whether each piece is worth it | 25 min |
| [`screen-720p`](playbooks/screen-720p.md) | a 1280×720 screen mode (if time allows) | rate both runs | 8 min |
| [`low-end-mode`](playbooks/low-end-mode.md) | Chromium's low-end device mode switched off (if time allows) | rate both runs | 8 min |
| [`play-it-yourself`](playbooks/play-it-yourself.md) | input lag, as you feel it (optional) | play one Race | 6 min |

Order:

- Run `pi-setup-check` first.
- Run `launch-time` straight after the Pi starts.
- Run `detail-and-resolution` before the tests that use the configuration you pick there: every test below it in the table, except `keyboard-combos`.
- Otherwise, use any order, on any day. You can rerun any test; its results file keeps the latest attempt of each run.

## Before your first session

- **The Pi:**
  - Raspberry Pi OS with the desktop, and Raspberry Pi's own Chromium (`sudo apt install chromium` if it's missing).
  - Logged in to the desktop, with the screen and keyboard plugged in, on its proper power supply.
- **The agent:** Claude, Gemini, or any agent with a shell that can reach the Pi by `ssh` with a key, without a password prompt.
  - You'll be away from the keyboard, so let it run `ssh` and `scp` to the Pi without asking you each time. In Claude Code, for example, allow `Bash(ssh pi@raspberrypi.local:*)` and `Bash(scp:*)`.
  - Optionally, allow `gh` too, so it can post each results file on #4.
- **The pass line:** agree it on #4 at your keyboard, or by voice during `pi-setup-check`.

## Starting a playbook

Start the agent in its conversation (voice) mode. Paste this prompt, with the playbook's name and your Pi's SSH target, then go to the Pi:

> Run the HorseRiding Pi playbook `detail-and-resolution` on the Pi at `pi@raspberrypi.local`. Get it with `ssh pi@raspberrypi.local 'curl -fsSL https://raw.githubusercontent.com/chethan123/HorseRiding/bench-v1/prototype/bench/playbooks/detail-and-resolution.md'` and follow it. I'm at the Pi, talking to you by voice.

Each playbook holds everything the agent needs, so it reads just that one file.

## Giving the results back to Claude

Every playbook ends with the agent saving a results file for that test. It goes to up to three places:

- **On the Pi**, in `~/hr-bench/reports/`. This always happens.
- **On the agent's machine**, in an `hr-pi-results` folder where it's working. This happens unless the copy fails.
- **On #4**, as a comment, if the agent can use `gh`.

Each file has:

- the setup: the Pi, OS, Chromium, screen and bench version
- a summary line for each run, with its verdict
- every run's numbers: frames, CPU, memory, swap, heat and the GPU path
- what you said, and what the agent noticed
- problems, and runs that didn't count
- the raw JSON

To give the results back:

- **If they're on #4:** just tell Claude.
- **Otherwise:** attach or paste the files from `hr-pi-results`.
- **For every test so far in one file:** ask any agent that can reach the Pi to run `~/hr-bench/hb handback`, then copy the file it names.

## What the agent may do on the Pi

- It runs the bench runner and read-only checks, all inside `~/hr-bench/`.
- It may switch the audio output or the screen mode, and it puts them back.
- It can't use sudo, install anything, or restart the Pi: it asks you instead.

Each playbook spells out these rules for the agent.

## Files

- [playbooks/](playbooks/): the twelve playbooks.
- [playbook-rules.md](playbook-rules.md): the rules every playbook shares. Edit them here, then run `test/check-playbooks.py --fix` to copy them into each playbook.
- [bench-interface.md](bench-interface.md): what the runner needs from the bench page, [../race-feel.html](../race-feel.html), and what the page reports.
- [hrbench.py](hrbench.py): the runner. `pi-setup-check` installs it on the Pi as `~/hr-bench/hb`. Standard-library Python.
- [test/](test/):
  - a stand-in bench page
  - a dry run of every runner command, without a Pi
  - a check that the playbooks match the runner
