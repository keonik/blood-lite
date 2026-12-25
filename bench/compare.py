#!/usr/bin/env python3
"""Blood Lite against other agents, all driven by the replay model: no model time, same turns.

    python3 -I bench/compare.py ./blood-lite --codex /path/to/codex [--only a,b] [--out results.json]

Every contender gets an empty HOME, a minimal environment (so no credentials or settings of yours
are seen), and every permission inside a throwaway directory. It runs their defaults; nothing is
tuned down. Needs pi, opencode and claude on PATH for those rows. Before each block it waits for a
5-minute load average under 6.
"""
import argparse
import json
import os
import pty
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import time

parser = argparse.ArgumentParser()
parser.add_argument("blood_lite")
parser.add_argument("--codex", default=shutil.which("codex"))
parser.add_argument("--only", default="")
parser.add_argument("--out", default="")
parser.add_argument("--blocks", default="startup,turns,parallel,idle,concurrent,held")
args = parser.parse_args()
here = os.path.dirname(os.path.abspath(__file__))
work = os.path.realpath(tempfile.mkdtemp(prefix="bl-cmp-", dir="/tmp"))


def wait_for_load():
    while os.getloadavg()[1] >= 6:
        time.sleep(20)


class Agent:
    def __init__(self, name, binary):
        self.name, self.binary = name, binary

    def home(self, home, url):
        """Writes the configuration that points it at `url`; returns extra environment."""
        return {}

    def project(self, project, url):
        pass

    def read(self, path):
        return {"name": "read", "arguments": {"path": path}}

    def shell(self, command):
        return {"name": "bash", "arguments": {"command": command}}


class BloodLite(Agent):
    def home(self, home, url):
        return {"BLOOD_LITE_BASE_URL": url + "/v1", "BLOOD_LITE_MODEL": "replay"}

    def once(self, prompt):
        return [self.binary, "-p", prompt, "--permissions", "yolo", "--max-turns", "100"]

    def screen(self):
        return [self.binary]


class Pi(Agent):
    def home(self, home, url):
        os.makedirs(f"{home}/.pi/agent", exist_ok=True)
        with open(f"{home}/.pi/agent/models.json", "w") as f:
            json.dump({"providers": {"replay": {"baseUrl": url + "/v1", "api": "openai-completions", "apiKey": "x",
                                                "models": [{"id": "replay"}]}}}, f)
        return {}

    def once(self, prompt):
        return [self.binary, "-p", prompt, "--provider", "replay", "--model", "replay"]

    def screen(self):
        return [self.binary, "--provider", "replay", "--model", "replay"]


class Opencode(Agent):
    def project(self, project, url):
        with open(f"{project}/opencode.json", "w") as f:
            json.dump({"provider": {"replay": {"npm": "@ai-sdk/openai-compatible", "options": {"baseURL": url + "/v1", "apiKey": "x"},
                                               "models": {"replay": {}}}}, "model": "replay/replay"}, f)

    def once(self, prompt):
        return [self.binary, "run", prompt]

    def screen(self):
        return [self.binary]

    def read(self, path):
        return {"name": "read", "arguments": {"path": path}}

    def shell(self, command):
        return {"name": "shell", "arguments": {"command": command, "description": "run"}}


class Claude(Agent):
    def home(self, home, url):
        return {"ANTHROPIC_BASE_URL": url, "ANTHROPIC_API_KEY": "dummy", "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1"}

    def once(self, prompt):
        return [self.binary, "-p", prompt, "--model", "claude-haiku-4-5-20251001", "--dangerously-skip-permissions"]

    def screen(self):
        return [self.binary]

    def read(self, path):
        return {"name": "Read", "arguments": {"file_path": path}}

    def shell(self, command):
        return {"name": "Bash", "arguments": {"command": command}}


class Codex(Agent):
    def home(self, home, url):
        os.makedirs(f"{home}/.codex", exist_ok=True)
        with open(f"{home}/.codex/config.toml", "w") as f:
            f.write(f'model = "replay"\nmodel_provider = "replay"\n[model_providers.replay]\nname = "replay"\n'
                    f'base_url = "{url}/v1"\nwire_api = "responses"\nenv_key = "REPLAY_KEY"\n')
        return {"REPLAY_KEY": "x", "CODEX_HOME": f"{home}/.codex"}

    def once(self, prompt):
        return [self.binary, "exec", "--skip-git-repo-check", "--dangerously-bypass-approvals-and-sandbox", prompt]

    def screen(self):
        return [self.binary]

    def read(self, path):
        return self.shell(f"cat {path}")

    def shell(self, command):
        return {"name": "exec_command", "arguments": {"cmd": command}}


class Session:
    """A replay server, a HOME and a project for one contender and one script."""

    count = 0

    def __init__(self, agent, turns, first_ms=0):
        Session.count += 1
        self.agent = agent
        base = f"{work}/{Session.count}-{agent.name}"
        self.home, self.dir, self.log = f"{base}/home", f"{base}/p", f"{base}/log.jsonl"
        os.makedirs(self.home)
        os.makedirs(self.dir)
        for i in range(10):
            with open(f"{self.dir}/f{i}", "w") as f:
                f.write(f"NEEDLE-{i}\n" + ("x" * 63 + "\n") * 31)
        script = f"{base}/script.json"
        with open(script, "w") as f:
            json.dump({"turns": turns(agent, self.dir), "first_ms": first_ms}, f)
        self.server = subprocess.Popen([sys.executable, "-I", f"{here}/replay.py", script, "--log", self.log],
                                       stdout=subprocess.PIPE, text=True)
        self.url = f"http://127.0.0.1:{self.server.stdout.readline().split()[1]}"
        self.env = {"HOME": self.home, "PATH": os.environ["PATH"], "TERM": "xterm-256color"}
        self.env.update(agent.home(self.home, self.url))
        agent.project(self.dir, self.url)

    def start(self, cwd=None):
        return subprocess.Popen(self.agent.once("do the task"), cwd=cwd or self.dir, env=self.env, stdin=subprocess.DEVNULL,
                                stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, start_new_session=True)

    def run(self):
        """(seconds, spawn time, the requests made by this run)"""
        before = len(self.rows())
        began = time.time()
        child = self.start()
        try:
            _, errors = child.communicate(timeout=300)
        except subprocess.TimeoutExpired:
            os.killpg(child.pid, signal.SIGKILL)
            raise RuntimeError("timed out")
        took = time.time() - began
        if child.returncode != 0:
            raise RuntimeError(f"exit {child.returncode}: {errors.decode(errors='replace')[-300:]}")
        return took, began, self.rows()[before:]

    def rows(self):
        if not os.path.exists(self.log):
            return []
        with open(self.log) as f:
            return [json.loads(line) for line in f]

    def close(self):
        self.server.kill()
        self.server.wait()


def tree_rss(roots):
    """Resident MB of the processes `roots` and everything under them or in their groups."""
    out = subprocess.run(["ps", "-axo", "pid=,ppid=,pgid=,rss="], capture_output=True, text=True).stdout.split("\n")
    rows = [tuple(map(int, line.split())) for line in out if line]
    found = {pid for pid, _, pgid, _ in rows if pid in roots or pgid in roots}
    grew = True
    while grew:
        more = {pid for pid, ppid, _, _ in rows if ppid in found and pid not in found}
        found |= more
        grew = bool(more)
    return sum(rss for pid, _, _, rss in rows if pid in found) / 1024


def done(rows):
    """The run's own tool loop: requests that carry tools."""
    return [r for r in rows if r["tools"]]


def startup(agent):
    s = Session(agent, lambda a, d: [{"content": "ok"}])
    try:
        cold_began = time.time()
        _, _, rows = s.run()
        cold = (done(rows)[0]["arrived"] - cold_began) * 1000
        times, walls = [], []
        for _ in range(10):
            took, began, rows = s.run()
            times.append((done(rows)[0]["arrived"] - began) * 1000)
            walls.append(took * 1000)
        first = done(rows)[0]
        return {"first_request_ms": statistics.median(times), "first_request_cold_ms": cold, "one_turn_wall_ms": statistics.median(walls),
                "request_bytes": first["bytes"], "tools": first["tools"], "tools_bytes": first["tools_bytes"],
                "requests_per_turn": len(rows)}
    finally:
        s.close()


def turns(agent):
    script = lambda a, d: [{"tool_calls": [a.read(f"{d}/f0")], "repeat": 20}, {"content": "done"}]
    s = Session(agent, script)
    try:
        s.run()
        gaps, walls = [], []
        for _ in range(3):
            took, _, rows = s.run()
            loop = done(rows)
            assert len(loop) == 21, f"{len(loop)} requests for 20 turns"
            assert loop[-1]["needles"] >= 20, "the reads did not reach the model"
            gaps += [(b["arrived"] - a["sent"]) * 1000 for a, b in zip(loop, loop[1:])]
            walls.append(took)
            shares = [r["shared"] / r["prompt"] for r in loop[1:]]
        peaks = []
        for _ in range(2):
            child, peak = s.start(), 0
            while child.poll() is None:
                peak = max(peak, tree_rss({child.pid}))
                time.sleep(0.02)
            child.communicate()
            peaks.append(peak)
        return {"per_turn_ms": statistics.median(gaps), "twenty_turns_s": statistics.median(walls), "peak_mb": max(peaks),
                "request_20_bytes": loop[-1]["bytes"], "unchanged_prefix": statistics.median(shares)}
    finally:
        s.close()


def parallel(agent):
    out = {}
    for key, calls in (("ten_reads_ms", lambda a, d: [a.read(f"{d}/f{i}") for i in range(10)]),
                       ("ten_sleeps_s", lambda a, d: [a.shell("sleep 1") for _ in range(10)])):
        s = Session(agent, lambda a, d: [{"tool_calls": calls(a, d)}, {"content": "done"}])
        try:
            gaps = []
            for _ in range(3):
                _, _, rows = s.run()
                loop = done(rows)
                gaps.append(loop[1]["arrived"] - loop[0]["sent"])
                if key == "ten_reads_ms":
                    assert loop[1]["needles"] >= 10, "the reads did not reach the model"
            out[key] = statistics.median(gaps) * (1000 if key.endswith("ms") else 1)
        finally:
            s.close()
    return out


def concurrent(agent):
    out = {}
    for n in (1, 10, 25):
        wait_for_load()
        s = Session(agent, lambda a, d: [{"tool_calls": [a.read(f"{d}/f0")]}, {"content": "done"}])
        try:
            s.run()
            began = time.time()
            children = [s.start() for _ in range(n)]
            roots, peak = {c.pid for c in children}, 0
            while any(c.poll() is None for c in children) and time.time() - began < 240:
                peak = max(peak, tree_rss(roots))
                time.sleep(0.02)
            took = time.time() - began
            failed = 0
            for c in children:
                if c.poll() is None:
                    os.killpg(c.pid, signal.SIGKILL)
                c.communicate()
                failed += c.returncode != 0
            out[f"sessions_{n}"] = {"wall_s": took, "peak_mb": peak, "failed": failed}
        finally:
            s.close()
    return out


def held(agent):
    """Memory with every session alive at once: the model holds each reply for six seconds."""
    out = {}
    for n in (1, 10, 25):
        wait_for_load()
        s = Session(agent, lambda a, d: [{"content": "done"}], first_ms=6000)
        try:
            children = [s.start() for _ in range(n)]
            roots, peak, began = {c.pid for c in children}, 0, time.time()
            while any(c.poll() is None for c in children) and time.time() - began < 240:
                peak = max(peak, tree_rss(roots))
                time.sleep(0.05)
            failed = 0
            for c in children:
                if c.poll() is None:
                    os.killpg(c.pid, signal.SIGKILL)
                c.communicate()
                failed += c.returncode != 0
            out[f"held_{n}"] = {"peak_mb": peak, "failed": failed}
        finally:
            s.close()
    return out


def idle(agent):
    """Memory of the interactive screen sitting at its prompt."""
    s = Session(agent, lambda a, d: [{"content": "ok"}])
    try:
        readings = []
        for _ in range(3):
            pid, fd = pty.fork()
            if pid == 0:
                os.chdir(s.dir)
                os.execvpe(agent.screen()[0], agent.screen(), s.env)
            os.set_blocking(fd, False)
            began = time.time()
            while time.time() - began < 8:
                try:
                    os.read(fd, 65536)
                except (BlockingIOError, OSError):
                    pass
                time.sleep(0.02)
            readings.append(tree_rss({pid}))
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            os.waitpid(pid, 0)
            os.close(fd)
        return {"idle_screen_mb": statistics.median(readings)}
    finally:
        s.close()


agents = [BloodLite("blood-lite", os.path.abspath(args.blood_lite)), Pi("pi", shutil.which("pi")),
          Opencode("opencode", shutil.which("opencode")), Claude("claude-code", shutil.which("claude")), Codex("codex", args.codex)]
agents = [a for a in agents if a.binary and (not args.only or a.name in args.only.split(","))]
results = {a.name: {} for a in agents}
try:
    for block in [globals()[name] for name in args.blocks.split(",")]:
        for agent in agents:
            wait_for_load()
            try:
                found = block(agent)
            except Exception as e:  # a row that cannot be measured is reported, not dropped
                found = {f"{block.__name__}_error": f"{type(e).__name__}: {e}"}
            results[agent.name].update(found)
            results[agent.name].setdefault("load", []).append(round(os.getloadavg()[1], 1))
            print(agent.name, block.__name__, json.dumps(found), flush=True)
            if args.out:
                with open(args.out, "w") as f:
                    json.dump(results, f, indent=1)
finally:
    shutil.rmtree(work, ignore_errors=True)
