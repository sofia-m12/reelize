---
name: document-challenges
description: Write up a pull request's biggest technical challenges as interview notes in the reels Google Doc. Use after a pull request is merged, or when asked to document technical challenges.
---

# Document technical challenges

Turn one pull request into interview notes: the 3 to 4 biggest challenges, added to the **Technical Challenges** tab of the reels Google Doc. The doc's link is in `CLAUDE.local.md` under "Plan and docs". Keep it there; this repo is public.

## 1. Gather the evidence

Use the pull request the user names, otherwise the latest merged one. If the tab already names its merge commit, say so and stop.

Read its commits and diff, its description and review comments, and what happened while building it (this conversation, the daily stand-up tab).

Done when every fix commit and every failure found by testing or review is on a candidate list.

## 2. Pick the challenges

A challenge is a problem that needed diagnosis: the first idea was wrong, the failure was silent, or a tool or platform behaved unexpectedly. Rank by how much there is to explain in an interview. Take the top 4 at most. If fewer qualify, write fewer and tell the user.

## 3. Write

Start the section with the pull request number, branch and merge commit, then a one-sentence project context to open an interview answer with.

For each challenge:

- Title naming the symptom, and the commit (short hash and message)
- **Context**, **Problem**, **Diagnosis**, **Fix**, **Result**, one to three sentences each, in the user's voice
- A code snippet of under 10 lines, copied from the repo. Say so if later commits changed it

End with **In an interview**: what not to overclaim (problems only simulated, never observed), each fix's remaining limit, and that AI helped with diagnosis and code, so the user should be able to defend each decision.

Every claim traces to a commit, a test, command output or the conversation. Where the diagnosis is not recorded, ask the user.

## 4. Add it to the doc

Append to the end of the tab under a heading `PR #<number>: <title>`, leaving earlier sections as they are. Create the tab if it is missing. Match the existing sections: heading styles, bulleted labels in bold, monospaced code.

Done when a fresh read of the tab shows the new section with its formatting. Then show the user the challenge titles, their commits and the tab link.
