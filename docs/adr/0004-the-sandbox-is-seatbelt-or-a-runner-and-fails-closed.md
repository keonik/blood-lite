---
status: accepted
summary: Tool calls are confined by sandbox-exec or a command of the user's; if that cannot start, the call is refused.
governs:
  - sandbox.blood
  - settings.blood
  - tools.blood
  - permissions.blood
---

# The sandbox is Seatbelt or a runner, and fails closed

`sandbox-exec` is deprecated but costs milliseconds and writes land in the project. A VM per command is a stronger wall at hundreds of milliseconds, so it goes behind `runner` instead of being required.

## Rules

- Whatever stops the sandbox starting refuses the call. `BoxPrefs.problem` does this for `bash`, `read`, `write` and `edit`.
- `box_profile` denies `process-info*` by name. `(deny default)` does not cover it, and it exposes every other process's environment.
- `box_refusal` repeats the profile's paths for `read`, `write` and `edit`, which run in this process. Change both together.
- `secret_patterns` mirrors `is_secret`, in either case of letters, because the default filesystem ignores case.
- `open_sandbox` never passes in Blood Lite's own API key, even when `env` lists it.
- `box_reads`: Blood Lite reads context files and skills outside the sandbox, so a link a command planted there must not be followed.
- Paths reach the profile as `-D` parameters, never pasted into it, so no folder name can add a rule.
- `SYSTEM_ROOTS` includes `/private/var/db` for the linker's and xcrun's caches; `SYSTEM_SECRETS` takes back what must not be read there.
