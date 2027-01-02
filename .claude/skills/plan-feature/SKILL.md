---
name: plan-feature
description: Plan a Reelize feature before any code is written. Use for "plan this", "how should we build X", or work that touches several files. Skip it for small fixes.
---

# Plan a feature

Write no code in this skill. The result is one approved plan file.

## 1. Research

Find the feature in `plans/next.md`. Read the code it touches and write down how it works today, with file names. Suggest nothing yet.

## 2. Propose

Give two different options, each with what it changes, its main advantage and its main risk. Recommend one. Stop until the user picks.

## 3. Write the plan

Save it to `plans/<feature>.md` and keep it to about a page. It is committed with the feature, so include nothing private.

- **Status:** draft
- **Goal:** one sentence, and the check that proves it works
- **Out of scope**
- **Saved data:** if tables or statuses change, how current saves are kept
- **Verify with:** a link the user wants to keep, and whether live tests may run
- **Tasks:** in order, each small enough for one commit

For each task give:

- the files it changes and the behavior expected
- the test to write, and which new code to take out to prove that the test fails without it
- **Builder:** `free` only if the files, behavior and test are all exact and the task avoids tables, login, cookies and file deletion. Otherwise `claude`
- **Risk:** low, normal or high. High means tables, statuses, login, cookies, file deletion, Docker ports or MCP tool definitions

## 4. Hand over

Show the plan and stop for approval. Once the user approves, set the status to approved, create a branch named after the feature, move its line in `plans/next.md` to **Now** with a link to the plan, and commit both there. Then tell them to start a fresh session with `/build-plan plans/<feature>.md`.
