# AGENTS.md

## Agent skills

### Issue tracker

Issues are tracked in GitHub Issues for chethan123/HorseRiding, using the `gh` CLI. See `docs/agents/issue-tracker.md`.

### Triage labels

Default vocabulary: `needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one `GLOSSARY.md` and `docs/adr/` at the repo root, plus the agreed game rules in `docs/design/v1-game-rules.md`. See `docs/agents/domain.md`.

### Planning and building

- Open decisions are charted on the wayfinder map, issue #3 (labels `wayfinder:*`). Only map sessions touch those issues.
- v1 implementation issues follow `docs/agents/backlog-issue.md`, and are built under `docs/agents/orchestrator.md` and `docs/agents/task-owner.md`.
