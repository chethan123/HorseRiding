# Playbook 09: Extras

- **Measures:** the runs under "If time allows" on #4:
  - what each piece of scenery costs at the best resolution
  - whether a 1280×720 screen mode helps
  - whether Chromium's low-end device mode matters
- **The human:** watches, and says how each run looked and whether each piece of scenery is worth having.
- **Takes:** up to 25 minutes. Each part stands alone, so stop whenever the human wants.
- **Needs:** playbook 03.

Read [common.md](common.md) first.

## Part A: scenery, one piece at a time

Do this part only if the best configuration uses `lite=1`; check with `hb best`. Otherwise go to part B.

1. Say: "Now I'll add the scenery back one piece at a time, to see what each costs. Up to five runs, 3 minutes each."
2. Run `hb warmup`, then `hb wait` until it prints `done`.
3. For each row of the table:
   1. Say "Adding back <words>."
   2. Run `hb run 09-plus-<feature> --best --query "<feature>=1"`, then `hb wait` until it ends.
   3. Say the `say:` line.
   4. Ask standard question 1, plus: "Was <words> worth having: yes, a little, or no?" Record `worth=<answer>`.

| Feature | Words |
|---|---|
| `windows` | the lit windows on the buildings |
| `trees` | the trees |
| `lamps` | the street lamps |
| `skyline` | the distant skyline |
| `banding` | the stripes across the road |

## Part B: a 1280×720 screen

1. Run `hb display list`. If the current mode is already 1280×720 or smaller, skip this part.
2. Say: "Next I'll switch the screen to a lower resolution for one run. It may go black for a moment."
3. Run `hb display set 1280x720`. Ask "Is the picture back? Yes or no." If no, run `hb display restore` straight away and skip the rest of this part.
4. Run `hb run 09-best-720p --best`, then `hb wait` until it ends. Say the `say:` line, and ask the three standard questions.
5. Run `hb display restore`. Ask "Is the screen back to normal? Yes or no." If not, say it will reset when the Pi restarts.

## Part C: low-end device mode off

1. Say: "Last one: the same race with one of Chromium's memory-saving modes turned off."
2. Run `hb run 09-best-nolowend --best --flag=--disable-low-end-device-mode`, then `hb wait` until it ends.
3. Say the `say:` line, and ask standard question 1.

## Report

Run `hb report 09-` and post it as in common.md. Then say: "Last is playbook 10, if you'd like to play it yourself."
