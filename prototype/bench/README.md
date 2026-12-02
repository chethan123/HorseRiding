# Pi playbooks

These measure the race-feel prototype on the Raspberry Pi 3 with an agent doing the work. The agent runs each test over SSH and measures frame times, CPU, memory, temperature and throttling. You watch the Pi's screen and say how it looks. Together they answer [Measure the prototype on the real Raspberry Pi 3](https://github.com/chethan123/HorseRiding/issues/4).

They're ready once [Turn the prototype into a Pi benchmark](https://github.com/chethan123/HorseRiding/issues/14) has tagged the bench `bench-v1`.

## Before your first session

- **The Pi:**
  - Raspberry Pi OS with the desktop, and Raspberry Pi's own Chromium (`sudo apt install chromium` if it's missing).
  - Logged in to the desktop, with the screen and keyboard plugged in, on its proper power supply.
  - Screen blanking off (Raspberry Pi Configuration → Display), so the screen doesn't sleep during the 10-minute warm-up.
- **The agent:** Claude, Gemini or any agent with a shell that can `ssh` to the Pi with a key, without a password prompt.
  - Let it run `ssh` to the Pi without asking you each time, since you'll be away from the keyboard. For example, in Claude Code allow `Bash(ssh pi@raspberrypi.local:*)`.
  - If `gh` works on its machine, it posts each report on #4 itself.
- **The pass line:** agree it on #4 at your keyboard, or by voice during playbook 01.

## Starting a playbook

Start the agent in its conversation (voice) mode, paste the prompt below with your playbook number and the Pi's SSH target, then go to the Pi.

> Run HorseRiding Pi playbook 03 on the Pi at `pi@raspberrypi.local`. Read it with `ssh pi@raspberrypi.local 'cat ~/hr-bench/repo/prototype/bench/common.md ~/hr-bench/repo/prototype/bench/03-*.md'` and follow it. I'm at the Pi, talking to you by voice.

Playbook 01 installs those files on the Pi, so for 01 use this instead:

> Run HorseRiding Pi playbook 01 on the Pi at `pi@raspberrypi.local`. Read it with `ssh pi@raspberrypi.local 'curl -fsSL https://raw.githubusercontent.com/chethan123/HorseRiding/bench-v1/prototype/bench/common.md https://raw.githubusercontent.com/chethan123/HorseRiding/bench-v1/prototype/bench/01-setup.md'` and follow it. I'm at the Pi, talking to you by voice.

## The playbooks

| # | Playbook | What the agent measures (run in #4) | Your part | Time |
|---|---|---|---|---|
| 01 | [Setup](01-setup.md) | installs the bench, checks the Pi | answer four questions about the setup | 5 min |
| 02 | [Cold launch](02-cold-launch.md) | start-up time to the Title screen (11) | watch it start; maybe restart the Pi | 5 min |
| 03 | [Detail and resolution](03-detail-and-resolution.md) | five configurations (1–5) | rate each run; pick the best-looking | 30 min |
| 04 | [GPU paths](04-gpu-paths.md) | canvas GPU off, all GPU off (6) | rate each run | 15 min |
| 05 | [Stress](05-stress.md) | 15 Rivals and 40 cars (7) | rate it | 5 min |
| 06 | [Soak](06-soak.md) | five Races back to back (8) | compare the first and last Race | 17 min |
| 07 | [Audio](07-audio.md) | crackles and sound lag, on HDMI and the jack (9) | listen | 10 min |
| 08 | [Keyboard](08-keyboard.md) | three-key combinations (10) | press keys when asked | 5 min |
| 09 | [Extras](09-extras.md) | features one at a time, 720p, low-end mode ("If time allows") | rate each run | 25 min |
| 10 | [Play it](10-play.md) (optional) | your feel for input lag while you play | play one Race | 6 min |

Run 01 first, and 02 straight after the Pi starts. The rest can go in any order and on different days. Playbooks 04–07, 09 and 10 use the configuration you pick in 03.

## What the agent may do on the Pi

- It runs the bench runner and read-only checks, all inside `~/hr-bench/`.
- It may switch the audio output and the screen mode, and it puts them back.
- No sudo, no installing, and no restarts: it asks you instead.

The full rules for agents are in [common.md](common.md).

## Where results go

Every run is saved on the Pi under `~/hr-bench/results/`. The agent posts one comment per playbook on #4 when it can. Otherwise any agent with access can run `~/hr-bench/hb report 03-` on the Pi and post the output.

## Files

- [common.md](common.md): rules every playbook follows, and the bench interface the runner relies on.
- [hrbench.py](hrbench.py): the runner. Playbook 01 installs it on the Pi as `~/hr-bench/hb`. Standard-library Python.
- [test/](test/): a stand-in bench page, and a dry run that tests the runner without a Pi.
