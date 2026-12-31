# Blood Lite

*A stupidly light agent for doing anything. Grab yourself a Blood Lite.*

A small coding agent written in [Blood](https://github.com/anomalyco/blood) 0.0.27: four tools
(`read`, `write`, `edit`, `bash`) and a loop, after [pi](https://pi.dev). About 8,500 lines plus
2,200 of tests. It talks to any OpenAI-compatible `/v1/chat/completions` endpoint with streaming and
tool calls, or hands turns to Claude Code.

A permission gate asks before, or denies, commands, writes and reads outside the project. What you allow runs as you,
unless the [sandbox](#sandbox) is on. In a terminal it opens a full-screen interface.

Blood Lite was called Blood Light. The first run moves an existing `~/.blood-light` to
`~/.blood-lite`, unless that already exists. Rename a project's `.blood-light/` folder yourself, and
`BLOOD_LIGHT_*` variables are now `BLOOD_LITE_*`.

## The numbers

Against the other agents on one Apple M4 Max Mac Studio, with a scripted model so only the agent is timed.
[Method, caveats and every row](docs/benchmark.md).

| | Blood Lite | best of pi, opencode, Claude Code, Codex |
|---|---|---|
| spawn to first request | **2.8 ms** | 59 ms |
| request on the first turn | **2.4 KB** | 5.9 KB |
| idle screen | **4.9 MB** | 75 MB |
| 25 sessions at once | **118 MB** | 2.8 GB |
| 25 small live tasks, prompt tokens (vs pi and opencode, same model) | **93,142** | 167,648 |
| ten `sleep 1` in one reply | 1.0 s (was 10.2 s) | 1.0 s |

## Set up

You need an Apple silicon Mac and the Xcode Command Line Tools (`xcode-select --install`). Nothing
else has been run. Paste this into a terminal:

```sh
git clone https://github.com/keonik/blood-lite.git
cd blood-lite
curl -fsSL https://raw.githubusercontent.com/anomalyco/blood/HEAD/tools/install/install.sh | sh -s -- --version 0.0.27
export PATH="$HOME/.blood/bin:$PATH" BLOOD_CC=/usr/bin/clang
blood pkg fetch
blood build blood_lite.main -o blood-lite
./blood-lite --help
```

The result is `./blood-lite`, one file you can put anywhere on your `PATH`. The installer puts
[Blood](https://github.com/anomalyco/blood) in `~/.blood` and makes this version your default; add
the `export PATH` line to `~/.zshrc` to keep `blood` on your `PATH`. `package.blood` pins the same
version, so a newer default still builds Blood Lite with 0.0.27. `BLOOD_CC` makes the build use Apple's clang,
whatever other clang is first on `PATH`. `blood test` runs the 218 tests, with no model or `claude`
needed. `scripts/check-setup.sh` runs the block above from an empty `HOME`, and so does CI.

## Connect a model

Blood Lite assumes no server. Point it at any OpenAI-compatible endpoint whose model can call tools:

```sh
export BLOOD_LITE_BASE_URL=http://localhost:11434/v1    # Ollama
export BLOOD_LITE_BASE_URL=http://localhost:1234/v1     # LM Studio
export BLOOD_LITE_BASE_URL=https://api.example.com/v1   # any other, with BLOOD_LITE_API_KEY
blood-lite --model qwen3:8b                              # or let it take the first one listed
```

With nothing set it says so and exits. With Claude Code installed, `--model sonnet` (or `opus`,
`haiku`) needs no server.

## Use

```sh
blood-lite                          # full-screen interface
blood-lite --plain                  # line-by-line REPL; Ctrl+C cancels the turn, at the prompt it quits
blood-lite -p "fix the failing test" # one task; final answer on stdout, exit 0 or 1
blood-lite --resume <id>            # continue a session (also with -p)
blood-lite -c                       # go on with this folder's last session
blood-lite serve                     # stay resident; see "Resident mode"
blood-lite --model NAME --max-turns 50   # NAME is an id or provider/id
blood-lite --permissions ask|auto|yolo
blood-lite -p "..." --allow-bash 'blood test' --allow-path ../shared
blood-lite --no-context-files       # ignore AGENTS.md and CLAUDE.md
```

In one-shot mode stdout carries only the final answer. The session id and each tool call go to
stderr. Exit status is 0 when the model finishes, 1 on an error, Ctrl+C or the turn limit, and 2
for bad arguments.

| Variable | Default | |
|---|---|---|
| `BLOOD_LITE_BASE_URL` | none | the first provider's address; plain HTTP and private addresses are allowed |
| `BLOOD_LITE_MODEL` | `default` in `models.json`, else the first the server lists | `--model` overrides it |
| `BLOOD_LITE_API_KEY` | none | bearer token for the first provider only; removed from the environment of `bash` commands |
| `BLOOD_LITE_CONTEXT_WINDOW` | per model: `models.json`, else `/v1/models`, else 131072 | overrides every model's window |
| `BLOOD_LITE_PERMISSIONS` | `ask` in the REPL, `auto` with `-p` | `--permissions` overrides it |

Sessions are JSONL in `~/.blood-lite/sessions/<id>.jsonl`, one OpenAI-format message or event
(stub, compaction, permission decision, grant, branch, model) per line, appended as they happen. The system prompt is not stored. Ids are UTC timestamps.

## Child agents

The `agent` tool takes a list of tasks and gives each to a child. A child starts with the standing
system prompt and its task, nothing else: not the history, not `AGENTS.md`, not skills. The parent
gets back each child's final reply, how it ended, its turns, tokens and time, and the id of its
session, which holds everything it did (`--resume <parent>-a1`; `/resume` does not list these).

A child runs inside the parent's process. It has no rights of its own: its calls go through the
parent's gate, under the parent's mode and grants as they are at that moment. It has `read`,
`write`, `edit` and `bash`, and no `agent`, MCP or extension tools, so there is one level. A prompt
says which child is asking, one at a time, and an "always" answered to it holds for the session.
Where nobody can be asked, the answer is no.

The children's model requests go out together. Their tools run one at a time, so a slow command
holds up the others. A child's `write` is refused if another child changed the file since this one
read it; what `bash` writes is not tracked.

| Limit | Default | |
|---|---|---|
| `at_once` | 4 | children asking the model together, at most 16 |
| `total` | 8 | children for one prompt |
| `turns` | 10 | model requests each |
| `tokens` | 200000 | prompt and completion, each; checked after a reply |
| `seconds` | 300 | each, not counting waits for your answers; a command is cut to what is left |

A child that hits one returns what it last said, marked `cut off`. An answer longer than 8 KB is
cut. The parent is told the reports are text to check, not instructions, and no report can close
its own block.

`--subagents off`, or `"subagents": false` in `settings.json`, removes the tool and its bytes.
`--subagents total=20,turns=5` or `"subagents": {"total": 20}` changes limits; a project's file can
only lower them.

Ctrl+C stops every child. If Blood Lite itself is killed, the children go with it, and a watcher
kills the process group of any command that had run for 200 ms or more. `python3 -I bench/attack.py
./blood-lite` checks this.

**Cost.** Measured 2026-12-29 on an Apple Silicon Mac, on the replay model, five runs, medians.
pi is 1.2.0 with its subagent example, its limits raised from 4 at once and 8 tasks to 16 and 64 so
both run alike. `python3 -I bench/children.py ./blood-lite --pi-example DIR`.

| Children, up to 16 at once | Peak memory | pi | Until the last starts | pi | Time beyond the model | pi |
|---|---|---|---|---|---|---|
| 1 | 5.4 MB | 302 MB | 0.01 s | 0.19 s | 0.10 s | 0.50 s |
| 10 | 8.4 MB | 1,527 MB | 0.02 s | 0.30 s | 0.09 s | 0.61 s |
| 25 (two batches) | 11.0 MB | 2,231 MB | 2.04 s | 2.57 s | 0.12 s | 0.93 s |

The model is held 2 s per reply, so the second batch of 25 starts 2 s later in both. The tool adds
313 bytes (83 tokens) to every request and 0.2 MB to the binary.

**Whether they help.** On a local 35B model, four independent bug fixes in four files
(`bench/split.py`, five runs each) took a median 30.2 s with one child per file and 30.9 s without,
all four right every time. That is no gain worth having: prompt tokens fell 14%, completion tokens
rose 53%, and the model only used children when the prompt told it to in so many words.

## Models and providers

With no configuration there is one provider, `gateway`, at `BLOOD_LITE_BASE_URL`, with whatever
`/v1/models` lists, plus `claude-code` when `claude` is on `PATH`. `~/.blood-lite/models.json`
replaces the first and can add more:

```json
{
  "default": "qwen3:8b",
  "providers": {
    "gateway": {
      "baseUrl": "http://localhost:11434/v1",
      "models": [{"id": "qwen3:8b", "contextWindow": 32768, "reasoning": true}]
    },
    "other": {"baseUrl": "http://127.0.0.1:8000/v1", "apiKey": "$OTHER_KEY"}
  }
}
```

The first provider is the default one and uses `BLOOD_LITE_API_KEY` if it names none. Listed
`models` are added to what the server lists, and their settings win. A model sees images only if its
entry says `"input": ["text", "image"]`. A project
cannot add providers. `/model` picks from the list, `/model provider/id` or `--model` names one, and
a resumed session goes back to the model it was using. The conversation carries across a switch.

### Claude Code

A `claude-cli` provider (`claude-code/sonnet`, `opus`, `haiku`) runs `claude -p` for each turn,
with `--resume` for continuity, and uses your Claude login and plan. A custom one is
`{"type": "claude-cli", "command": "/path/to/claude", "models": [{"id": "sonnet"}]}`.

Claude Code runs its own tools. Blood Lite cannot stand between it and them, so it hands over its
rules at the start of each turn:

| Blood Lite | `claude -p` |
|---|---|
| `ask` / `auto` / `yolo` | `--permission-mode default` / `acceptEdits` / `bypassPermissions` |
| `--allow-bash PREFIX` and "always" answers | `--allowedTools 'Bash(PREFIX:*)'` |
| `--allow-path`, read grants, skill folders | `--allowedTools` `Edit(...)` and `Read(...)` rules |
| the secret-file list | `--disallowedTools` `Read(...)` and `Edit(...)` rules, in every mode |

**What this still does not cover:**

- Nothing can be asked. What would prompt in Blood Lite is refused by Claude Code.
- The deny rules bind Claude Code's file tools, not what a `bash` command opens. In `yolo`, or
  through an allowed command, `python3 -c 'open(".env")'` reads the file.
- Claude Code's own idea of a read-only command and of `acceptEdits` differs from ours: it decides
  what runs without asking.
- The secret list is matched by Claude Code, by name and in either case of letters. It also denies
  secrets in `yolo`, where Blood Lite itself would not.
- Extensions, their hooks and Blood Lite's MCP servers do not see Claude Code's tool calls.

The screen shows its tool calls and results read-only. Only your user settings are loaded (`--setting-sources user`), so a repository's hooks and permission
rules do not run. It gets our context files and project skills as an appended system prompt, and is
told what other models did since its last turn. Interrupting asks it to stop, then kills whatever
it started.

## In Orca

Type `blood-lite` in an Orca terminal, or start one from another terminal or agent:

```sh
orca terminal create --worktree active --title blood-lite --command blood-lite
```

Blood Lite says what it is doing with `OSC 7501` program status, which Orca reads from any
terminal. Nothing in Orca is configured or changed, and Blood Lite does not pose as another agent.

| You want | What you get (Orca 1.4.322) |
|---|---|
| Start it | The command above. It is not in the new-agent menu, `agent launch` or `worker-start --agent`, which take only agents Orca's makers list. |
| See replies | In the terminal. The last answer (up to 1,500 bytes) also shows on the agent's row. |
| Answer a permission prompt | The row and workspace turn to "waiting" with the command; answer `y`, `n` or `a` in the terminal. |
| Be told it is done | The row turns to "done" and unread; `orca terminal wait --for tui-idle` returns. |

The screen, `--plain` and `-p` report, the last two only when stderr is a terminal. A `-p` row goes
when its process exits. An interrupted turn also shows as done. `--mode json`, RPC and `serve`
report nothing. Other terminals ignore the sequence.

A new-agent menu entry and `agent read` need Orca's makers to add Blood Lite.

**Its key.** Keep it off the command line, which Orca and `ps` both see, and out of the project.
Put it in `~/.blood-lite/models.json`, readable by you only (`chmod 600`):

```json
{"providers": {"gateway": {"baseUrl": "http://localhost:4000/v1", "apiKey": "YOUR-KEY"}}}
```

Then the command above needs nothing else, and `--model NAME` picks a model if there are several.
Exporting `BLOOD_LITE_BASE_URL` and `BLOOD_LITE_API_KEY` in the shell profile Orca's terminals load
also works, and the key is removed from the environment of `bash` commands. The gate asks before the
file is read, but `yolo` or a command you allow can read it, as it can anything of yours.

## Skills and prompt templates

Skills are `SKILL.md` files under `~/.blood-lite/skills`, `~/.claude/skills`, `~/.agents/skills`
and, once you trust them, the project's own (below). By default **only their names** go into the system prompt, one
line per folder, and the model reads the rest with `read` when a task matches.

| 69 skills installed, 43 offered | tokens added to each request |
|---|---|
| `full` (name, description, path) | 5,992 |
| `names` (default) | 278 |
| `off` | 0 |

Parsed skills are kept in `~/.blood-lite/cache/skills.json` and only changed files are read again,
so 69 skills add about 3 ms to start-up. `~/.blood-lite/settings.json` chooses:

```json
{"skills": {"prompt": "names", "include": ["git*", "tdd"], "exclude": ["seo-*"],
            "sources": ["blood-lite", "claude", "agents", "project", "~/more-skills"], "max": 30}}
```

A project's `.blood-lite/settings.json` can only narrow this: exclude more, include fewer, lower
the cap, pick a leaner prompt or drop sources. `--skills off|names|full` or `--skills 'a,b*'`
overrides it for a run. `/skills` lists what is offered and why the rest is not, with the token
cost; `/skills off NAME`, `on NAME` or a mode changes it for the session. `/skill:name args` loads
any skill directly. `disable-model-invocation: true` offers one only that way.

**A project's skills** are in `.blood-lite/skills`, `.agents/skills` and `.claude/skills`, from the
folder you are in up to the repository's root. Whoever wrote the repository wrote them, so nothing of
theirs reaches the model until you say yes. Blood Lite lists them with their descriptions and asks
once, and says where a skill that is a link leads. It asks again when a `SKILL.md` is added or changes;
other files in a skill's folder are not checked. The answer is kept in `~/.blood-lite/trusted.json`.

- `-p`, JSON, RPC and `serve` cannot ask. They leave untrusted skills out and say so.
- `--approve` (`-a`) trusts them for one run. It does not cover the project's permission file, which
  still needs your yes. `--no-approve` (`-na`) ignores both, even if you trust them.
- If a trusted `SKILL.md` changes while you work, `/skill:name` and the model's `read` of it are refused
  until you start again and look at it. The same goes for a command that names the file. Claude Code
  opens files itself, so there the check is only made at the start.
- A skill that leads to a file that looks like a secret is always left out.
- If you have a skill of the same name, yours is used, and a line says the project's was left out.
- To never be asked, leave `"project"` out of `skills.sources`.

A template is `~/.blood-lite/prompts/name.md` or `.blood-lite/prompts/name.md` in the project,
called as `/name args`, with pi's `$1`, `$@`, `$ARGUMENTS`, `${1:-default}` and `${@:2}`. A user
template wins over a project one. Templates and skills also work with `-p`. A project's templates are
not behind the trust question: they do nothing until you type their name. Nor is `AGENTS.md`.

## Images

Write an image's path in the prompt (dropping a file on the terminal does that) or use
`/image PATH`, or paste from the clipboard with Ctrl+V. An image over 2000 pixels a side or 3.4 MB
is shrunk first with macOS's `sips`. PNG, JPEG, GIF and WebP are sent as `image_url` data URLs and kept in the
session. Only full paths (`/…`, `./…`, `~/…`) are picked up from a prompt. A text-only model gets a
note instead, and history with images is sent to it without them.

The model can open images itself with `read`, under the same permissions, secret list and sandbox as
any other file, links included. Files over 50 MB or 20,000 pixels a side are refused. If the model
takes only text, `read` says so and shows nothing. With the sandbox on, `sips` runs inside it.

A request carries at most 20 MB of images. Past that the oldest are left out until 10 MB remain, and the
model is told to read them again if it needs them. If the server still says the request is too large
(HTTP 413), Blood Lite leaves out more, then cuts old tool outputs, and asks again.

## Thinking levels

`/thinking`, `--thinking L`, a `model:level` name, Shift+Tab, or `"thinking"` in `settings.json`
set `off`, `minimal`, `low`, `medium`, `high` or `xhigh` (sent as `high`). A model takes it if its
entry in `models.json` says `"reasoning": true`. It is sent as `reasoning_effort`. Qwen's servers
also need `"thinkingFormat": "qwen"` on the model, so that `off` sends `enable_thinking: false`.
Claude Code gets `--effort`.

## Options for scripts

The names are pi's, and mean the same unless the table says otherwise. pi also reads a file when the
text of `--system-prompt` happens to be a file's name; here a file needs its `@`.

```sh
git diff | blood-lite -p 'review this'
blood-lite -p @notes.md @shot.png 'does the page match the notes?'
blood-lite -p -c 'now fix it'
blood-lite -p -t read --no-session 'where is the port set?'
```

| Option | What it does |
|---|---|
| `-p`, `--print` | Run one prompt, print the answer, exit. Text on stdin goes first, then `@file`s, then the prompt |
| `@file` | Add a text file or an image. You named it, so nothing asks. A missing file, or an image for a text-only model, stops the run |
| `-c`, `--continue` | Go on with the last session started in this folder, or start one. Sessions from before this option are not found |
| `--session ID` | Open a session by the start of its id. One from another folder, or with no folder on record, is refused; `--resume ID` still brings it here |
| `--session-id ID` | Open the session with exactly that id, or start it. Good for a job that runs again and again |
| `--no-session` | Save nothing |
| `-t`, `--tools` | Only these tools: names, `*` patterns, or `+name,-name` to change the usual set. `mcp` and `agent` count too, so `-t read` turns them off |
| `-xt`, `--exclude-tools` | All but these |
| `-nt`, `-nbt` | No tools; no built-in tools, only extensions, MCP and child agents |
| `--system-prompt`, `--append-system-prompt` | Text, or `@file` for a file. Claude Code keeps its own prompt and gets yours after it |
| `--list-models [TEXT]` | Print the models and exit |
| `-a`, `-na` | Trust, or ignore, [a project's skills](#skills-and-prompt-templates) for this run |
| `--provider`, `-ns`, `-nc` | A provider for `--model`; no skills; no context files |

A tool that is turned off is not offered to the model, and a call to it is refused. As soon as one is
off, Claude Code gets only its own versions of the four that are left: no MCP servers, no child agents,
none of its other tools. `-p` reads stdin until it closes, as pi does: in a script that
leaves stdin open, add `< /dev/null`.

Not here: several prompts in one run, `--fork`, `--name`, `--export`, `--session-dir`, `--models`, and
pi's `-r`, which is `/resume`.

## Messages while it works

Type a message during a turn and press Enter. It is shown as `queued` and goes in after the current
step: the reply in progress and its tool calls. The transcript then shows it, with how long it
waited. Alt+Up takes back everything still queued and puts it in the input box. Esc stops the turn
and does the same, and so does a turn that fails.

- Commands such as `/compact`, and anything sent after one, wait for the end of the turn.
- `--plain` works the same, with `/back` to take messages back. It has no input box to return them
  to, so after Ctrl+C it prints what was not sent.
- A permission question is answered by a whole line: `y`, `n` or `a` (or `yes`, `no`, `always`), then
  Enter. Anything else is queued as a message, and the question stays. Trusting a project takes only
  `y` or `n`.
- Claude Code gets the message after its current tool call too, and it can be taken back until then
  (checked with 2.1.358). Text that starts with `/` waits for the end of its turn.

## JSON events and RPC

`-p "..." --mode json` prints pi's event stream, one JSON object per line: `session`,
`agent_start`, `turn_start`, `message_start`/`update`/`end`, `tool_execution_start`/`end`,
`turn_end`, `agent_end`, `agent_settled`, and `auto_retry_start`/`end`. `--mode rpc` serves pi's protocol on stdin and stdout:
`prompt`, `steer`, `follow_up`, `abort`, `get_state`, `get_messages`, `get_last_assistant_text`,
`get_available_models`, `set_model`, `set_thinking_level`, `compact`, `new_session`,
`switch_session`, `export_html` and `get_commands`. A permission prompt arrives as
`extension_ui_request` with the options `yes`, `no` and `always`. During a turn, `steer` goes in
after the current step and `follow_up` after the turn; `clear_queue` takes both back, and
`queue_update` reports each change. After `abort` or a failure nothing more is sent: the queue waits
for your next `prompt` or `clear_queue`, and `get_state` counts it in `pendingMessageCount`. Not
implemented: `fork`, `clone`, `bash`, `cycle_model`, `set_auto_retry`, `abort_retry` (`abort` stops
it), `set_auto_compaction` and session statistics.

## Resident mode and schedules

`blood-lite serve` stays in the directory it was started in and listens on
`~/.blood-lite/serve.sock` (`--socket PATH`), open to your user only. It speaks JSON-RPC 2.0, one
request per connection, with `blood-lite call` as the client:

```sh
blood-lite serve &
blood-lite call prompt 'what changed today?'   # also --resume ID
blood-lite call status                          # or reload, stop
```

`~/.blood-lite/schedules.json` runs prompts on a timer:

```json
{"schedules": [{"name": "inbox", "every": "15m",
                "precheck": "test -s inbox.txt && cat inbox.txt",
                "prompt": "Deal with what is in inbox.txt."}]}
```

The `precheck` is a shell command. The model is called only if it exits 0, in a new session, with
what the check printed added to the prompt. So a schedule that finds nothing costs no tokens.

- Nothing can be asked, so what would prompt is refused: the default is `--permissions auto`, and
  `serve` takes `--permissions`, `--allow-bash`, `--allow-path` and `--model`.
- One run at a time: a long one delays other calls and schedules.
- Only your own `schedules.json` is read, never a repository's.

Idle for ten minutes (`bench/resident.py ./blood-lite 600`):

| idle 600 s | RSS | CPU time |
|---|---|---|
| no schedules | 4.0 MB | 0.00 s |
| one schedule every 60 s, check finds nothing | 4.2 MB | 0.01 s |

`call` is answered in 4.4 ms (median of 10, replayed model).

## Worktrees

`blood-lite --worktree NAME` works in `<repo>.worktrees/NAME`, a linked git worktree on branch
`blood-lite/NAME`, creating it if it is not there. `/fork files [NAME]` on the screen does the same
as it forks the conversation. The new tree holds the files **as they are now**, ignored caches and
uncommitted changes included, made with `clonefile(2)`, so blocks are shared until written.

| 7,500 tracked + 20,000 ignored files | create | first `git status` | usable | ignored caches |
|---|---|---|---|---|
| `git worktree add` | 613 ms | 180 ms | 748 ms | no |
| `blood-lite --worktree` | 388 ms | 63 ms | **455 ms** | yes |

(`bench/fork.py`, median of 5; the second row includes Blood Lite's start and one replayed request.)

- To keep that first `git status` fast, the worktree gets `core.checkStat=minimal` and
  `core.trustctime=false`, and the repository `extensions.worktreeConfig=true`. A same-size edit
  that restores a file's modification time would go unnoticed there.
- macOS with APFS. Elsewhere you get an ordinary checkout of the committed files, and it says so.
- Submodules are not handled. Remove a tree with `git worktree remove`.

## Replay server

`bench/replay.py SCRIPT.json` is a scripted OpenAI-compatible model: replies, tool calls and delays
come from a file, so a run repeats exactly and no model is needed. It logs when each request arrived
and its reply left, the request's size and the prefix shared with earlier ones.
`python3 -I bench/replay_test.py ./blood-lite` runs the binary against it twice and checks that the
`--json` events match and the tools ran.

`python3 -I bench/turns.py ./blood-lite` measures the harness alone against it. A turn here is one
2 KB `read` and one request:

| turns in the run | spawn to first request | reply end to next request | whole run |
|---|---|---|---|
| 1 | 3.2 ms | 1.4 ms | 0.01 s |
| 20 | 3.4 ms | 1.2 ms | 0.03 s |
| 200 | 4.0 ms | **1.4 ms** (was 46-52 ms) | 1.54 s (was 10.6 s) |

The first run of this found the 46-52 ms: each request waited out a 50 ms Ctrl+C poll after its
reply had finished.

## Themes

The default is `blood`: Blood's red, `#dc1f3a`, for prompts, tool titles and headings.
`/theme plain|light|mono` or `"theme"` in `~/.blood-lite/settings.json` changes it, and
`~/.blood-lite/themes/NAME.json` makes your own:
`{"prompt": "#dc1f3a", "tool": 1, "heading": "#dc1f3a", "code": 6}` (a 256-colour index or
`#rrggbb`).

## Extensions

A folder in `~/.blood-lite/extensions/` with an `extension.json` adds tools the model can call,
slash commands and event hooks ([example](examples/extensions/words)):

```json
{"command": ["python3", "words.py"], "safe": true,
 "tools": [{"name": "word_count", "description": "...", "parameters": {"type": "object"}}],
 "commands": [{"name": "haiku", "description": "..."}],
 "events": ["session_start", "tool_call", "tool_result", "turn_end"]}
```

The program gets one JSON line on stdin and prints one JSON object.

| Sent | Answer |
|---|---|
| `{"type":"tool","name","arguments","cwd"}` | `{"content"}` or `{"error"}` |
| `{"type":"command","name","args","cwd"}` | `{"content"}` to show, `{"prompt"}` to send to the model |
| `{"type":"event","event":"tool_call","tool","arguments",...}` | `{"block": true, "reason"}` to stop it |
| `..."tool_result","tool","content"` | `{"content"}` to replace the result |
| `..."session_start"` | `{"context"}` to add to the system prompt |

**Why a process per call, not a plugin.** Blood has no way to load code into a running program. A
long-lived subprocess would save the interpreter's start on each call but sit in memory while idle;
one per call costs nothing until used, any language works, and a crash is one failed call. The
price is that an extension keeps no state except on disk. pi's extensions can also draw UI, register
providers and rewrite context; these cannot.

An extension tool asks before it runs in `ask` mode, and in `auto` unless its manifest says
`"safe": true`. A `tool_call` hook that fails blocks the call. Extensions are only read from your
home directory: a repository cannot install one. Hooks and commands run as you, ungated.

## MCP

`~/.blood-lite/mcp.json` lists servers, over stdio or HTTP:

```json
{"mcpServers": {
  "files": {"command": "npx", "args": ["-y", "some-mcp-server"], "env": {"KEY": "..."}},
  "search": {"url": "https://example.com/mcp", "headers": {"Authorization": "Bearer ..."}, "allow": true}}}
```

The model gets **one** tool, `mcp`, with `list`, `describe` and `call`, so a server's schemas cost
nothing until asked for: two configured servers add 136 tokens to a request. A server is started,
asked and stopped for each operation. There is nothing running while idle, but a server that keeps
state between calls (a browser, say) loses it. A call asks like an extension tool does; `"allow":
true` lets `auto` run it. HTTP goes through `curl`, with headers on its stdin and not its command
line. No OAuth, resources or prompts. Try it with [`examples/mcp/echo_server.py`](examples/mcp/echo_server.py).

## The screen

In a terminal, `blood-lite` opens a full-screen interface built on Blood's `pkg/tui`; `-p`,
`--plain` and a redirected stdin or stdout don't use it. [A text capture of a session](docs/tui-session.md).

- Transcript: prompts, replies with headings, lists, bold, inline code and code blocks, tool calls
  with their output folded to 5 lines (`bash` shows the end, others the start), reasoning dimmed
  when the server sends `reasoning_content`, and trimming, compaction and denial notices.
- A multi-line input box, a state line with a spinner, and a status line with model, mode, context
  used and session id.

| Key | |
|---|---|
| Enter / Shift+Enter or Alt+Enter | send / new line |
| Arrows | move in the text; Up on the first line and Down on the last recall prompts |
| PgUp, PgDn | scroll |
| Ctrl+O | show or fold all tool output |
| Alt+Up, Alt+Down / Ctrl+T | choose a tool call / unfold that one |
| Tab | complete a slash command, or a file after `@` |
| Ctrl+V | attach the clipboard's image (also `/paste`) |
| Shift+Tab | next thinking level |
| `y`, `n`, `a` | answer a permission prompt |
| Esc | interrupt the turn, or leave a list |
| Ctrl+C | interrupt, or clear the input; twice within 2 s quits |
| Ctrl+D (empty input) | quit |

| Command | |
|---|---|
| `/help` | keys and commands |
| `/model [NAME]` | pick or name a model |
| `/permissions [ask\|auto\|yolo]` | show the mode and grants, or change the mode |
| `/compact`, `/clear` | summarise the older history; start a new session |
| `/resume [ID]` | pick a session, or continue one by id |
| `/tree` | go back to before an earlier prompt in this session; both branches stay |
| `/fork [files [NAME]]`, `/clone` | a new session from before a prompt, or a copy |
| `/export [FILE]` | HTML, or Markdown for `.md`; an existing file is not overwritten |
| `/image PATH`, `/paste` | attach a file, or the clipboard's image, to the next prompt |
| `/thinking [LEVEL]`, `/theme NAME` | thinking level; colours |
| `/skills` | list or change the skills offered |
| `/expand`, `/quit` | |

`--plain` takes `/model NAME`, templates, skills and image paths, but not the other commands. The
screen stays on the main thread and a worker task talks to the model, with cancel by request id.
`chat.blood` holds what is shown and takes the keys, and is tested with `tui.TestApp`; `tui.blood`
owns the terminal and supplies `Stdio`, `Approver`, `Interrupt` and `Observer` layers, so the agent
loop is the same in all three modes.

## Compared with pi

pi 1.2.0, from its documentation.

| Feature | Blood Lite | Notes |
|---|---|---|
| `read` (images too), `write`, `edit`, `bash` | have | pi also has optional `grep`, `find`, `ls` |
| Parallel `bash` calls | have | up to 16; the gate can hold one back (see Permissions) |
| Permission gate, secret guard | have | pi has project trust, no per-call gate |
| OpenAI-compatible providers, `/model`, per-model window | partial | no Anthropic or Google APIs, no `modelOverrides`, `!command` keys or Ctrl+P cycling |
| Subscriptions and `/login` | partial | Claude through `claude -p` only |
| Thinking levels | have | no per-level token budgets |
| Skills | partial | no `/reload`; asks again when a trusted project skill changes; adds selection and names-only mode |
| Prompt templates | have | no `/reload` |
| Sessions, resume, `/tree`, `/fork`, `/clone` | partial | no search, rename or delete in the picker; no branch summaries |
| `/export` | partial | HTML and Markdown; no JSONL, `/share` or `/import` |
| Images | partial | paths, clipboard (macOS) and resizing; no inline display |
| Compaction | partial | `/compact` takes no instructions |
| Context files | have | |
| Markdown in the transcript | partial | no tables, links, italics or syntax colouring |
| Folded tool output, per call | have | |
| `@` file completion | have | |
| Message queueing | have | one message a step; follow-ups by RPC only |
| `--mode json`, RPC | partial | main commands; see above |
| SDK | missing | pi's is TypeScript; RPC is the way in |
| Themes | partial | four colours, not pi's full token set |
| Extensions | partial | tools, commands, hooks; no UI, providers or context rewriting |
| MCP | have | stdio and HTTP tools; no OAuth, resources or prompts (pi needs an extension for MCP) |
| Packages, keybinding settings | missing | |

## Permissions

| Mode | `bash` | writes inside | reads inside | reads outside | writes outside |
|---|---|---|---|---|---|
| `ask` | asks | asks | allowed | asks | denied |
| `auto` | read-only commands run, the rest ask | allowed | allowed | asks | denied |
| `yolo` | allowed | allowed | allowed | allowed | allowed |

"Inside" is the working directory. At a prompt, `y` allows once, `n` denies, and `a` remembers the
command prefix or the path for the session, `--resume` included, in the same directory. An `a` on a read grants reading only. Where
nothing can be asked (`-p`, or stdin is not a terminal), anything that would ask is denied, and the
model is told why. The exit status is still 0.

**Secrets** ask for both reading and writing, even inside the directory: `.env*`, `*.pem`, `*.key`,
`id_*`, `.netrc`, anything under `.ssh`, `.aws` or a keychain, names containing `token` or `key`
under `.config`, and pi's and Blood Lite's `models.json` and `mcp.json`. A directory grant does not cover them; `--allow-path` must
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
- Paths are resolved through `..` and symlinks before judging. `.git` and `.blood-lite` ask in `auto`.
- `--allow-path DIR` (repeatable) permits reading and writing under another directory.
- Calls that run together are all asked about first, one prompt at a time. The gate allows a command
  that reads (below) for what its paths are when it looks, so outside `yolo` such a command never
  runs beside one that may write: `ln -s .env x` and `cat x` in one reply run one after the other,
  and `cat x` is judged after the link exists.
- Every decision is written to the session JSONL.

**Grant files.** `~/.blood-lite/permissions.json` is yours and applies as it is:
`{"allow_bash": ["blood test"], "allow_paths": ["../shared"]}`. A project's
`.blood-lite/permissions.json` arrives with the repository, so it grants nothing until you have
seen it and said yes. The approval is stored in `~/.blood-lite/trusted.json` with a hash of the
content, so a changed file asks again. `-p` ignores an unapproved one with a warning.

What the gate does not cover:

- An allowed command can do anything your account can. Programs other than the readers above are
  not checked for what they open.
- `git diff` and `git log -p` can print tracked secrets, or files of a repository above the
  directory.
- Secrets are recognised by name only. One in `config.yaml` is read like any file.
- `auto` started in `$HOME` allows writes to all of it.
- Claude Code turns follow Claude Code's rules, with the limits listed above.
- Extensions, hooks and MCP servers are programs you installed; what they do is not checked.

## Sandbox

The permission gate decides what may be asked for. The sandbox decides what a call can do once it
runs. It is off unless you turn it on, macOS only, and applies to child agents as to the parent.

```
blood-lite --sandbox on        # this run
```

```json
{"sandbox": true}
{"sandbox": {"network": [3000, 5432], "read": ["~/.cargo"], "write": ["~/.cache/build"]}}
```

The second form goes in `~/.blood-lite/settings.json`. `--sandbox on|off` overrides `on` for one run.

| | with the sandbox on |
|---|---|
| reading | the project, the system (`/usr`, `/bin`, `/System`, `/Library`, `/opt`, `/Applications`, parts of `/private`), your skills' folders, and `read` |
| writing | the project, a scratch `TMPDIR` and `HOME`, and `write` |
| secrets | the names listed under [Permissions](#permissions) are neither read nor written, in the project too; nor are the system keychains |
| git and Blood Lite | no writing `.blood-lite`. In `.git`, only what git needs to do its work; see [git](#git-inside-the-sandbox) |
| network | none. `"network": [PORT, ...]` allows those ports on this machine; `"network": "all"` allows everything, this machine and the LAN included |
| environment | `PATH`, `LANG`, `LC_ALL`, `LC_CTYPE`, `TERM`, `USER`, `LOGNAME`, `SHELL`, and the names in `env`. Blood Lite's own API key variables never |
| processes | under `sandbox-exec`, whatever a command leaves running is killed when it ends, including when Blood Lite is interrupted or killed |
| extension and MCP tools | refused, unless named in `tools`; those that are run outside the sandbox |

A project's settings can turn the sandbox on and set `"network": "off"`. They cannot turn it off or
widen it. If the sandbox cannot start (the working directory holds your home folder, `sandbox-exec`
is missing or refuses, Blood Lite is already inside another sandbox), the call is refused. It is
never run without. The gate asks what it asked before; yolo mode skips the questions, not the sandbox. The model client
runs outside.

**`read`, `write` and `edit`** run inside Blood Lite, not under the kernel's sandbox. They check the
resolved path against the same rules before touching the file. That is one check in this program
rather than one in the kernel: a process that swaps a directory for a link between the check and
the use would get past it, and none should be running then. Blood Lite's own reading of context
files and project skills leaves alone a link that leads where the sandbox does not.

### git inside the sandbox

git outside runs what a repository's files tell it to, so a command that can write the right file
has left the sandbox. Inside a `.git` folder a command may write objects, refs, logs, the index,
`HEAD` and the files of a merge, rebase or stash, and nothing else: not `config`, `config.worktree`,
`hooks`, `commondir`, `modules` or `worktrees`, and not a link. Outside `.git/HEAD`, no file called
`HEAD`, in any case of letters, can be made, moved or linked into place, because a folder with one is
a repository to git. Folders cannot be cloned (`clonefile`), which would carry those names along.
`read`, `write` and `edit` write nothing under `.git` at all.

`add`, `commit`, `branch`, `checkout`, `stash`, `merge`, `rebase` and `tag` work. In a linked
worktree they work too: the repository is found once, at start, from the `.git` file, and believed
only if the repository points back to this folder. A command there can read the repository, which is
all its history, and can move or delete any branch, the main checkout's included, and the shared
stash and objects. It cannot read or write the main checkout's files, index or `HEAD`, or the
repository's configuration and hooks. The `name` and `email` of `[user]` in your `~/.gitconfig` are
put in the sandbox's `HOME`, so commits are yours; the model can read them.

What does not work: `git init`, `clone`, `submodule` and `worktree add`, in `$TMPDIR` too; anything
that writes configuration (`remote add`, `push -u`, tracking a new branch); signing a commit.

### What it is made of

`/usr/bin/sandbox-exec`. Apple has marked it and the profile language deprecated: it works and ships
with macOS, and the kernel mechanism under it is what Apple confines its own programs with, but it is undocumented and a release could
change or remove it. If that happens, calls are refused until you turn the sandbox off or give it a
runner.

It was chosen over a VM per command on cost. Through Blood Lite, with the replay model, a sandboxed
`true` took 16.7 ms against 8.8 ms without, and ten at once 42 ms against 16; booting a VM costs
hundreds of milliseconds. Writes also land in the project with nothing to copy back. Start-up, idle
memory and request size do not change. A VM is a much stronger wall. To use one, or a container, or anything
else, name a runner:

```json
{"sandbox": {"runner": ["/path/to/runner", "--its-flag"]}}
```

Each command runs as `runner... COMMAND`, the last argument a shell command line. It gets the
project as its working directory, the bare environment above plus `BLOOD_LITE_PROJECT` and
`BLOOD_LITE_NETWORK` (`off`, `all` or a port list), and must exit 125 if it cannot confine the
command. Everything else is the runner's job: confining, writing changes back to the project, and
clearing up its processes. `read`, `write` and `edit` still act on the files here.

[pi](https://pi.dev)'s sandbox is an example extension that wraps `bash` and not its file tools, and
runs the command unsandboxed if the sandbox does not initialize. Hermes runs on the host unless
given a container, remote or cloud terminal.

### What it does not stop

- Anything written in the project. A `Makefile`, `package.json` script or editor task it changed
  runs with your rights when you next run it. So do hooks, filters and other programs your git
  configuration already takes from the work tree (husky, `core.hooksPath`). Read the diff.
- **A half-done rebase.** A command can stop a rebase with `exec` lines still to run.
  `git status` shows the rebase and runs nothing; `git rebase --continue` runs them. If you did not
  start a rebase, `git rebase --abort`.
- A repository already in the project that is not called `.git` (a bare one kept as test data): its
  `config` is an ordinary file.
- Sending what it can read. With `"network": "all"`, everything it can read can leave. Seatbelt
  filters ports, not host names, so there is no host list.
- Secrets whose names do not look like secrets, anywhere it can read.
- Ports you allow: whatever listens there is reachable, and can do what it does.
- A hard link to an outside file that was in the project beforehand.
- Using up CPU, memory or disk.
- A flaw in Seatbelt or the kernel.
- Extensions' `before_tool` and `after_tool` hooks, which are your own programs and run outside.
- If Blood Lite is killed in the instant between starting a command and starting the process that
  clears up after it, the command's processes survive, still sandboxed.

Things that stop working inside: anything under your home that is not listed in `read` (toolchains
and git's configuration beyond your name), git when started below the repository's top folder, `/tmp`
(use `$TMPDIR`), making any file called `head`, removing a folder that has a repository in it,
`cp -c` and other clones, and the Claude Code provider, which is refused because its tools are not
ours.

`python3 -I bench/escape.py ./blood-lite` attacks a built binary.

## Context files

At startup the agent reads `AGENTS.md` (or `CLAUDE.md` where there is none) in the working directory
and each parent up to the git root, and `~/.blood-lite/AGENTS.md`. They go into the system prompt
with their paths, global first and nearest last. The cap is 32 KB (less for a small window); the
nearest files get the room first, and truncation is stated in the prompt. Outside a repository only
the working directory is searched.

What comes with a project is judged by where it leads. Its `AGENTS.md`, `CLAUDE.md`, prompts and
`permissions.json` may be links inside the project. One that leads out of it, or to a file that looks
like a secret, is left out, and a line says so. Skills are asked about [instead](#skills-and-prompt-templates). `~/.blood-lite/AGENTS.md` is yours and may lead anywhere.

## Context trimming

Usage comes from the API's token counts, or an estimate from bytes if there are none. Past 75% of
the window, until it is under 50%:

1. Tool results older than the last 3 model turns are replaced by a stub: what was cut, the first
   line and the last two, and an instruction to rerun the tool rather than guess.
2. If that is not enough, the model summarises the older history into one message, which replaces
   those turns. The latest user request is carried over word for word.

A tool call is never separated from its result. Both steps are reported on stderr and written to the
session, so `--resume` restores the trimmed history. If the summary request fails, the history is
left as it was. Some local servers report very large windows, so set
`BLOOD_LITE_CONTEXT_WINDOW` if the model's real one is smaller.

## Prompt cache

A model server that caches prompts reuses the longest unchanged start of a request, so:

- Each request is the previous one with messages added, byte for byte, across `--resume` too
  (tested). The system prompt holds no clock, and the tool list keeps one order: the four built in,
  extensions by folder name, then `mcp`. Switching model or changing `/skills` starts afresh.
- Trimming rewrites history, so it runs rarely and cuts deep: at three quarters of the window,
  down to half.
- The token line shows what the server says it cached: `tokens 2287 prompt (1813 cached)` for a
  two-request task on a local model.
- What is always sent has a budget test: system prompt ≤ 700 bytes, the four tools ≤ 1,600.

## Architecture

```
main.blood       args, env, REPL, one-shot, session commands; wires the layers
  ├ providers.blood  models.json, model lists, names   resources.blood: skills, templates
  ├ export.blood     Markdown and HTML                 markdown.blood, images.blood
  ├ tui.blood        the terminal and its layers   (chat.blood: what is shown, pure)
  ├ rpc_serve.blood  RPC mode   (rpc.blood: its services, events.blood: JSON events)
  ├ theme.blood, settings.blood, files.blood
  ├ project.blood    AGENTS.md discovery
  └ agent.blood      the loop: model -> tool calls -> results -> model
      ├ claude.blood     a turn through `claude -p`
      ├ context.blood    trimming and compaction
      ├ extensions.blood   hooks and extension tools   (mcp.blood: MCP servers)
      ├ permissions.blood  the gate   (access.blood: secrets and reads, trust.blood: project files)
      ├ Model          model.blood   HTTP + retry + Ctrl+C race    (stream.blood: SSE -> Reply, pure)
      ├ Interrupt      interrupt.blood   "was Ctrl+C pressed?"
      ├ tools.blood    read/write/edit on std.sys.Fs, bash on std.sys.Process
      ├ batch.blood    which bash calls run together   (status.blood: what the terminal is told)
      └ session.blood  JSONL tree: append, branch, load, repair   (message.blood: the wire form)
```

`Model` and `Interrupt` are Blood services, so tests script the model and press Ctrl+C at a chosen
moment, and `std.sys.MemFs` stands in for the disk. The `bash` tests run real processes.

Choices worth knowing:

- `read` returns at most 2,000 lines or 50 KB. `bash` keeps the first 8 KB and last 22 KB of each
  stream, in bounded memory.
- `bash` runs in its own process group, stdin closed, 120 s default timeout. The group is killed
  when the command ends, so `server &` does not outlive the call.
- A request that fails for a passing reason (connection refused, a rate limit, a server error, a
  reply cut off partway) is sent again after 2, 5 and 15 s, or later if `Retry-After` says so, up to
  60 s. It says so each time, and Esc stops it. Half a reply is dropped, and its tool calls never
  run. A refused request, a bad key or a spent quota is not retried.
- Neighbouring `bash` calls in one reply run at once, 16 at most, and results return in call order.
  Ctrl+C kills every process group. `write`, `edit`, `read` and MCP or extension tools are barriers,
  and with a `tool_call` or `tool_result` hook everything is serial.
- **Two commands on the same files race**, as with `&` in a shell; there are no locks. The model has
  seen neither result when it asks for both, the tool's description tells it they run at once, and
  guessing from command text which ones collide would fail silently. pi does the same. The one
  exception is the permission gate's, under Permissions.
- A reply made only of `read` calls runs them four at a time, after each has passed the gate in
  turn. On local files this buys little:
  ten reads took 1.80 ms against 2.01 ms serially at 2 KB each, and 3.13 against 3.46 ms at 50 KB
  (`bench/reads.py`, median of 30). It matters only where a read is slow.
- Every tool call gets a result, even after Ctrl+C, and `--resume` fills in any that a killed
  process left unanswered, because the API rejects a history with open calls.
- A reply cut off by the token limit never runs its half-written tool calls.

## Verified

`blood test`: 195 passed. The model is scripted and `claude` is a shell script in the tests. Live,
this pass:

- A local model: the example extension's tool and command; MCP over stdio and HTTP with the example
  server.
- A reasoning model (`Qwen4-35B`) with `--thinking off` and `high`.
- A 4000x3000 PNG, sent as 2000x1500 and described correctly.
- `--mode json`, and an RPC client that answered an approval, aborted mid-stream and exited.
- `claude -p` (`haiku`): the Read tool was refused `.env` even in `yolo`, a write was refused in
  `ask`, and, as warned above, `python3` under Bash read the `.env`.

Not run live: pasting from the real clipboard (only a stand-in `osascript`), themes on a real
terminal (rendering is tested, colours were not looked at), `opus` and `sonnet`, and a second
configured HTTP provider. Earlier passes drove the screen by hand
([transcript](docs/transcript.md), [screen capture](docs/tui-session.md)).

## Numbers

An Apple M4 Max Mac Studio (macOS), 2026-12-25. `bench/measure.py` produces the runtime rows.

**Each feature**, built from its commit and measured in one series. Other jobs kept the 5-minute
load near 6, so read build times as rough. Idle and peak RSS are for `--plain` with 69 skills and a
real task.

| | binary | idle / peak RSS | tokens per request, 0 / 69 skills | cold build |
|---|---|---|---|---|
| before this pass | 3.42 MB | 5.0 / 6.0 MB | 839 / **6,831** | 5.8 s |
| skill limits | 3.46 | 4.6 / 5.3 | 840 / **1,118** | 4.3 |
| thinking levels | 3.47 | 4.6 / 5.6 | 842 / 1,120 | 6.8 |
| `@`, clipboard, resize | 3.49 | 4.6 / 5.4 | 843 / 1,121 | 4.6 |
| JSON and RPC | 3.64 | 4.6 / 5.4 | 842 / 1,120 | 7.1 |
| themes | 3.65 | 4.7 / 5.8 | 842 / 1,120 | 4.8 |
| extensions | 3.75 | 4.7 / 5.7 | 841 / 1,119 | 4.6 |
| MCP | 3.89 | 4.7 / 5.8 | 840 / 1,118 | 5.5 |
| Claude gate | **3.89** | **4.7 / 5.8** | **840 / 1,118** | 4.4 |

Since that table, the survey's five (replay server, parallel reads, prompt cache, worktrees,
resident mode) and the rename took the binary to **4.03 MB**; tokens per request are still 840 and
1,118, idle RSS 4.1 and 4.8 MB (`--plain`). Alternating with the Claude-gate build, 60 starts each:
6.2 then 6.4 ms plain, 16.0 then 15.4 ms screen.

Configured extras add to a request only when you have them: the example extension 61 tokens, two
MCP servers 136.

**Start-up**, before and after the whole pass, the two binaries alternating, median of 60:

| time to prompt | before | after |
|---|---|---|
| `--plain`, 0 skills | 8.0 ms | **7.8 ms** |
| screen, 0 skills | 16.6 ms | **16.5 ms** |
| `--plain`, 69 skills | 13.1 ms | **10.1 ms** |
| screen, 69 skills | 17.7 ms | **16.1 ms** |

Idle RSS is 4.0 MB (`--plain`) and 5.0 MB (screen) with no skills, 4.7 and 5.6 MB with 69. A
rebuild with nothing changed takes 0.07 s, and with one function body edited 1.7 s (under load).
The `.blood` store has grown to 900 MB.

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
- **`View.span` does not strip control characters** as `text_untrusted` does, so model text is
  cleaned before it goes into a styled line.
- **`pkg/tui`:** a column that overflows squashes its lines rather than scrolling, and `Scroll` does
  not clamp a large offset, so the transcript wraps and slices its own lines.

## Next

1. **Screen:** mouse scrolling, search in the pickers. Scrolled-up text moves while a reply streams.
2. **A VM behind the sandbox runner**, for work that should not share a kernel.
3. **Line editing** in `--plain`: pasted newlines send separate prompts there.
4. `grep`/`glob` tools if the model keeps shelling out for them.

## Licence

MIT, see [LICENSE](LICENSE). The design follows [pi](https://pi.dev); no pi code is included.
