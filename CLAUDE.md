@AGENTS.md

## Claude Code

- Use `/plan-feature` before work that touches several files. Small fixes don't need it.
- Use `/build-plan` to build an approved plan. It runs verify and review, then stops.
- Use `/verify-save` after changing `api/`, `worker/`, `db.py` or `storage.py`.
- After every push to a pull request, run `/document-challenges`. A hook reminds you.
- Planned work is in `plans/next.md`. Read it when asked what to do next.
- Before asking to push, run `/explain-diff` on the branch.
