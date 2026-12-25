# Blood Light

*Grab yourself a Blood Light.*

A minimal coding agent written in [Blood](https://github.com/anomalyco/blood) v0.0.22: one
model, four tools (`read`, `write`, `edit`, `bash`), a loop. About 3,500 lines plus 1,200 of tests.
It talks to any OpenAI-compatible `/v1/chat/completions` endpoint with streaming and tool calls.

A permission gate asks before, or denies, commands, writes and reads outside the project. There is no sandbox: what you allow
runs as you. In a terminal it opens a full-screen interface.

## Build

```sh
blood test                                      # 64 tests, no model needed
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

In a terminal, `blood-light` opens a full-screen interface built on Blood's `pkg/tui`; `-p`,
`--plain` and a redirected stdin or stdout don't use it. [A text capture of a session](docs/tui-session.md).

- Transcript: prompts, streamed replies, tool calls with their output folded to 5 lines (`bash`
  shows the end, others the start), reasoning dimmed when the server sends `reasoning_content`, and
  trimming, compaction and denial notices.
- A multi-line input box, a state line with a spinner, and a status line with model, mode, context
  used and session id.

| Key | |
|---|---|
| Enter / Shift+Enter or Alt+Enter | send / new line |
| Arrows | move in the text; Up on the first line and Down on the last recall prompts |
| PgUp, PgDn | scroll |
| Ctrl+O | show or fold tool output |
| Tab | complete a slash command |
| `y`, `n`, `a` | answer a permission prompt |
| Esc | interrupt the turn |
| Ctrl+C | interrupt, or clear the input; twice within 2 s quits |
| Ctrl+D (empty input) | quit |

| Command | |
|---|---|
| `/help` | keys and commands |
| `/model [NAME]` | show or set the model (the context window stays as it was) |
| `/permissions [ask\|auto\|yolo]` | show the mode and grants, or change the mode |
| `/compact` | summarise the older history now |
| `/clear` | start a new session |
| `/resume [ID]` | list recent sessions, or continue one |
| `/expand`, `/quit` | |

You can type the next prompt while a turn runs. The screen stays on the main thread and a worker
task talks to the model, with cancel by request id. `chat.blood` holds what is shown and takes the
keys, and is tested with `tui.TestApp`; `tui.blood` owns the terminal and supplies `Stdio`,
`Approver`, `Interrupt` and `Observer` layers, so the agent loop is the same in all three modes.

## Permissions

| Mode | `bash` | writes inside | reads inside | reads outside | writes outside |
|---|---|---|---|---|---|
| `ask` | asks | asks | allowed | asks | denied |
| `auto` | read-only commands run, the rest ask | allowed | allowed | asks | denied |
| `yolo` | allowed | allowed | allowed | allowed | allowed |

"Inside" is the working directory. At a prompt, `y` allows once, `n` denies, and `a` remembers the
command prefix or the path for the rest of the session. An `a` on a read grants reading only. Where
nothing can be asked (`-p`, or stdin is not a terminal), anything that would ask is denied, and the
model is told why. The exit status is still 0.

**Secrets** ask for both reading and writing, even inside the directory: `.env*`, `*.pem`, `*.key`,
`id_*`, `.netrc`, anything under `.ssh`, `.aws` or a keychain, names containing `token` or `key`
under `.config`, and pi's `models.json`. A directory grant does not cover them; `--allow-path` must
name the file, or the whole command must be an `--allow-bash` rule.

**Commands that read** (`cat`, `head`, `tail`, `less`, `grep`, `rg`, `ls`, `find`, `wc`, `sed`,
`awk` and a few more) have their path arguments judged the same way, even when a rule allows the
program. Globs ask if they could match a secret. A recursive `grep` or `rg` scans its targets first
and asks if it would open a secret or follow a link out; `--exclude=NAME` skips one.

- Read-only means `ls`, `cat`, `grep`, `rg`, `head`, `tail`, `wc`, `pwd`, `find` without its acting
  flags, and `git status`, `diff` and `log` inside a repository. Test runners are not included:
  `auto` lets the model write project files, so running tests would run what it wrote. Add one with
  `--allow-bash 'blood test'`.
- A command containing `;`, `&`, `|`, `<`, `>`, `$`, a backtick, a backslash or a newline always
  needs approval. Prefix rules match whole words, so `--allow-bash ls` does not allow `ls; rm -rf x`.
- Paths are resolved through `..` and symlinks before judging. `.git` and `.blood-light` ask in `auto`.
- `--allow-path DIR` (repeatable) permits reading and writing under another directory.
- Every decision is written to the session JSONL.

**Grant files.** `~/.blood-light/permissions.json` is yours and applies as it is:
`{"allow_bash": ["blood test"], "allow_paths": ["../shared"]}`. A project's
`.blood-light/permissions.json` arrives with the repository, so it grants nothing until you have
seen it and said yes. The approval is stored in `~/.blood-light/trusted.json` with a hash of the
content, so a changed file asks again. `-p` ignores an unapproved one with a warning.

What the gate does not cover:

- An allowed command can do anything your account can. Programs other than the readers above are
  not checked for what they open.
- `git diff` and `git log -p` can print tracked secrets, or files of a repository above the
  directory.
- Secrets are recognised by name only. One in `config.yaml` is read like any file.
- `AGENTS.md` is read at startup without the gate, even if it is a link elsewhere.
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
  ├ tui.blood        the terminal and its layers   (chat.blood: what is shown, pure)
  ├ project.blood    AGENTS.md discovery
  └ agent.blood      the loop: model -> tool calls -> results -> model
      ├ context.blood    trimming and compaction
      ├ permissions.blood  the gate   (access.blood: secrets and reads, trust.blood: project files)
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

`blood test`: 64 passed. Against the live gateway, on `local/chat`:

- v0: the [end-to-end run](docs/transcript.md), REPL Ctrl+C during streaming, during `sleep 40` and
  at the prompt, `--resume`, a piped REPL, and the error paths.
- Trimming, with an 8,000-token window: one session stubbed 6 results and compacted 23 messages into
  about 2,560 tokens; the model reread the cut files and reported all four values correctly. A second
  compacted a long pasted history and recalled three facts from it after `--resume`.
- AGENTS.md: a rule in a parent directory was followed, and was not with `--no-context-files`.
- Gate: in `-p`, a write outside the directory was denied and the model reported it; `ls` ran
  unprompted in `auto`; `ls; touch x` was denied. In the REPL: `y`, `n`, `a` and Ctrl+C at the prompt.
- Read gate, in `-p`: a read of `../outside.txt` and `cat .env` were denied with the reason, and an
  unapproved project permission file was ignored with a warning.
- Screen, in a pseudo-terminal: the trust prompt (not repeated on the second start), tool folding
  and Ctrl+O, approve and deny, a secret read prompting, every slash command, a multi-line paste,
  history, Esc during a streamed reply, Ctrl+C during `sleep 41` (no process left), and Ctrl+C
  twice to quit. `local/chat` sends no `reasoning_content`, so the dimmed reasoning is covered by
  tests only.

## Numbers

v1 (`2e3352a`) and this build, measured alternately on Glazed (Apple silicon, macOS), 2026-12-25,
5-minute load 2 to 3.

| | v1 | now, `--plain` | now, screen |
|---|---|---|---|
| Start to first prompt, median of 10 | 10.1 ms | 10.6 ms | 11.0 ms |
| Idle RSS, 3 runs | 3.3 MB | 3.9 MB | 4.8 MB |
| Peak RSS, `-p` task, 5 runs | 4.1-4.3 MB | 4.6-4.8 MB | |
| Peak RSS, 20 s of a long streamed reply | | | 5.7 MB |
| Task wall time, `-p`, median of 5 | 1.89 s | 2.01 s | |
| Binary | 2.31 MB | 3.22 MB | |

The task is "create fizzbuzz.py, run it, tell me the output" in `yolo`; all 10 runs passed. Startup
includes asking `/v1/models` for the context window, and these runs used an empty `HOME`. Peak RSS
is the agent process only, sampled every 10 ms.

For scale, pi 1.2.0 measured on 2026-12-24 against v0: 205 ms to first prompt, 160 MB idle,
151-154 MB peak, 2.75 s for the task. pi does much more.

### Compile times

Cold object cache, precompiled `std`, dependencies already fetched, release build, median of 3.

| | v1 | now |
|---|---|---|
| Clean | 3.3 s | 4.0 s |
| Nothing changed | 0.04 s | 0.07 s |
| One function body edited | 0.53 s | 0.76 s |

The `.blood` store in the project had grown to 578 MB after two days of builds; the v0.0.22
toolchain is 223 MB.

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
- **A layer that needs both the screen and `http.Client` fails `blood build`** with
  `worker_violation`, though `blood check` passes. Each requirement alone builds. The model therefore
  runs in a worker task and reaches the screen's `Model` layer through channels.
- **`pkg/tui`:** a column that overflows squashes its lines rather than scrolling, and `Scroll` does
  not clamp a large offset, so the transcript wraps and slices its own lines.

## Next

1. **Screen:** Markdown, mouse scrolling, expanding one tool call rather than all, a picker for
   `/resume` and `/model`, and images. Scrolled-up text moves while a reply streams.
2. **A sandbox** for `bash`.
3. **Line editing** in `--plain`: pasted newlines send separate prompts there.
4. A `--json` event stream for programmatic drivers.
5. Parallel read-only tool calls, and `grep`/`glob` if the model keeps shelling out for them.
