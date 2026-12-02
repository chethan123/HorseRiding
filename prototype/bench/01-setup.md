# Playbook 01: Setup

- **Measures:** nothing yet. Installs the bench on the Pi, records the setup, and checks the Pi is fit to measure.
- **The human:** at the Pi, answering four quick questions.
- **Takes:** about 5 minutes.
- **Run it:** first, and again after any change to the Pi's power supply, cooling, OS or Chromium.

Read [common.md](common.md) first. This playbook never opens Chromium, so playbook 02 can still time a cold launch.

## Steps

1. Get the Pi's SSH target from the human if you don't have it, and check the connection (common.md).
2. Say: "Setting up the bench on the Pi. Nothing will show on screen yet."
3. Install the bench at tag `bench-v1`:

   ```sh
   ssh <pi> 'set -e; mkdir -p ~/hr-bench; if [ -d ~/hr-bench/repo/.git ]; then git -C ~/hr-bench/repo fetch -q --depth 1 origin tag bench-v1; git -C ~/hr-bench/repo checkout -q bench-v1; else git clone -q --depth 1 --branch bench-v1 https://github.com/chethan123/HorseRiding.git ~/hr-bench/repo; fi; ln -sf ~/hr-bench/repo/prototype/bench/hrbench.py ~/hr-bench/hb; ~/hr-bench/hb version'
   ```

   If it says `git: command not found`, use the archive instead:

   ```sh
   ssh <pi> 'set -e; mkdir -p ~/hr-bench; cd ~/hr-bench; rm -rf repo HorseRiding-bench-v1; curl -fsSL https://github.com/chethan123/HorseRiding/archive/refs/tags/bench-v1.tar.gz | tar -xz; mv HorseRiding-bench-v1 repo; echo bench-v1 > repo/.hrbench-ref; ln -sf ~/hr-bench/repo/prototype/bench/hrbench.py ~/hr-bench/hb; ~/hr-bench/hb version'
   ```

   Either one ends by printing a line that starts `hrbench`. Anything else: stop and report.
4. Check the Pi: `hb preflight`.
   - **`ready: no`:** tell the human the first problem and its `fix:` line, one sentence each. Wait for them to fix it, then run `hb preflight` again. Stop after two tries.
   - **A warning that the Pi has been short of power or throttled:** tell the human that runs will be marked invalid until the power supply or cooling is fixed, and ask whether to carry on.
   - **Other warnings:** mention them only if the human asks.
5. Ask these one at a time, and record each answer with `hb note --env "<answer>"`:
   - "What's powering the Pi: the official Raspberry Pi supply, or something else?" Record `psu=<answer>`.
   - "Has it got a heatsink or a fan, and is it in a case?" Record `cooling=<answer>`.
   - "What's the screen, and roughly how far away do you sit?" Record `screen=<answer>`.
   - "Is screen blanking turned off? Yes, no, or not sure." Record `blanking=<answer>`. If it isn't "yes", say: "Please turn it off in Raspberry Pi Configuration, under Display, or the screen may sleep during long runs. Tell me when it's done."
6. Ask: "Have you agreed the pass line on issue 4? Yes or no."
   - If no, say: "It says a run passes when 99 percent of frames arrive within 35 milliseconds, and no frame takes over a tenth of a second after the first five seconds. Is that OK? Yes or no."
   - Record `hb note --env "passline=<agreed on #4 | agreed by voice | not agreed: their words>"`. If it's not agreed, carry on: the raw numbers are kept, so verdicts can be worked out again later.
7. Say: "Setup's done. Next is playbook 2, the cold launch. Please don't open Chromium before then."

## Report

Run `hb report 01-` and post it as in common.md. With no runs yet, it holds the setup and your notes.
