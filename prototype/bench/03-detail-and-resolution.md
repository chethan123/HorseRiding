# Playbook 03: Detail and resolution

- **Measures:** frame times, CPU, memory and heat for the five core configurations (#4 runs 1 to 5), each one 3-minute bench Race. Then the human picks the configuration that playbooks 04–07, 09 and 10 use.
- **The human:** watches each run and says how it looked. They can step away during the 10-minute warm-up.
- **Takes:** about 30 minutes.
- **Needs:** playbook 01.

Read [common.md](common.md) first.

## Steps

1. Say: "This one warms the Pi up for 10 minutes, then runs the race five times at different detail levels, 3 minutes each. You can step away during the warm-up; I'll say when the first run starts."
2. Run `hb warmup`, then `hb wait` until it prints `done`. It skips itself if the Pi is already warm.
3. Do the five runs in the order of the table below. For each run:
   1. Say what's starting, using the words in the table. For example: "Run 2 of 5: lite detail at normal resolution. Three minutes. Watch how smooth it is, especially when the Cops arrive near the end."
   2. Start it with `hb run <name>`. Add `--query "<settings>"` when the table gives settings.
   3. Run `hb wait` until the run ends.
   4. Say the `say:` line, ask the three standard questions (common.md), and record the answers with `hb note`.

| Run | Name | Settings | Say |
|---|---|---|---|
| 1 | `03-full` | none | full detail at normal resolution |
| 2 | `03-lite` | `lite=1` | lite detail at normal resolution |
| 3 | `03-lite-400` | `lite=1&w=400` | lite detail, a little lower resolution |
| 4 | `03-lite-320` | `lite=1&w=320` | lite detail, low resolution |
| 5 | `03-full-320` | `w=320` | full detail, low resolution |

4. Choose the configuration for the other playbooks. Run `hb results 03-` to see the verdicts. An INVALID run doesn't count as a PASS.
   - **More than one PASS:** ask "These passed: <name them with the table's words>. Which looked best to you?" Then run `hb best --set <that run's name>`.
   - **Exactly one PASS:** run `hb best --set <its name>`, and tell the human which one it is.
   - **No PASS:**
     1. Run `hb best --set <the run with the highest on-time share>`.
     2. Say: "Nothing passed. The closest was <the table's words>, so I'll use that for the next tests."
     3. Ask: "Of the five, which looked best?" Record the answer with `hb note --run <that run's name> "looked best of the five"`.

## Report

Run `hb report 03-` and post it as in common.md. Then say: "Next is playbook 4, the GPU paths. It takes about 15 minutes."
