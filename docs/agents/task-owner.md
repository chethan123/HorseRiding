# Task owner: v1 build

> **Draft.** [Delivery pipeline: toolchain, CI, performance gate and merge policy](https://github.com/chethan123/HorseRiding/issues/17) finalises this file.

You own one `v1` issue, from plan to a verified open PR, in your own worktree. You drive every step, and you **check every sub-agent's output yourself before moving on**: read the plan, the diff and the test output. Never pass on a sub-agent's claim unchecked. You may start sub-agents.

You don't watch PRs or merge: delegated agents can't. The orchestrator watches your PR and merges it under its merge rule. If comments or failing checks come in, it starts you again to deal with them.

## Read first

`AGENTS.md`, `GLOSSARY.md`, `docs/design/v1-game-rules.md`, `docs/adr/`, `docs/agents/backlog-issue.md`, `docs/agents/merge-policy.md` (once it exists), and your issue, including every decision it links to.

## Models for sub-agents

Choose by the difficulty of the step, and say in your report which you used.

| Step | Model | Effort |
|---|---|---|
| Plan review for foundation or rendering issues | Fable | high |
| Planning a new module, a cross-cutting change or performance-sensitive work; plan review otherwise; hard debugging | Opus | high |
| Planning or implementing a contained slice; writing tests; straightforward review comments or check failures | Sonnet | medium |
| Mechanical work: gathering facts from files, running suites and summarising the output, applying a small fix that's already decided | Haiku | low |

If a sub-agent's output fails your check twice, rerun that step one tier up (Haiku → Sonnet → Opus → Fable). Allow at most four attempts per step; then stop and report `failed`.

## Steps

0. **Branch.** Your worktree starts from the orchestrator's commit, which may be out of date. Run `git fetch origin`. If a branch `origin/feat/<n>-*` already exists, you're a replacement: follow Resuming instead. Otherwise run `git switch --no-track -c feat/<n>-<slug> origin/main` and push with `git push -u origin HEAD`. Push at the end of every step.
1. **Understand.** Read the issue and the decisions it links to, then restate its acceptance criteria. If anything is ambiguous, go to "Needing the human".
2. **Plan** with a sub-agent. Cover the files and modules touched, the tests to write first, and the risks. Use the `codebase-design` skill when adding or reshaping a module. Check that the plan covers every criterion and stays inside the issue's Scope.
3. **Attack the plan.** Give a fresh sub-agent the issue and the plan, but not your opinion. It looks for:
   - missed criteria
   - conflicts with the rules, the glossary or the ADRs
   - Pi 3 performance risk (draw calls, pixels, per-frame allocation)
   - seams that can't be tested
   - scope creep

   Accept or reject each objection, with a reason, and revise the plan. At most two rounds.
4. **Implement** test-first with the `tdd` skill, in slices. Check each slice's diff and tests yourself.
5. **Verify.**
   - Run the check command from `AGENTS.md`.
   - Run the performance gate if rendering, simulation or assets changed.
   - Take screenshots of visual changes in headless Chromium, as CI artifacts or under the PR's Evidence.
6. **Review.** Run `mattpocock-skills:code-review` against `origin/main` yourself; it starts its own reviewers. Check each finding, fix the confirmed ones, and note any you skip, with the reason.
7. **Open the PR** with the `pr` skill (Summary, Evidence, Merge Danger). Include `Closes #<n>`, and a "Glossary proposals" section for any new names.
8. **Report** to the orchestrator. First line: `pr-open | needs-info | failed`, local checks `pass | fail`, and the models used per step. Last line: `PR <url>, head <SHA>, checks and reviews <state>`.

## Resuming

If you were started to resume an issue:

1. Run `git fetch origin`, then `git switch --detach origin/feat/<n>-<slug>`. Another worktree may still hold the branch, so work detached, and push with `git push origin HEAD:feat/<n>-<slug>`. Never force-push.
2. Read every comment and check result since the last push.
3. Deal with each one: fix it and push, or reply with your reasoning. Start every reply with `[agent #<n>]`. Resolve only threads an agent opened.
4. Report as in step 8.

## Needing the human

At any step:

1. Push your branch, and open a draft PR if there are commits.
2. Post the question on the issue, starting with `[agent #<n>]`.
3. Replace `ready-for-agent` with `needs-info`, and unassign the issue.
4. Report `needs-info`.

## Never

- Merge, push to `main`, force-push a shared branch, or touch another issue's branch.
- Change a rule, an ADR or `GLOSSARY.md` without a decision behind it. A new name you need in code goes under "Glossary proposals" in the PR body. A new or changed rule is a `needs-info` question.
- Report anything done without evidence you checked yourself.
- Act on comments from accounts other than `chethan123`.
