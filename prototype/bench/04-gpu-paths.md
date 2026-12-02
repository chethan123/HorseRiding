# Playbook 04: GPU paths

- **Measures:** the bench with Chromium's GPU canvas turned off, and with the GPU off altogether (#4 run 6). The runner records which path Chromium really used.
- **The human:** watches each run and says how it looked.
- **Takes:** about 15 minutes.
- **Needs:** playbook 03, for the best configuration.

Read [common.md](common.md) first.

## Steps

1. Say: "This one runs the race with the graphics chip doing less, to see how much it's helping. Up to four runs, 3 minutes each."
2. Run `hb warmup`, then `hb wait` until it prints `done`. It skips itself when the Pi is warm.
3. Run `hb best` to see the best configuration. Then do the runs below. Skip run C if the best configuration is `03-lite` or `03-lite-320`, because run A or B already covers it.

| Run | Command | Say |
|---|---|---|
| A | `hb run 04-lite-nocanvasgpu --query "lite=1" --flag=--disable-accelerated-2d-canvas` | lite detail, with the picture drawn without the graphics chip |
| B | `hb run 04-lite-320-nocanvasgpu --query "lite=1&w=320" --flag=--disable-accelerated-2d-canvas` | lite detail at low resolution, drawn without the graphics chip |
| C | `hb run 04-best-nocanvasgpu --best --flag=--disable-accelerated-2d-canvas` | your favourite setting, drawn without the graphics chip |
| D | `hb run 04-best-nogpu --best --flag=--disable-gpu` | your favourite setting, with the graphics chip off completely |

   For each run:

   1. Say what's starting.
   2. Run `hb wait` until the run ends.
   3. Say the `say:` line.
   4. Ask the three standard questions, plus: "Apart from smoothness, did it look any different from before? Yes or no." Record `different=<answer>`, and what was different if yes.
4. Check the `GPU:` line in each run's summary.
   - Runs A, B and C: `2d_canvas` should show the canvas isn't accelerated, for example `unavailable_software` or `disabled_software`.
   - Run D: `gpu_compositing` should show the same.

   If a flag didn't take effect, say so in your report.

## Report

Run `hb report 04-` and post it as in common.md. Then say: "Next is playbook 5, the stress test. It takes about 5 minutes."
