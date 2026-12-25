# Harness survey for Blood Lite

Researched 2026-12-25. "Claim" means the project says so and it was not checked here. "Measured"
means run on an Apple M4 Max Mac Studio (macOS 27.3, git 2.54), with all scratch work in `/tmp` and
removed afterwards. Star counts and release sizes are from the GitHub, npm and PyPI APIs that day.

## Short version

1. **Blood Lite cannot claim to be the smallest or the fastest to start.** NullClaw claims a 678 KB
   binary, about 1 MB RSS and under 2 ms start. Bloodborne, a Blood port of pi, measured 0.6 ms
   `--version`. Boast about something users feel: overhead per turn, tokens per request, many agents
   at once, and instant forks.
2. **No Blood-written worktree manager turned up.** The tool people usually mean is most likely
   [anomalyco/rift](https://github.com/anomalyco/rift) (Anomaly's copy-on-write tool, written in
   Rust) or the "zero-cost worktrees" line in Blood's announcement.
3. Top five to build: a replay server and `--json` events (the proof), parallel read-only tools,
   prompt-cache discipline, `--worktree` copy-on-write forks, and a resident mode with scheduling.

---

## Part A: fast worktrees

### What exists in or near Blood

| Project | Language | What it does | Speed claim | Maturity | Licence |
|---|---|---|---|---|---|
| [anomalyco/rift](https://github.com/anomalyco/rift) | Rust | Copy-on-write workspaces (APFS `clonefile`, btrfs snapshots, reflinks). OpenCode plugin, JS API, hooks | "Instant"; no figure in the README, ships a `cargo bench` | v0.0.13, "early software", 1.4k stars, last push 2026-11-14 | MIT in `Cargo.toml` and README; GitHub detects no licence file |
| [lukeed/lane](https://github.com/lukeed/lane) | Rust | `git worktree` plus reflinked ignored files, plus code-anchored notes | none | v0.2.0, 203 stars | MIT |
| [anomalyco/opencode-plugin-lane](https://github.com/anomalyco/opencode-plugin-lane) | TypeScript | lane as OpenCode's worktree strategy | none | small, tested with a beta | MIT |
| Blood's announcement | n/a | [Reported wording](https://note.com/noptium/n/ne56c3a66f038?hl=en) of Kit Langton's 2026-11-07 post: "zero-cost worktrees, semantic merging, sqlite-stored content-addressable code" | none published | a language-design claim, not a tool | n/a |
| [207studio-oss/vein](https://github.com/207studio-oss/vein) | Shell repo around a Blood tool | Build cache shared across Blood worktrees, so a new worktree's build replays | claim: 19.9 s to 22 ms on a cache hit; 10% slower on a miss | v0.1.0, one day old, 0 stars, targets Blood 0.0.19 | MIT |
| [maria-rcks/bit](https://github.com/maria-rcks/bit) | Blood | `git` clone; faster `status`, `add`, `grep`. Not a worktree manager | claim: `status` on 41k files 32 ms against 70 ms | two days old, **Linux only**, a known data-loss fault in `gc` | GPL-2.0 |
| [`pkg/git`](https://github.com/anomalyco/blood/tree/main/pkg/git) in Blood | Blood | Read-only git library that understands linked worktrees. Cannot create them | none | in tree | Blood's |

Blood itself does **not** deliver cheap worktrees today. Each checkout has its own `.blood` store:
[#4090](https://github.com/anomalyco/blood/issues/4090) reports 52 GB after two days of agent
worktrees, and [#2440](https://github.com/anomalyco/blood/issues/2440) proposes copying the main
checkout's cache (63 s first build to 23 s, the reporter's numbers). Both are open. This matters
for Blood Lite's own development: its store was 670 MB.

Searched: GitHub repo search and topics, the anomalyco organisation, the Blood repo (clone, issues,
discussions), `blood-lang.org/llms.txt`, awesome-blood lists and the web. GitHub code search by
language failed for Blood, and X was only reachable through search results, so a small unlisted
tool could have been missed.

Popular non-Blood managers ([worktrunk](https://github.com/max-sixty/worktrunk) 13k stars,
[treehouse](https://github.com/kunchenguid/treehouse),
[git-cow](https://github.com/onnimonni/git-cow), [cowwt](https://github.com/congwa/cowwt)) either
wrap `git worktree` or use the same clone calls.

### Measured

Repo: a clone of anomalyco/blood (7,484 tracked files) plus 20,000 ignored 2 KB files standing in
for `node_modules`. Five interleaved rounds, medians. 1-minute load was 5 to 7 (5-minute under 5),
so treat differences under about 20% as noise.

| Method | Create | First `git status` | Brings ignored caches |
|---|---:|---:|---|
| `git worktree add` | 802-901 ms | 520-574 ms | no |
| same, `-c checkout.workers=0` | 599 ms | 881 ms | no |
| `git worktree add` + sparse checkout of 2 directories | 49 ms | 24 ms | no |
| `cp -c -R` whole repo (one clone per file) | 2,783 ms | 1,819 ms | yes |
| `clonefile(2)` once on the repo directory | 187 ms | 1,942 ms | yes |
| `rift create --copy-all` (v0.0.13) | 190 ms | 1,878 ms | yes |
| `lane new` (v0.2.0) | 1,265 ms | 282 ms | yes |
| `worktree add --no-checkout`, `clonefile` each top entry, copy index | 211-228 ms | 1,676 ms | yes |
| **same, `status` with `core.checkStat=minimal core.trustctime=false`** | **228 ms** | **80 ms** | **yes** |

What this shows:

- Creation time alone misleads. A cloned tree has new inodes, so git rehashes everything on the
  first `status`, and that costs more than the clone saved. rift's detached copy pays it too.
- The last row is the best full checkout: about 0.3 s until usable against about 1.4 s for plain
  `git worktree add`, with caches included. It is a real linked worktree.
- Its cost: relaxed stat checking compares only size and whole-second mtime, so a same-size edit
  that restores the mtime would be missed. The setting has to apply to later `git` calls in that
  worktree too, or the first ordinary `status` pays the rehash.
- Apple's `clonefile(2)` man page strongly discourages cloning directory hierarchies and points to
  `copyfile(3)`. It works, as rift shows, but test symlinks, permissions and a busy source.
- Clones share blocks until written; disk use was not measured. ext4 has no reflinks, so on a
  Raspberry Pi the fallback is sparse or partial checkout.

Not measured: `jj workspace add` (jj is not installed; it shares one store but still writes a
working copy) and `git clone --filter=blob:none` (saves download and history, not checkout time).

### Using this

- **Orca.** `orca worktree create` has no strategy option. Today: a repo setup hook that runs
  `cp -c -R` on `node_modules` or `target` from the main checkout, or rift/lane for agents that
  manage their own trees. A native Orca option would be the clone recipe in the last row.
- **Blood Lite.** `--worktree NAME` and a `/fork` that forks files as well as conversation: on
  APFS call `clonefile` through FFI (Blood's `std.sys.Fs.copy_file` already uses `fclonefileat`
  per file), reflink on btrfs/XFS, sparse checkout elsewhere. Clone the `.blood` store in the same
  step for Blood projects. Do not shell out to `cp -c -R`; it was the slowest method tried.

---

## Part B: the field

### Coding agents

| Harness | Runtime | Size (arm64) | Stand-outs | Praise / complaints |
|---|---|---|---|---|
| [Claude Code](https://code.claude.com/docs/en/sub-agents.md) | TypeScript in a native bundle | 149 MB download, 324 MB unpacked | Subagents and conversation forks, [tool search](https://code.claude.com/docs/en/mcp.md) by default, cache statistics in `/usage`, [OS sandbox](https://code.claude.com/docs/en/sandboxing.md), [channels](https://code.claude.com/docs/en/channels.md) (Telegram, Discord, iMessage, preview), [cloud schedules](https://code.claude.com/docs/en/routines.md) | Praised for delegation. Many memory-leak reports, tens of GB (e.g. issues [#22188](https://claudeissues.com/issue/22188-memory-leak-claude-code-process-grows-to-93-gb-heap-allocation), [#48111](https://claudeissues.com/issue/48111-bug-there-is-a-huge-memory-leak-in-claude-code), third-party mirror; current status unchecked) |
| [Codex CLI](https://github.com/openai/codex) | Rust | 116 MB `.tar.gz`, 83 MB `.zst` (CLI alone, 0.180.0) | OS sandbox on by default, memories, exec protocol others reuse | Strength is the sandbox. Desktop and IDE memory reports ([#19381](https://github.com/openai/codex/issues/19381)) |
| [opencode](https://github.com/anomalyco/opencode) | Repo now mostly Rust; the installed CLI is a bundled binary | 108 MB zip (2.6.7); 174 MB unpacked (npm 1.19.6) | Client/server split, many providers, plugins, worktree strategies | Very popular (236k stars). Long [memory megathread](https://github.com/anomalyco/opencode/issues/20695) |
| [pi](https://github.com/earendil-works/pi) | TypeScript on Node or a bundle | 46 MB download; npm package 24.5 MB plus 23 deps | Four tools, tree sessions, extensions, SDK and RPC; deliberately no sub-agents or plan mode | Praised for small prompt and hackability; you build missing features yourself. No sandbox |
| [Bloodborne](https://github.com/sxnzs/bloodborne) | **Blood** | 4 MB download, about 9 MB binary | pi port with sub-agents, `serve` + web UI, RPC, a "Hunt Mode" VM batching tool calls; shells out to `curl` for TLS | 8 stars, very new. Claim: `--version` 0.61 ms against pi's 122 ms (Linux, [method](https://github.com/sxnzs/bloodborne/blob/v0.2.0/artifacts/verify/native-blood-benchmark.md)) |
| [Aider](https://aider.chat/docs/repomap.html) | Python | 108 direct deps | Tree-sitter repository map, commit per change | Praised for cost control. Last release 2025-08, last push 2026-05 |
| [Goose](https://github.com/aaif-goose/goose) | Rust | 49-55 MB download | ACP server, embeddable `oi-kit`, custom distributions, MCP extensions | General-purpose and reusable; broad surface |
| [Amp](https://ampcode.com/manual) | closed, npm wrapper | not measured | "Orbs": a cloud machine per thread, specialist sub-agents, shared threads | Praised for delegation; hosted and paid |
| [Cursor agent](https://cursor.com/docs/cli/overview) | closed | not measured | Cloud agents, IDE continuity | [Memory complaints](https://forum.cursor.com/t/cursor-on-macos-consuming-massive-memory-40gb-your-system-has-run-out-of-application-memory/150655) about the app |
| [Crush](https://github.com/charmbracelet/crush) | Go | 30 MB download | LSP context, hooks, MCP push channels | Praised for the TUI. FSL-1.1-MIT, not plain open source |
| [Open Interpreter](https://github.com/openinterpreter/openinterpreter) | now Rust, Codex-derived | 94 MB `.tar.gz` | Native sandboxing, open models, QA skill driving browsers and apps | Changed direction from the Python original |

### Personal and always-on agents

| Harness | Runtime | Size / memory | Stand-outs | Praise / complaints |
|---|---|---|---|---|
| [OpenClaw](https://github.com/openclaw/openclaw) | TypeScript | npm 348 MB, 74 deps; NullClaw claims over 1 GB RAM | One gateway, 25+ channels, [cron and heartbeat](https://docs.openclaw.ai/gateway/heartbeat) (every 30 min), [file memory](https://docs.openclaw.ai/concepts/memory) with daily notes and search, device apps | Loved for reach. [Idle token burn](https://www.notebookcheck.net/18-75-overnight-to-ask-Is-it-daytime-yet-The-absurd-economics-of-OpenClaw-s-token-use.1219925.0.html) from heartbeats (press reports), security surface |
| [Hermes Agent](https://github.com/NousResearch/hermes-agent) | Python | 10 MB wheel, 30 deps, plus Node for the TUI | Writes its own skills, [capped frozen memory](https://hermesagent.com/docs/user-guide/features/memory) to keep the prefix cache, session search, [code that calls tools over RPC](https://hermesagent.com/docs/user-guide/features/code-execution), [10 concurrent subagents](https://hermesagent.com/docs/user-guide/features/delegation), hibernating serverless backends, cron | Praised for learning over time; large and busy |
| [Letta Code](https://docs.letta.com/letta-code/memory) (from MemGPT) | TypeScript | npm 34 MB | Git-backed memory filesystem, background "dreaming", crons, Slack/Telegram/Discord | Best-developed memory model; leans on Letta's service |
| [NanoClaw](https://github.com/nanocoai/nanoclaw) | TypeScript | needs Node and Docker | A container per agent, small enough to read | Chosen as the auditable alternative to OpenClaw |
| [nanobot](https://github.com/HKUDS/nanobot) | Python | claim (NullClaw's table): over 100 MB | [Dream](https://github.com/HKUDS/nanobot/blob/main/docs/memory.md) consolidation versioned in git, 15+ chat apps | Readable |
| [ZeroClaw](https://github.com/zeroclaw-labs/zeroclaw) | Rust | 32-36 MB download; claim under 5 MB RAM | 30+ channels, Landlock/Seatbelt, signed tool receipts, SOPs triggered by MQTT or cron | Fast-moving; download far above the old "8.8 MB" claim |
| [PicoClaw](https://github.com/sipeed/picoclaw) | Go | 20 MB download; claim under 10 MB RAM, now says 10-20 MB | $10 boards, RISC-V to Android | Footprint drifting up with features |
| [NullClaw](https://github.com/nullclaw/nullclaw) | Zig | **4 MB release asset**; claims 678 KB build, ~1 MB RAM, <2 ms | 50+ providers, 19 channels, sandboxes, cron, subagents | The footprint bar. Numbers are its own |
| [Manus](https://manus.im/blog/Context-Engineering-for-AI-Agents-Lessons-from-Building-Manus) | hosted | n/a | Their lessons: protect the KV cache, append-only context, mask tools instead of removing them, files as memory, keep errors in context | Closed product; the write-up is the useful part |
| [browser-use](https://github.com/browser-use/browser-use) | Python | 0.3 MB wheel plus Chrome | Model + persistent Python REPL + raw CDP, nothing else | Strong results; needs a real browser |

### Frameworks and runtimes

| Framework | Runtime | Install | Idea worth noting |
|---|---|---|---|
| [Claude Agent SDK](https://github.com/anthropics/claude-agent-sdk-python) | Python/TS over the CLI | 145 MB wheel (bundles Claude Code) | In-process tools and hooks |
| [OpenAI Agents SDK](https://github.com/openai/openai-agents-python) | Python | 1.4 MB, 13 deps | Handoffs, guardrails, sandbox agents, built-in tracing |
| [LangGraph](https://github.com/langchain-ai/langgraph) | Python/TS | 0.3 MB, 6 deps (before LangChain) | Checkpointed, resumable execution |
| [Mastra](https://github.com/mastra-ai/mastra) | TypeScript | core 46 MB, 31 deps | Suspend/resume workflows, evals, studio |
| [smolagents](https://github.com/huggingface/smolagents) | Python | 0.2 MB, 6 deps | The action is code; loop in about 1,000 lines |
| [Pydantic AI](https://github.com/pydantic/pydantic-ai) | Python | 4 MB, 10 deps | Typed output, trajectory evals, durable execution |

Frameworks are libraries; their wheel sizes exclude dependencies and Python, so they do not compare
with a binary.

### Local spot check

`--version` only, 5 runs, middle result, load about 5. This is a floor for process start, not idle
memory and not time to first request. Codex is not installed here.

| | Wall | Peak RSS |
|---|---:|---:|
| Blood Lite (the binary in the repo; flag support not checked) | <10 ms | 2.4 MB |
| Claude Code | <10 ms (a version fast path) | 35 MB |
| opencode | 60 ms | 86 MB |
| pi | 140 ms | 118 MB |

---

## 1. Ideas to adopt, by impact against cost

★ marks where a small native binary gives an edge others would find hard to copy. Costs are
relative guesses.

| # | Idea | Impact | Cost | Notes for Blood Lite |
|---|---|---|---|---|
| 1 | **Replay server + `--json` events** | High | Low-medium | A scripted model server plus an event stream. It is the proof for every claim, and gives regression evals. `--json` is already on "Next" |
| 2 | **Run read-only tool calls in parallel** ★ | High | Low | `read`, and later `grep`/`glob`, as tasks. `bash` cannot be forked today (README), so it stays serial |
| 3 | **Prompt-cache discipline** | High | Low | The system prompt already has no clock in it. Add a test that each request is a byte-exact extension of the last, serialise tool schemas in fixed order, show cached tokens from `usage`, and trim in large rare batches rather than often |
| 4 | **Instant workspace fork** ★ | High | Medium | `--worktree`, and `/fork` that forks files too, using the recipe in Part A. About 0.3 s against 1.4 s here |
| 5 | **Keep the request small and publish it** | High | Done mostly | Skills as names cut 5,992 tokens to 278. Set a budget test for system prompt plus tools so it cannot creep |
| 6 | **OS sandbox for `bash`** | High | Medium | `sandbox-exec` on macOS, Landlock on Linux; no network and write-only-inside by default. It is the biggest gap against Codex, Claude Code and even ZeroClaw/NullClaw, and lets `auto` run tests |
| 7 | **Resident daemon** (`serve`) ★ | High | Medium-high | Unix socket, JSON-RPC or ACP. Keeps TLS connections, skill index and file list warm, so a new session costs no start-up. Also the base for 8 and 9 |
| 8 | **Schedules that are free when idle** ★ | Medium-high | Medium | One kqueue/epoll timer. Run a cheap shell precheck first and call the model only if it says so; fresh small context per run. This answers the heartbeat-cost complaint. `launchd`/cron plus `-p` is the zero-code version |
| 9 | **Many concurrent sub-agents** ★ | Medium-high | Medium-high | One `task` tool, no recursion at first. A waiting agent is mostly its history in memory, so thousands in one process is plausible; **measure before claiming it**. Model rate limits, not the harness, will usually be the ceiling |
| 10 | **Memory as two capped files plus session search** | Medium | Low | Frozen at session start (Hermes), grep over the JSONL. No vector database |
| 11 | **Linux arm64 and Android builds** ★ | Medium | Low-medium | Blood [supports both](https://github.com/anomalyco/blood/blob/main/docs/targets.md) (linux-arm64 is QEMU-smoked only; Android is cross-compile; no 32-bit Pi). A measured run on a Pi Zero 2 W is a good boast |
| 12 | **Tool scripts in one turn** | Medium | High | Hermes RPC and Bloodborne's VM save round trips. With `bash` already present, measure how often turns are wasted first |
| 13 | **One chat channel as an adapter** | Low-medium | Medium | A separate process speaking to the daemon; one channel, not twenty |
| 14 | **Tool search** | Low now | Low | Four tools do not need it. Only if MCP arrives, and then by deferring, never by rewriting the tool list mid-session |

## 2. Benchmark plan

### Contenders

pi, opencode, Claude Code, Codex, and Hermes Agent as the general harness. Add Bloodborne (same
language) and NullClaw (the footprint bar) to the footprint tables; leaving them out invites the
obvious reply.

### Two tracks, never mixed

**Track A, harness overhead, with a replay model.** A local server that returns fixed streamed
replies with fixed timing, so model noise is zero. It must speak Chat Completions (Blood Lite, pi,
opencode, Hermes), Responses (Codex) and Anthropic Messages (Claude Code), from one script. Check
each harness's current API support before building.

**Track B, real tasks, same model.** One gateway, one model, one reasoning setting and temperature.
Pick a model every contender can use through that gateway without a lossy translation; if Claude
Code or Codex cannot, run them in a separately labelled table with their own model rather than
calling it equal.

### Measurements

| Measure | How |
|---|---|
| Time to first request on the wire | timestamp at the replay server minus process spawn, cold and warm cache, 30 runs |
| Overhead per turn | reply sent to next request received, minus tool run time, for 1, 20 and 200 turns |
| Tool dispatch | same, with a no-op `read`; report the slope as history grows |
| Parallel tools | a reply with 10 reads and one with 10 `sleep 1` calls |
| Memory | peak and idle RSS of the **whole process tree**, sampled; `/usr/bin/time -l` alone misses children and daemons |
| Idle cost | CPU seconds and wakeups over 10 minutes idle (`powermetrics` needs root, so use `top -stats` or run elsewhere) |
| Tokens | request bytes and tokenised size on turn 1 and turn 20, and the share of each request that is an unchanged prefix |
| Concurrency | 1, 10, 100, 1,000 sessions against the replay server: RSS, throughput, failures. One process each, or the harness's own server mode, stated |
| Workspace fork | create to first clean `git status`, small and large repo |
| Install size | everything needed on a clean machine, runtime included, not only the download |
| Task quality (track B) | 20-30 fixed tasks with scripted pass checks, 5 repeats: pass rate, wall time, tokens, cost |

### Rules that keep it fair

- Pin versions and publish them, the script, raw results and configs.
- Two configurations: empty `HOME` (defaults) and a documented "lean" setup for every contender
  (skills, MCP, telemetry, update checks and context files off where each allows it).
- Same permission level, stated. Blood Lite without a sandbox is doing less work than Codex.
- Interleave contenders and rotate order; refuse to start above load 2 for publication numbers.
- Report medians with spread, on macOS arm64 and one Linux machine.
- Print the rows Blood Lite loses. Speed without pass rate is not a result.

The headline to aim for, if the numbers support it: "the same tasks passed, with X times less
memory, Y ms less overhead per turn and Z% fewer input tokens."

## 3. Things not to copy

- **Heartbeats that call the model to ask whether there is anything to do**, in a long-lived
  conversation. Precheck without tokens.
- **Twenty channels and fifty providers.** The claim-a-footprint projects grew: PicoClaw now says
  10-20 MB and ZeroClaw's download is 32 MB.
- **Self-written skills and unbounded memory** injected every turn: cost, drift and an injection
  path. Keep caps and a diff a person can read.
- **Changing the tool list or editing history mid-session**: it throws away the prefix cache.
- **Keeping whole tool output in memory** for the session. Blood Lite's bounded buffers are right.
- **A plugin runtime that needs a JavaScript or Python engine.** Extend with processes, MCP or ACP.
- **Relying on a permission prompt alone as a safety story.**
- **`--version` as the speed headline.** It skips what users wait for.
- **Unmeasured rival numbers.** The footprint table NullClaw publishes is its own, from February.
- **A new `git` or worktree engine.** Use clone calls and real git.

## Gaps in this research

- Feature and complaint rows come from READMEs, docs, issue trackers and some press or community
  posts; no rival was installed or exercised beyond `--version` on the three already present.
- Amp, Cursor and Manus are closed and were checked thinly.
- Sizes compare different things (compressed download, unpacked package, wheel without runtime);
  each is labelled, and the benchmark plan's install-size row is what would settle it.
- Blood Lite's own numbers are quoted from its README as it stood that day; it has changed since.
