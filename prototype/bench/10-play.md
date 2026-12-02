# Playbook 10: Play it (optional)

- **Measures:** frame times, CPU and memory while the human plays one Race with the keyboard. Also how quickly the controls respond: frame numbers can't show input lag, but the human can feel it.
- **The human:** plays one full Race.
- **Takes:** about 6 minutes.
- **Needs:** playbook 03.

Read [common.md](common.md) first.

## Steps

1. Say: "Your turn to play. The game will open on the title screen at your favourite setting. Press Enter, ride one full race, and punch and kick a few riders. Tell me when you've finished."
2. Run `hb play 10-play --best`, then `hb wait` until it ends. It ends by itself when the Race is over, after about 3 to 5 minutes.
   - If it prints a warning about keyboard focus, say: "Please click on the game, or press Alt and Tab."
   - If the human says they've finished but `hb wait` is still running, run `hb stop`.
3. Ask these one at a time:
   - "Did steering respond straight away, slightly late, or clearly late?" Record `steering=<answer>`.
   - "And punches and kicks: straight away, slightly late, or clearly late?" Record `attacks=<answer>`.
   - "Anything else you noticed while playing?" Record `said: <their words>`.

   Record them in one note with `hb note`.

## Report

Run `hb report 10-` and post it as in common.md. Then say: "That's the last playbook. Thanks for your help."
