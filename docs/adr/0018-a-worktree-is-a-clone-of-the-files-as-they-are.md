---
status: accepted
summary: A new worktree is filled with APFS clones of every file, ignored and uncommitted ones included, or checked out where cloning is not possible.
governs:
  - worktree.blood
  - clone.c
  - main.blood
---

# A worktree is a clone of the files as they are

A plain git worktree has no caches and no uncommitted changes. `make_worktree` clones each file instead, and clones share their blocks until written. The recipe is in `docs/research/harness-survey.md`, Part A.

## Rules

- `clone.c` holds what Blood's std lacks: `clonefile(2)` and `chdir(2)`. Off macOS the clone reports "not supported" and git checks out the committed files.
- `clone_tree` leaves out `.git` and copies the index. Clones have new inodes and ctimes, so `core.checkStat` and `core.trustctime` make git compare size and mtime only. Otherwise the first `git status` hashes every file again.
- `--worktree` is handled before anything looks at the working directory.
