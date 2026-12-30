---
status: accepted
summary: The gate decides from the command line and the paths in it whether a call starts, and asks when it cannot tell.
governs:
  - permissions.blood
  - access.blood
  - permissions_tests.blood
  - access_tests.blood
---

# The gate judges what a command names, and asks when unsure

The gate decides whether a command starts, not what it touches. Without the sandbox nothing confines `bash` once it runs, so a wrong "ask" is cheap and a wrong "allow" is not.

## Rules

- `has_shell_syntax` looks for its marks anywhere, quoted or not.
- `is_read_only` lists no test runners. Auto mode lets the model write project files, so a test run would run whatever it wrote. A glob is refused for `find`, `rg` and `git`, because it can expand to a file named like a flag that executes. `git` counts only when `in_git`, so that it finds this repository.
- `remember_rule` keeps the exact command for programs that run or destroy what they are given.
- `matches_rule`: a rule equal to the whole command always matches, because the user typed exactly that.
- `is_secret` goes by name. Contents are never read.
- `bash_problem` skips shell syntax and programs outside `READERS`: those ask anyway.
- `canonical` follows `..` from where a link leads, and links that point at nothing yet. `judge_write` and `read_problem` take only its results.
- `protected`: writing in `.git` or `.blood-lite` makes `git` run a program or changes what later runs may do. The default macOS filesystem ignores case, so the name check does too.
- `Gated.path` is the path that was judged. `write` and `edit` use it, not the one the model gave.
- `Approver.Tty` reads through a child `bash` that shares the terminal. Ctrl+C kills the child and ends the wait; a read in this process would sit until Enter.
