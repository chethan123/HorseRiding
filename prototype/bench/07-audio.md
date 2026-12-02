# Playbook 07: Audio

- **Measures:** crackles, dropouts and sound lag on HDMI and on the headphone jack (#4 run 9). The summary's `cpu:` line also shows what the `audio` process costs.
- **The human:** listens. Each output tested needs speakers or headphones on it.
- **Takes:** about 10 minutes.
- **Needs:** playbook 03.

Read [common.md](common.md) first.

## Steps

1. Ask these one at a time:
   - "Is sound coming from the screen over HDMI? Yes or no."
   - "Is anything plugged into the Pi's headphone jack? Yes or no."

   Record them: `hb note --env "audio: hdmi=<yes/no>; jack=<yes/no>"`. If both are no, say "Then I'll skip the audio test," and go to Report.
2. Run `hb audio list` to see the outputs.
3. Test each output the human has, HDMI first:
   1. Switch to it with `hb audio hdmi` or `hb audio jack`. If the runner can't tell which output is which, it lists them. Then pick the one with HDMI in its name, or the other one for the jack, with `hb audio set <id>`.
   2. Say: "Listening test on <HDMI, or the headphone jack>, for 3 minutes. Listen for crackles or gaps, and watch whether the hit sounds land with the hits."
   3. Run `hb run 07-audio-<hdmi or jack> --best`, then `hb wait` until it ends.
   4. Ask these one at a time, then record the answers in one note with `hb note`:
      - "Did you hear crackles or gaps: none, one or two, or lots?" Record `crackles=none`, `crackles=few` or `crackles=lots`.
      - "When a punch or kick landed, did its sound come at the same moment, a little late, or clearly late?" Record `hitlag=same`, `hitlag=slightly late` or `hitlag=late`.
      - "Did the engine sound follow the bike smoothly? Yes or no." Record `engine=<answer>`.
   5. If there were crackles, try a bigger sound buffer:
      1. Say: "Once more on the same output, with a bigger sound buffer."
      2. Run `hb run 07-audio-<hdmi or jack>-playback --best --query "latency=playback"`.
      3. Ask the crackles question again, and record the answer.
4. Put the original output back: `hb audio restore`.

## Report

Run `hb report 07-` and post it as in common.md. Then say: "Next is playbook 8, the keyboard. It takes about 5 minutes."
