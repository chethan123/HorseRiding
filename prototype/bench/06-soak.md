# Playbook 06: Soak

- **Measures:** five bench Races back to back through Retry (#4 run 8). It checks:
  - whether the JS heap or Chromium's memory grows from Race to Race
  - whether the Pi starts swapping
  - whether frame times drift as the Pi heats up
- **The human:** watches the first and the last Race, and can step away in between.
- **Takes:** about 17 minutes.
- **Needs:** playbook 03.

Read [common.md](common.md) first.

## Steps

1. Say: "Soak test: five races in a row, about 15 minutes. Please watch the first race and the last one. I'll tell you when the last one starts, and you can step away in between."
2. Run `hb warmup`, then `hb wait` until it prints `done`.
3. Run `hb run 06-soak --best --query "races=5" --criterion soak --gc`, then `hb wait` until it ends. When `hb wait` prints `race 5 of 5`, say "Last race starting now."
4. Say the `say:` line. Then ask these one at a time:
   - "Did the last race look any worse than the first: the same, a bit worse, or much worse?" Record `drift=<answer>`.
   - Standard question 2, whether anything looked wrong.

## Report

Run `hb report 06-` and post it as in common.md. Then say: "Next is playbook 7, audio. It takes about 10 minutes."
