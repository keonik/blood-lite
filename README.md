# blood-agent

A minimal coding agent written in [Blood](https://github.com/anomalyco/blood) v0.0.22: one
model, four tools (`read`, `write`, `edit`, `bash`), a loop. About 1,000 lines plus 300 of tests.
It talks to any OpenAI-compatible `/v1/chat/completions` endpoint with streaming and tool calls.

There is no sandbox and no permission prompt. The model runs commands and edits files as you.

## Build

```sh
blood test                                      # 21 tests, no model needed
blood build blood_agent.main -o blood-agent     # needs Clang 16+
```

## Use

```sh
blood-agent                          # REPL; Ctrl+C cancels the turn, at the prompt it quits
blood-agent -p "fix the failing test" # one task; final answer on stdout, exit 0 or 1
blood-agent --resume <id>            # continue a session (also with -p)
blood-agent --model NAME --max-turns 50
```

In one-shot mode stdout carries only the final answer. The session id and each tool call go to
stderr. Exit status is 0 when the model finishes, 1 on an error, Ctrl+C or the turn limit, and 2
for bad arguments.

| Variable | Default | |
|---|---|---|
| `BLOOD_AGENT_BASE_URL` | `http://127.0.0.1:4010/v1` | plain HTTP and private addresses are allowed |
| `BLOOD_AGENT_MODEL` | `local/chat` | `--model` overrides it |
| `BLOOD_AGENT_API_KEY` | none | sent as a bearer token; removed from the environment of `bash` commands |

Sessions are JSONL in `~/.blood-agent/sessions/<id>.jsonl`, one OpenAI-format message per line,
appended as they happen. The system prompt is not stored. Ids are UTC timestamps.

## Architecture

```
main.blood       args, env, REPL, one-shot; wires the layers
  └ agent.blood      the loop: model -> tool calls -> results -> model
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

`blood test`: 21 passed. Against the live gateway: the [end-to-end run](docs/transcript.md), REPL
Ctrl+C during streaming, during `sleep 40` (no process left behind) and at the prompt, `--resume`,
a piped REPL, and the error paths (connection refused, bad model, bad key, bad session id).

## Numbers

Measured 2026-12-24 on Glazed (Apple silicon, macOS), against pi 1.2.0, same gateway, same model
(`local/chat`). "pi" is the installed configuration with its skills and three extensions. "pi bare"
adds `--offline -ne -ns -nc -np --no-mcp --no-themes --no-session`. The host is shared and busy
(5-minute load 4 to 5.3), so read small differences as noise.

| | blood-agent | pi | pi bare |
|---|---|---|---|
| Start to first prompt, median of 10 | 4 ms | 205 ms (307 ms with skills listed) | 181 ms |
| Idle RSS | 2.5 MB | 160 MB | 122-127 MB |
| Peak RSS during the task, 5 runs | 3.6-3.8 MB | 151-154 MB | 147-150 MB |
| Task wall time, median of 5 | 1.97 s | 2.75 s | 2.66 s |
| On disk | 2.0 MB binary (links only libSystem) | 147 MB package + 7 MB `fd`/`rg`, plus Node 24 (84 MB) | same |

- The task is "create fizzbuzz.py, run it, tell me the output". All 15 measured runs passed.
- An earlier batch had one blood-agent failure in 5: the model mistyped the long absolute temp path
  and wrote the file one directory up. The system prompt now asks for relative paths. The model
  still sometimes uses absolute ones.
- Task time is mostly the model. pi sends a longer system prompt and does more than this does, so
  the gap is not a measure of Blood against TypeScript.
- Startup compares a program that draws `> ` with a full TUI that loads resources.
- Peak RSS is the agent process only, sampled every 10 ms. Tool subprocesses are excluded.

### Compile times

Cold object cache, precompiled `std`, dependencies already fetched. Median of 3. Compiles this
program plus `pkg/http`, `tls` and `schedule`.

| | release (default) | `--dev` |
|---|---|---|
| Clean | 3.4 s (26 s CPU) | 2.7 s (12 s CPU) |
| Nothing changed | 0.05 s | 0.06 s |
| One constant edited | 1.2 s | 1.1 s |
| One function body edited | 0.76 s | 0.57 s |
| Binary | 2.0 MB | 4.6 MB |

A clean release build peaked around 1.5 GB of compiler memory. The `.blood` store in the project is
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

## v1

Roughly in order:

1. **Context management.** Nothing trims or compacts history; a long session will overflow the
   model's window. Track `usage`, then summarise or drop old tool output.
2. **A permission gate or sandbox** for `bash` and writes outside the working directory.
3. **Project instructions** (`AGENTS.md`) in the system prompt.
4. **Line editing** in the REPL (history, arrows, multi-line paste). Today it is the terminal's
   cooked mode, and pasted newlines send separate prompts.
5. **Show reasoning** (`reasoning_content`) and tool output; a slow reasoning model looks hung.
6. A `--json` event stream for programmatic drivers, and token counts per run.
7. Parallel read-only tool calls, and `grep`/`glob` if the model keeps shelling out for them.
