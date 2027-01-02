---
name: build-plan
description: Build an approved Reelize plan from start to finish, including tests, a real save and code review, then stop for the user. Use for "/build-plan plans/search.md", "build the plan", or "run the loop".
---

# Build an approved plan

Run every step without asking, unless a stop rule applies. Follow `AGENTS.md` throughout. The plan file is the only source for what to build.

## Before starting

Stop if the plan's status is not approved, it has no link to verify with, or the working folder has uncommitted changes. Work on the plan's branch, never on `main`.

## Steps

1. **Build.** Do the tasks in order, one commit each. Prove each new test as `AGENTS.md` says and note its failure message. Tick the task in the plan.
   - A `free` task goes to the free builder in its own copy outside this folder. Read its diff and run the tests yourself before keeping it. If it fails the same test twice, do the task yourself.
2. **Verify.** Use `verify-save` with the plan's link. If a prompt changed and the plan allows live tests, run those too. Fix what fails and repeat this step.
3. **Review.** Follow "Review" in `AGENTS.md`, then use `ostack` for review only. Use the plan's goal and risk. Fix confirmed bugs.
4. **Verify again** if review changed any code outside the tests.
5. **Hand over.** Remove the feature from `plans/next.md`, and add any follow-up work found along the way. Commit that, use `explain-diff`, then stop.

## Stop and ask when

- the plan is wrong, or the work needs something it puts out of scope
- a table, status, login, cookie or file-deletion change is needed that the plan does not describe
- the same check fails three times, or review still has open findings after three rounds
- a service, key or model is unavailable, including both free reviewers
- a step would cost money, or needs a push, a merge or anything that cannot be undone

Say which step stopped, what you tried and the one decision you need. Keep finished work committed.

## Final report

- what was built, and anything that differs from the plan
- each new test and the failure message that proved it
- the verified save and what was compared
- review findings: fixed, dropped and still open, and which models reviewed
- anything that was not checked

End by asking for approval to push and open a pull request. Never push before the user answers.

## After the push is approved

1. Push and open the pull request.
2. A hook then asks for `document-challenges`. Run it. If the hook stays silent after the pull request opens, run it anyway.
3. Draft today's entry for the daily log, as `CLAUDE.local.md` describes, and show it to the user.
