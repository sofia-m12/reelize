import json
import re
import shlex
import subprocess
import sys

GIT_OPTIONS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree"}


def words(part: str) -> list[str]:
    try:
        found = shlex.split(part)
    except ValueError:
        found = part.split()
    while found and re.fullmatch(r"\w+=.*", found[0]):
        found.pop(0)
    return found


def updates_pull_request(command: str) -> bool:
    for part in re.split(r"&&|\|\||[;|\n]", command):
        found = words(part)
        if found[:3] == ["gh", "pr", "create"]:
            return True
        if found[:1] != ["git"] or "--dry-run" in found:
            continue
        rest = found[1:]
        while rest and rest[0].startswith("-"):
            rest = rest[2:] if rest[0] in GIT_OPTIONS_WITH_VALUE else rest[1:]
        if rest[:1] == ["push"]:
            return True
    return False


def open_pull_request(folder: str) -> dict | None:
    result = subprocess.run(
        ["gh", "pr", "view", "--json", "number,state,headRefOid"],
        cwd=folder,
        capture_output=True,
        text=True,
        timeout=20,
    )
    if result.returncode != 0:
        if "no pull requests found" in result.stderr:
            return None
        raise RuntimeError(result.stderr.strip())
    found = json.loads(result.stdout)
    return found if found["state"] == "OPEN" else None


def main() -> None:
    event = json.load(sys.stdin)
    if not updates_pull_request(event["tool_input"].get("command", "")):
        return
    try:
        found = open_pull_request(event["cwd"])
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as exc:
        message = (
            f"Could not check for an open pull request: {exc}. Tell the user that "
            "document-challenges did not run for this push."
        )
    else:
        if found is None:
            return
        message = (
            f"Pull request #{found['number']} was pushed at {found['headRefOid'][:7]}. "
            "Run the document-challenges skill for it now, before ending your turn."
        )
    output = {"hookEventName": "PostToolUse", "additionalContext": message}
    print(json.dumps({"hookSpecificOutput": output}))


if __name__ == "__main__":
    main()
