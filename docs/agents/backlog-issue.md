# Backlog issues: definition of ready and template

v1 implementation issues are written from the decisions on the [wayfinder map](https://github.com/chethan123/HorseRiding/issues/3). Agents build them under [orchestrator.md](orchestrator.md) and [task-owner.md](task-owner.md). An issue is **ready** (label `ready-for-agent`) only when every section of the template is filled in, and every decision it relies on is on `main` or in a closed issue.

## Rules for the backlog

- **Vertical slices.** Each issue makes one thing work end to end, demoable or checkable on its own. Follow the `to-tickets` process: draft the list, get the user's approval, then publish. `/to-tickets` is invoked by the user; an agent follows its steps instead.
- **Size.** Fits one agent session: S is up to about 150 changed lines, M up to about 400. Anything larger gets split.
- **Rules and decisions.** Every behaviour cites the rule IDs it implements from [docs/design/v1-game-rules.md](../design/v1-game-rules.md), and the ADRs it relies on. Never cite chat, or the prototype or research branches, as the source of a decision; they can be linked as background.
- **Where issues live.** Every issue is a sub-issue of the "v1 build" tracking issue and carries the `v1` label. Never file one under the wayfinder map.
- **Dependencies.** Use native blocking dependencies. Issues that touch the same shared files are chained, not run in parallel. Issues that wire modules into the race loop form a serial chain.
- **Humans.** Pi checkpoints, repo settings and playtests are `ready-for-human`, and they block the work that depends on them.
- **Foundation first.** The first issues form a chain, each blocked by the one before: scaffold and CI (no game code), repo settings, core contracts, walking skeleton on those contracts, performance gate, Pi checkpoint 1. Every other issue is blocked by that chain. [Write and publish the foundation backlog](https://github.com/chethan123/HorseRiding/issues/18) defines the details.
- **Pi checkpoints.** A `ready-for-human` issue to run the bench on the Pi and re-check the feel, run like the Pi measurement: an agent with SSH access follows playbooks (as in `prototype/bench/` on the prototype branch) and posts the numbers as a comment, while the user watches the screen and answers. One comes after each milestone: the first rendered road, a full Race with 8 Riders and Traffic, sound, and before v1 is called done. A checkpoint closes only on PASS by the Pi measurement's pass line. On MARGINAL or FAIL it stays open, and the user files `needs-triage` issues that block the next batch.

## Template

```markdown
## Outcome
One sentence in glossary terms: what is true after this merges.

## Rules and decisions
- RULE-ID: "<quoted rule text>" (docs/design/v1-game-rules.md)
- ADR NNNN: <the part this relies on>

## Acceptance criteria
- [ ] Each one checkable by a command or a named test. Nothing like "feels right".

## Verify
Must pass: <the check command from AGENTS.md> (plus the performance gate if rendering, simulation or assets change)
Evidence in the PR: none | screenshot of <scene> | performance-gate counts vs the budget

## Scope
Owns (may create or change): <paths or modules>
Touches shared files: <paths> | none
Out of scope: <what a later issue does>

## Size and merge
Size: S | M
Merge: auto | human (label `human-merge`)
Human check: none | Pi checkpoint #<n>
```
