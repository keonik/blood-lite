---
status: accepted
summary: Children's model requests fan out through four fixed groups of four forks, because a recursive fork does not link.
governs:
  - model.blood
  - subagents.blood
  - tools.blood
---

# Parallel requests use fixed forks

`fan` sends up to sixteen requests at once as four calls of `four`, each with its forks written out. A recursive `fork` is the obvious shape and does not link in Blood 0.0.22. `AT_ONCE_MOST` is sixteen for this reason: `fan` has no place for a seventeenth.

`read_all` reads files in groups of four for the same reason. Issue #7 replaces both when a recursive `fork` links.
