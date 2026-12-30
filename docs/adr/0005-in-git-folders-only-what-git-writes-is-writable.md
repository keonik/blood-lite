---
status: accepted
summary: Sandboxed commands may write only a fixed list inside .git, make no other HEAD, and clone no folder.
governs:
  - sandbox.blood
  - bench/escape.py
---

# In git folders only what git writes is writable

git outside the sandbox runs what a repository's files name. Denying `config` and `hooks` was not enough: `commondir` led git to another config. `GIT_WRITES` therefore lists what ordinary work writes and denies the rest.

## Rules

- `git_rules`: a folder with a `HEAD` is a repository to git, so none is made, or moved with its folder, outside `.git`.
- `file-clone` stays denied. Seatbelt checks a cloned folder only at its new name, so `config` would come along.
- No links inside `.git`: git writes through them.
- `linked_repo`: `.git` is the project's own file. Believe it only if the repository points back, and not if the repository is inside the project, whose rules already apply.
- `write_identity`: goes in the sandbox's `HOME`, not the environment, so a repository's own `user` still wins.
