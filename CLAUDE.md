@AGENTS.md

## Claude Code

- Use `/plan-feature` before work that touches several files. Small fixes don't need it.
- Use `/build-plan` to build an approved plan. It runs verify and review, then stops.
- Use `/verify-save` after changing `api/`, `worker/`, `db.py` or `storage.py`.
- Before asking to push, run `/explain-diff` on the branch.
