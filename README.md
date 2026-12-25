# Blood Light

*Grab yourself a Blood Light.*

A minimal coding agent written in [Blood](https://github.com/anomalyco/blood) v0.0.22: one
model, four tools (`read`, `write`, `edit`, `bash`), a loop. About 2,000 lines plus 760 of tests.
It talks to any OpenAI-compatible `/v1/chat/completions` endpoint with streaming and tool calls.

A permission gate asks before, or denies, commands and writes. There is no sandbox: what you allow
runs as you. In a terminal it opens a full-screen interface.

## Build

```sh
blood test                                      # 46 tests, no model needed
blood build blood_light.main -o blood-light     # needs Clang 16+
```

## Use

```sh
blood-light                          # full-screen interface
blood-light --plain                  # line-by-line REPL; Ctrl+C cancels the turn, at the prompt it quits
blood-light -p "fix the failing test" # one task; final answer on stdout, exit 0 or 1
blood-light --resume <id>            # continue a session (also with -p)
blood-light --model NAME --max-turns 50
blood-light --permissions ask|auto|yolo
blood-light -p "..." --allow-bash 'blood test' --allow-path ../shared
blood-light --no-context-files       # ignore AGENTS.md and CLAUDE.md
```

In one-shot mode stdout carries only the final answer. The session id and each tool call go to
stderr. Exit status is 0 when the model finishes, 1 on an error, Ctrl+C or the turn limit, and 2
for bad arguments.

| Variable | Default | |
|---|---|---|
| `BLOOD_LIGHT_BASE_URL` | `http://127.0.0.1:4010/v1` | plain HTTP and private addresses are allowed |
| `BLOOD_LIGHT_MODEL` | `local/chat` | `--model` overrides it |
| `BLOOD_LIGHT_API_KEY` | none | sent as a bearer token; removed from the environment of `bash` commands |
| `BLOOD_LIGHT_CONTEXT_WINDOW` | from `/v1/models`, else 131072 | the model's context window, in tokens |
| `BLOOD_LIGHT_PERMISSIONS` | `ask` in the REPL, `auto` with `-p` | `--permissions` overrides it |

Sessions are JSONL in `~/.blood-light/sessions/<id>.jsonl`, one OpenAI-format message or event
(stub, compaction, permission decision) per line, appended as they happen. The system prompt is not stored. Ids are UTC timestamps.

## The screen

A transcript, a multi-line input box and a footer with the model, permission mode and context use.
It is built on Blood's `pkg/tui`. `-p`, `--plain` and piped input or output don't use it.

| Key | |
|---|---|
| Enter / Shift+Enter or Alt+Enter | send / new line |
| Up, Down (one-line input) | earlier prompts from this session |
| PgUp, PgDn | scroll |
| `y`, `n`, `a` | answer a permission prompt |
| Esc | interrupt the turn |
| Ctrl+C | interrupt; else clear the input; else quit |
| Ctrl+D (empty input), `exit` | quit |

You can type the next prompt while a turn runs. Not there yet: tool output (only the call is
shown), Markdown rendering, mouse scrolling, and the earlier transcript after `--resume`.

The screen stays on the main thread and a worker task talks to the model, with cancel by request
id. The agent loop is unchanged: `tui.blood` supplies `Stdio`, `Approver` and `Interrupt` layers.

Checked against `local/chat` in a pseudo-terminal: a streamed reply, approve and deny, Esc during
`sleep 37` (no process left) and during a long reply, paste, scrolling, and compaction in an
8,000-token window. The binary is 3.07 MB (2.31 MB before the screen); idle RSS with the screen
open was 4.0 MB. The numbers further down are from before it.

## Permissions

| Mode | `bash` | `write` and `edit` inside the directory | outside it |
|---|---|---|---|
| `ask` | asks | asks | denied |
| `auto` | read-only commands run, the rest ask | allowed | denied |
| `yolo` | allowed | allowed | allowed |

At a prompt, `y` allows once, `n` denies, and `a` remembers the command prefix or path for the rest
of the session (not across `--resume`). Where it cannot ask (`-p`, or stdin is not a terminal),
anything that would ask is denied, and the model is told why so it can adapt. The exit status is
still 0.

- Read-only means `ls`, `cat`, `grep`, `rg`, `head`, `tail`, `wc`, `pwd`, `find` without its acting
  flags, and `git status`, `diff` and `log` inside a repository. Test runners are not included:
  `auto` lets the model write project files, so running tests would run what it wrote. Add one with
  `--allow-bash 'blood test'`.
- A command containing `;`, `&`, `|`, `<`, `>`, `$`, a backtick, a backslash or a newline always needs approval, even quoted.
  Prefix rules match whole words, so `--allow-bash ls` does not allow `ls; rm -rf x`.
- Paths are resolved through `..` and symlinks before judging. `.git` and `.blood-light` ask in `auto`.
- `--allow-path DIR` (repeatable) permits writes under another directory.
- Grants can be kept in `~/.blood-light/permissions.json` and `.blood-light/permissions.json` at the
  git root: `{"allow_bash": ["blood test"], "allow_paths": ["../shared"]}`. A file that does not
  parse stops the agent.
- Every decision is written to the session JSONL.

What the gate does not cover:

- `read` is not gated, and `cat` or `grep` in `auto` can read outside the directory, including files
  that hold keys.
- An allowed command can do anything your account can.
- A cloned repository's `.blood-light/permissions.json` can grant commands and paths. They are
  printed at startup, not blocked.
- `auto` started in `$HOME` allows writes to all of it.

## Context files

At startup the agent reads `AGENTS.md` (or `CLAUDE.md` where there is none) in the working directory
and each parent up to the git root, and `~/.blood-light/AGENTS.md`. They go into the system prompt
with their paths, global first and nearest last. The cap is 32 KB (less for a small window); the
nearest files get the room first, and truncation is stated in the prompt. Outside a repository only
the working directory is searched.

## Context trimming

Usage comes from the API's token counts, or an estimate from bytes if there are none. Past 75% of
the window:

1. Tool results older than the last 3 model turns are replaced by a stub: what was cut, the first
   line and the last two, and an instruction to rerun the tool rather than guess.
2. If that is not enough, the model summarises the older history into one message, which replaces
   those turns. The latest user request is carried over word for word.

A tool call is never separated from its result. Both steps are reported on stderr and written to the
session, so `--resume` restores the trimmed history. If the summary request fails, the history is
left as it was. The local gateway reports very large windows, so set
`BLOOD_LIGHT_CONTEXT_WINDOW` if the model's real one is smaller.

## Architecture

```
main.blood       args, env, REPL, one-shot; wires the layers
  ├ tui.blood        the screen
  ├ project.blood    AGENTS.md discovery
  └ agent.blood      the loop: model -> tool calls -> results -> model
      ├ context.blood    trimming and compaction
      ├ permissions.blood  the gate
      ├ Model          model.blood   HTTP + retry + Ctrl+C race    (stream.blood: SSE -> Reply, pure)
      ├ Interrupt      interrupt.blood   "was Ctrl+C pressed?"
      ├ tools.blood    read/write/edit on std.sys.Fs, bash on std.sys.Process
      └ session.blood  JSONL append, load, repair   (message.blood: the wire form)
```

`Model` and `Interrupt` are Blood services, so tests script the model and press Ctrl+C at a chosen
moment, and `std.sys.MemFs` stands in for the disk. The `bash` tests run real processes.

Choices worth knowing:

- `read` returns at most 2,000 lines or 50 KB. `bash` keeps the first 8 KB and last 22 KB of each
  stream, in bounded memory.
- `bash` runs in its own process group, stdin closed, 120 s default timeout. The group is killed
  when the command ends, so `server &` does not outlive the call.
- A request that fails before any reply (connection refused, 429, 502-504) is retried after 2, 5
  and 15 s.
- Every tool call gets a result, even after Ctrl+C, and `--resume` fills in any that a killed
  process left unanswered, because the API rejects a history with open calls.
- A reply cut off by the token limit never runs its half-written tool calls.

## Verified

`blood test`: 46 passed. Against the live gateway, on `local/chat`:

- v0: the [end-to-end run](docs/transcript.md), REPL Ctrl+C during streaming, during `sleep 40` and
  at the prompt, `--resume`, a piped REPL, and the error paths.
- Trimming, with an 8,000-token window: one session stubbed 6 results and compacted 23 messages into
  about 2,560 tokens; the model reread the cut files and reported all four values correctly. A second
  compacted a long pasted history and recalled three facts from it after `--resume`.
- AGENTS.md: a rule in a parent directory was followed, and was not with `--no-context-files`.
- Gate: in `-p`, a write outside the directory was denied and the model reported it; `ls` ran
  unprompted in `auto`; `ls; touch x` was denied. In the REPL: `y`, `n`, `a` and Ctrl+C at the prompt.

## Numbers

v0 and v1 were built from their commits and measured alternately on Glazed (Apple silicon, macOS),
2026-12-24, 5-minute load about 4.

| | v0 | v1 | v1, window set |
|---|---|---|---|
| Start to first prompt, median of 10 | 2.6 ms | 6.0 ms | 2.8 ms |
| Idle RSS, 3 runs | 2.5 MB | 3.3 MB | 2.7 MB |
| Peak RSS during the task, 5 runs | 3.8-4.0 MB | 4.1-4.3 MB | |
| Task wall time, median of 5 | 2.07 s | 1.97 s | |
| Binary | 2.05 MB | 2.31 MB | |

The task is "create fizzbuzz.py, run it, tell me the output" (v1 in `yolo`); all 10 runs passed.
Without `BLOOD_LIGHT_CONTEXT_WINDOW`, v1 asks `/v1/models` at startup, which is most of the added
startup time. Peak RSS is the agent process only, sampled every 10 ms.

For scale, pi 1.2.0 measured earlier the same day against v0: 205 ms to first prompt, 160 MB idle,
151-154 MB peak, 2.75 s for the task (v0 then: 4 ms, 2.5 MB, 3.6-3.8 MB, 1.97 s). pi does much
more, including a full TUI.

### Compile times

Cold object cache, precompiled `std`, dependencies already fetched, release build, median of 3.
Includes `pkg/http`, `tls` and `schedule`.

| | v0 | v1 |
|---|---|---|
| Clean | 3.3 s | 3.4 s |
| Nothing changed | 0.05 s | 0.05 s |
| One function body edited | 0.71 s | 0.58 s |

A clean v0 release build peaked around 1.5 GB of compiler memory. The `.blood` store in the project is
about 120 MB, and the v0.0.22 toolchain is 223 MB.

## Writing it in Blood

What was good:

- Effects made testing cheap. The loop, sessions and file tools run against a scripted model and
  an in-memory filesystem with no mocking framework and no interfaces added for the tests' sake.
- The standard library had the hard parts: `spawn_io` with timed reads and process-group kill,
  `race` with cancellation, kqueue signals. `pkg/http` streams and ships an SSE parser.
- Diagnostics mostly said what to write instead. After the spikes, the first full check had six
  errors, all with obvious fixes.
- Fast builds, small output.

Rough edges and workarounds:

- **Cancellation across threads.** A `SignalWatcher` cannot cross into a `race` arm, so the arm
  opens its own. Subprocess calls go through a non-`shareable` extern service and cannot be forked
  at all, so `bash` cannot be raced against Ctrl+C. It polls instead: `spawn_io`, 20 ms reads,
  check the interrupt, repeat.
- **The obvious subprocess call was the wrong one.** `run_bytes` with a timeout fails and discards
  the output. `run_capture_batch` keeps it but can't be interrupted. Only `spawn_io` does both.
- **Children get their own process group**, so the terminal's Ctrl+C never reaches them.
- **Linear handles and early exits.** With an HTTP body or signal handle live, every `?` is a
  compile error. The pattern that works: do the fallible work in a helper (or `try`/`catch`) that
  borrows the handle, then close it. `errdefer f(move h)` did not help; it reports `h` as moved.
- **`OpenedResponse` is sealed**, so destructuring fails with `privacy_violation`;
  `OpenedResponse.into_parts` is the way in, found by reading the package source.
- **The HTTP client refuses plain HTTP and private addresses by default.** Both flags are needed
  for a localhost gateway, and `http.Client.Host` can't take them.
- **Several `Duration`, `Kind` and time names were guesses that failed**: it is
  `std.time.millis(n)` rather than `Duration.from_millis`, and `.Str` rather than `.String`.
- **`std.sys.Host` and `MemFs` can't be provided together** (`ambiguous_provider`), so tests list
  the services they need one by one.
- `$` interpolates in ordinary strings, so shell snippets need `$$`. `blood new` rejects `-` in a
  package name. `pkg add http` needs three hand-pasted `grants`.
- `blood lint` reports advisories from inside fetched dependencies, which buries your own.

## Next

1. **More of the screen**: tool output (collapsed), Markdown, mouse scroll, history after `--resume`,
   and tests for it with `tui.TestApp`.
2. **Line editing** in `--plain`: pasted newlines send separate prompts there.
3. **A sandbox** for `bash`, and gating `read` of key files.
4. **Show reasoning** and tool output; a slow reasoning model looks hung.
5. A `--json` event stream for programmatic drivers.
6. Parallel read-only tool calls, and `grep`/`glob` if the model keeps shelling out for them.
