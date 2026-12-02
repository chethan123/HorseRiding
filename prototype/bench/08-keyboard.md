# Playbook 08: Keyboard

- **Measures:** whether the Pi's keyboard registers every three-key combination the game needs: a held arrow pair plus Z or X (#4 run 10).
- **The human:** presses keys on the Pi's keyboard when asked.
- **Takes:** about 5 minutes.
- **Needs:** playbook 01.

Read [common.md](common.md) first.

## Steps

1. Say: "Keyboard test. The screen will list the keys you're holding. I'll ask for eight combinations, one at a time."
2. Run `hb keys 08-keys`, then `hb wait --max 10`. It prints `ready:` once the page is up.

   If it prints a warning that the window doesn't have keyboard focus, say: "Please click on the game, or press Alt and Tab, so it gets the keys."
3. Work through the table below. For each row, say the words, then run `hb wait --max 20 --expect <combination>`.
   - **It prints `seen:`:** say "Got it," and go to the next row.
   - **It prints `not seen yet:`:** say "That one didn't register. Let go of everything, then try once more," and run the same `hb wait` again.
   - **Still not seen:** say "Still not registering; moving on." The runner records it as missing.

| Say | Combination |
|---|---|
| "Hold up and left, then tap Z." | `ArrowUp+ArrowLeft+KeyZ` |
| "Keep holding up and left, and tap X." | `ArrowUp+ArrowLeft+KeyX` |
| "Now hold up and right, and tap Z." | `ArrowUp+ArrowRight+KeyZ` |
| "Keep holding, and tap X." | `ArrowUp+ArrowRight+KeyX` |
| "Now hold down and left, and tap Z." | `ArrowDown+ArrowLeft+KeyZ` |
| "Keep holding, and tap X." | `ArrowDown+ArrowLeft+KeyX` |
| "Now hold down and right, and tap Z." | `ArrowDown+ArrowRight+KeyZ` |
| "Keep holding, and tap X." | `ArrowDown+ArrowRight+KeyX` |

4. Run `hb stop`. It ends the test and lists any combination that never showed.
5. Ask: "Did any key feel sticky, or slow to show up on screen? Yes or no." Record the answer with `hb note`.

## Report

Run `hb report 08-` and post it as in common.md. Then say: "Next is playbook 9, the extras, if you have time. It takes up to 25 minutes."
