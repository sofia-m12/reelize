# Reelize

Share coding reels from your phone. A worker downloads each one, transcribes it, reads the
on-screen text and extracts the repos, libraries and tools it names. Coding agents will search
the saves through an MCP server.

## Commands

- Install: `uv sync` (the tests also need `ffmpeg`)
- Turn on the commit check, once per clone: `git config core.hooksPath .githooks`
- Tests: `uv run pytest -q`; one file: `uv run pytest -q tests/test_db.py`
- Tests that call real services: `uv run pytest -m live` (needs network and keys; ask first)
- Lint and format: `uv run ruff check .` and `uv run ruff format .`
- Run the app: `docker compose up --build`, then `curl localhost:8000/health`. `API_PORT` and
  `IMAGE_NAME` in `.env` change the port and image name
- Load worker changes: `docker compose restart worker` (only the API reloads by itself)

## Code map

- `api/main.py`: FastAPI, `GET /health` and `POST /save` (`X-Token` header)
- `worker/main.py`: takes the next save and runs its stage
- `worker/transcribe.py`, `frames.py`, `github.py`: speech to text, video frames, repo details
- `worker/model.py`: prompts and model calls; Gemini first, OpenRouter if there is no Gemini key
- `db.py`: schema and all SQL
- `storage.py`: paths and file reads and writes
- `plans/`: `next.md` lists planned work in order; each other file is one feature's plan
- `mcp/`, `web/`: empty until the MCP server and library are built

Save statuses: `queued` → `downloading` → `downloaded` → `transcribed` → `extracted` → `ready`,
or `failed` with an error. A save waiting for a model keeps its status and stores the error.

## Conventions

- All SQL goes in `db.py` and all file access in `storage.py`, so storage can be swapped later.
- Build every path from `DATA_DIR`. Settings come from environment variables; add new ones to
  `.env.example` without values.
- Add dependencies with `uv add`. Never edit `uv.lock` by hand.
- Write no code comments. If something is complex enough to need one, ask first.
- The MCP server calls the API. It never opens SQLite directly.
- Commit messages are short and start with a verb, such as "Add repo details".

## Testing

- Tests never use the network. Fake `httpx` and point `DATA_DIR` at `tmp_path`, as existing
  tests do.
- Prove every new test is valuable:
  1. Run it with the new code. It passes.
  2. Take out the new code it covers and run it again. It must fail because the behavior is
     missing, not because of an import or setup error.
  3. If it still passes, rewrite the test and repeat.
  4. Put the code back and confirm it passes. Report the failure message you saw in step 2.
- After changing a prompt in `worker/model.py`, run the live tests. The normal tests fake the
  model's reply, so they can't show that a prompt got worse.

## Review

Before starting `/ostack` or any other reviewer:

1. Commit the work and run the full test suite.
2. List every new or changed test in the branch with the failure message it gave when its code
   was taken out (see Testing). If one is missing, prove that test first. ostack's
   `tests-fail-on-main` does not replace this: it passes when only one test fails.
3. Give each reviewer its own copy outside this folder:
   `git worktree add --detach "../$(basename "$PWD")-review-1" HEAD`, then the same with
   `-review-2`. Run `uv sync` in each. Never make a copy inside this folder, where code can load
   the real `.env`, and never copy `.env`, `cookies.txt` or `data/` into one.
4. After the review, remove both with `git worktree remove` and the same paths.

## Parallel work

- Run two features at once only if they touch different files. Agree on any shared format, such
  as an API response, first. Never change tables or statuses in two branches at once.
- From the main folder, on `main`: `scripts/new-copy library 8001`. This makes
  `../reelize-library` on the branch `library`, with its own port, image and empty `data/`. It
  points to the main folder's `.env` and `cookies.txt` instead of copying them.
- Start a separate session in that folder and work there as usual.
- Merge one branch at a time. Then bring `main` into the other, and run its tests and
  `verify-save` again before merging it.
- To clean up, run `docker compose down` in the copy, then `git worktree remove ../reelize-library`
  from the main folder. This deletes the copy's `data/`.

## Do not

- Push, or skip the commit check with `--no-verify`, without explicit approval.
- Read, print or commit `.env`, `cookies.txt` or `data/`.
- Change tables or statuses in `db.py` without approval. `CREATE TABLE IF NOT EXISTS` does not
  update an existing database, so the plan must say how current saves are kept.
- Run a free model in any folder that has `.env` or `cookies.txt`, including copies made with
  `scripts/new-copy`. This covers ostack's `/cover`, `/scout` and `/sweep`, and the free builder.
  Use a clean copy, made as in Review. Blocking `.env` by name does not stop a search finding it.
