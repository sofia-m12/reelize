---
name: verify-save
description: Check that Reelize really works by sending one link through the running app until it is ready. Use after changing api/, worker/, db.py or storage.py, or for "does it work", "verify this", "test it for real".
---

# Verify with a real save

Tests use fake replies. This runs the real app: download, transcription, model and GitHub. It does not judge the code; reviewers do that.

## 1. Get a link

Use the link in the plan. If there is none, ask the user for one they want to keep. It becomes a real save in their library and uses some of their Gemini quota.

## 2. Load the new code

Run `docker compose up --build -d`, then `docker compose restart worker`, because the worker does not reload by itself. Continue once `curl -fsS "$(docker compose port api 8000)/health"` answers.

## 3. Send it

```sh
docker compose exec -T -e PYTHONPATH=/app api python .claude/skills/verify-save/scripts/check_save.py "LINK"
```

It prints each status, then the finished save. Exit 0 means ready, 1 means failed, and 2 means it is still waiting, usually for the model.

Never open `.env`. The script reads the token inside the container.

## 4. Check the result

Compare the summary, tags and items with the reel's caption. Then check the behavior you changed, not only that the save is ready. If you changed an error path, cause that error.

## 5. Report

Say what you ran, the last status, what you compared and anything you did not check. If it failed, show the error and `docker compose logs worker --tail 50`. Do not call it working unless the script exited 0.
