# Playbook 02: Cold launch

- **Measures:** seconds from starting Chromium to the Title screen on a freshly started Pi, then a warm start for comparison (#4 run 11). Also whether the game fills the screen.
- **The human:** watches the screen, and may need to restart the Pi.
- **Takes:** about 5 minutes.
- **Needs:** playbook 01. Best run straight after the Pi starts.

Read [common.md](common.md) first.

## Steps

1. Say: "Next, the cold launch. I'll start the game and time how long the title screen takes. Watch the screen."
2. Run `hb launch 02-cold`.

   If it prints `warm:`, Chromium has already run since the Pi started:

   1. Say: "Chromium has run since the Pi started, so this wouldn't be a cold start. Please restart the Pi from its menu, and tell me when the desktop is back."
   2. Every 20 seconds, for up to 5 minutes, try `ssh -o BatchMode=yes -o ConnectTimeout=10 <pi> true` until it succeeds. Then wait 30 seconds more for the desktop.
   3. Run `hb launch 02-cold` again. If it's still warm, run `hb launch 02-cold --allow-warm` and carry on. The runner records it as a warm start.
3. Run `hb wait` until it prints `ready:`. The game stays on screen.
4. Say the `say:` line. Then ask these one at a time:
   - "Is the game filling the whole screen, with no bars, borders or browser frame? Yes or no." Record `fullscreen=<answer>`.
   - "Does the title screen look right, with readable text and normal colours? Yes or no." Record `title=<answer>`. If no, ask "What's wrong?"
   - "While it started, did you see anything odd, like a dialog box, a white flash or an error?" Record `startup=<answer>`.

   Record them in one note: `hb note "fullscreen=yes; title=yes; startup=nothing odd"`.
5. Close it: `hb stop`.
6. Do a warm start for comparison:
   1. Say: "Now the same again, with Chromium already in memory."
   2. Run `hb launch 02-warm --allow-warm`, then `hb wait` until it prints `ready:`.
   3. Say the `say:` line, then run `hb stop`. No questions this time.

## Report

Run `hb report 02-` and post it as in common.md. Then say: "Next is playbook 3, detail and resolution. It takes about half an hour."
