# Playbook 05: Stress

- **Measures:** the best configuration with 15 Rivals and 40 cars, instead of 7 and 16 (#4 run 7). To pass, 95% of frames must be on time.
- **The human:** watches and says how it looked.
- **Takes:** about 5 minutes, plus a warm-up if the Pi is cold.
- **Needs:** playbook 03.

Read [common.md](common.md) first.

## Steps

1. Say: "Stress test: twice the riders and lots more traffic, for 3 minutes. Watch for stutter when it's busy."
2. Run `hb warmup`, then `hb wait` until it prints `done`.
3. Run `hb run 05-stress --best --query "rivals=15&traffic=40" --criterion stress`, then `hb wait` until it ends.
4. Say the `say:` line. Ask the three standard questions, plus: "With that crowd, could you still follow your own bike easily? Yes or no." Record `follow=<answer>`.

## Report

Run `hb report 05-` and post it as in common.md. Then say: "Next is playbook 6, the soak test. It takes about 17 minutes."
