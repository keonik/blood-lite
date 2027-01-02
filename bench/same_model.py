#!/usr/bin/env python3
import argparse
import http.client
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from same_model_tasks import TASKS

parser = argparse.ArgumentParser(description="Blood Lite and Claude Code on one local model under llama-server.")
parser.add_argument("blood_lite")
parser.add_argument("--model-file", default="", help="the first GGUF shard")
parser.add_argument("--out", default="same-model.json")
parser.add_argument("--series", default="A,B", help="A keeps the prompt cache, B clears it before every run")
parser.add_argument("--stub", type=int, default=0, help="port of a running bench/replay.py, to check the plumbing with no model")
parser.add_argument("--repeats", type=int, default=3)
parser.add_argument("--only-tasks", default="")
args = parser.parse_args()
if not args.stub and not args.model_file:
    parser.error("--model-file is needed unless --stub is given")

MODEL = "qwen4-35b-a3b"
BLOOD_LITE = os.path.abspath(args.blood_lite)
CLAUDE = shutil.which("claude")
if not CLAUDE:
    parser.error("claude is not on PATH")
AGENTS = ["blood-lite", "claude-code"]
WORK = os.path.join(os.path.realpath("/tmp"), "blood-lite-same-model")
FORCED = {"temperature": 1.0, "top_p": 0.95, "top_k": 20, "min_p": 0.0, "presence_penalty": 0.0,
          "frequency_penalty": 0.0, "repeat_penalty": 1.0, "max_tokens": 8192, "reasoning_effort": "low",
          "chat_template_kwargs": {"enable_thinking": True, "reasoning_effort": "low"}}
os.makedirs(WORK, exist_ok=True)


def log(text):
    print(f"{time.strftime('%F %T')} {text}", flush=True)


class Proxy(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self, upstream):
        super().__init__(("127.0.0.1", 0), Handler)
        self.upstream, self.rows, self.lock = upstream, [], threading.Lock()
        threading.Thread(target=self.serve_forever, daemon=True).start()

    def handle_error(self, request, client_address):
        pass


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def forward(self, method, body=None):
        upstream = http.client.HTTPConnection("127.0.0.1", self.server.upstream, timeout=900)
        headers = {k: v for k, v in self.headers.items() if k.lower() not in ("host", "content-length", "accept-encoding", "connection")}
        upstream.request(method, self.path, body, headers)
        response = upstream.getresponse()
        self.send_response(response.status)
        self.send_header("Content-Type", response.getheader("Content-Type", "application/json"))
        self.send_header("Connection", "close")
        self.end_headers()
        seen = b""
        while chunk := response.read1(65536):
            seen += chunk
            self.wfile.write(chunk)
            self.wfile.flush()
        upstream.close()
        self.close_connection = True
        return response.status, seen

    def do_HEAD(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        self.forward("GET")

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        route = self.path.split("?")[0]
        if not (route.endswith("/chat/completions") or route.endswith("/messages")):
            self.forward("POST", raw)
            return
        request = json.loads(raw)
        request.update(FORCED)
        request["model"] = MODEL
        if route.endswith("/messages"):
            request["output_config"] = {**(request.get("output_config") or {}), "effort": "low"}
        else:
            request["output_config"] = {"effort": "low"}
            request.pop("max_completion_tokens", None)
            if request.get("stream"):
                request["stream_options"] = {"include_usage": True}
        began = time.time()
        status, seen = self.forward("POST", json.dumps(request).encode())
        row = read_reply(seen)
        row.update(status=status, seconds=round(time.time() - began, 3), tools_offered=len(request.get("tools") or []),
                   asked={k: request.get(k) for k in [*FORCED, "output_config", "thinking"]})
        with self.server.lock:
            self.server.rows.append(row)


def read_reply(seen):
    usage, calls, names = {}, set(), []
    for line in seen.decode(errors="replace").split("\n"):
        line = line.removeprefix("data: ").strip()
        if not line.startswith("{"):
            continue
        try:
            event = json.loads(line)
        except ValueError:
            continue
        for holder in (event, event.get("message") or {}):
            for k, v in (holder.get("usage") or {}).items():
                if v is not None and (v or k not in usage):
                    usage[k] = v
        block = event.get("content_block") or {}
        if block.get("type") == "tool_use":
            calls.add(block["id"])
            names.append(block["name"])
        for block in event.get("content") or []:
            if isinstance(block, dict) and block.get("type") == "tool_use":
                calls.add(block["id"])
                names.append(block["name"])
        for choice in event.get("choices") or []:
            part = choice.get("delta") or choice.get("message") or {}
            for call in part.get("tool_calls") or []:
                name = (call.get("function") or {}).get("name")
                if name:
                    calls.add((call.get("index"), call.get("id")))
                    names.append(name)
    if "prompt_tokens" in usage:
        prompt, completion = usage["prompt_tokens"], usage.get("completion_tokens", 0)
        cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    else:
        cached = usage.get("cache_read_input_tokens", 0)
        prompt = usage.get("input_tokens", 0) + cached + usage.get("cache_creation_input_tokens", 0)
        completion = usage.get("output_tokens", 0)
    return {"prompt": prompt, "completion": completion, "cached": cached, "tool_calls": len(calls), "tool_names": names}


class Server:
    def __init__(self, series, agent, port):
        self.port, self.slots = port, os.path.join(WORK, f"slots-{port}")
        os.makedirs(self.slots, exist_ok=True)
        self.command = ["llama-server", "-m", args.model_file, "--alias", MODEL, "--host", "127.0.0.1", "--port", str(port), "-c", "131072",
                        "-np", "1", "--jinja", "--temp", "1.0", "--top-p", "0.95", "--top-k", "20", "--min-p", "0",
                        "--slot-save-path", self.slots]
        if series == "B":
            self.command += ["--cache-ram", "0"]
        self.log = os.path.join(WORK, f"server-{series}-{agent}.log")
        with open(self.log, "w") as f:
            self.child = subprocess.Popen(self.command, stdout=f, stderr=subprocess.STDOUT)
        deadline = time.time() + 600
        while True:
            if self.child.poll() is not None or time.time() > deadline:
                raise RuntimeError(f"llama-server did not start, see {self.log}")
            try:
                if self.call("GET", "/health")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(1)
        log(f"server up for series {series} {agent}: {' '.join(self.command)}")

    def call(self, method, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        c.request(method, path, b"" if method == "POST" else None)
        r = c.getresponse()
        return r.status, r.read()

    def erase(self):
        status, body = self.call("POST", "/slots/0?action=erase")
        if status != 200:
            raise RuntimeError(f"slot erase failed: {status} {body[:200]}")

    def close(self):
        self.child.terminate()
        try:
            self.child.wait(60)
        except subprocess.TimeoutExpired:
            self.child.kill()


def command(agent, url, prompt):
    home = f"{WORK}/home"
    env = {"HOME": home, "PATH": os.environ["PATH"], "TERM": "xterm-256color", "TMPDIR": f"{WORK}/tmp", "USER": os.environ.get("USER", ""),
           "SHELL": "/bin/zsh", "LANG": "en_US.UTF-8"}
    if agent == "blood-lite":
        env.update(BLOOD_LITE_BASE_URL=url + "/v1", BLOOD_LITE_MODEL=MODEL)
        return [BLOOD_LITE, "-p", prompt, "--permissions", "yolo"], env
    env.update(ANTHROPIC_BASE_URL=url, ANTHROPIC_API_KEY="dummy", CLAUDE_CONFIG_DIR=f"{home}/.claude",
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1", CLAUDE_CODE_ATTRIBUTION_HEADER="0", DISABLE_AUTOUPDATER="1",
               ANTHROPIC_DEFAULT_HAIKU_MODEL=MODEL, ANTHROPIC_DEFAULT_SONNET_MODEL=MODEL, ANTHROPIC_DEFAULT_OPUS_MODEL=MODEL)
    return [CLAUDE, "-p", prompt, "--model", MODEL, "--dangerously-skip-permissions"], env


def run_once(agent, task, proxy):
    setup, prompt, check = TASKS[task]
    for name in ("p", "home", "tmp"):
        shutil.rmtree(f"{WORK}/{name}", ignore_errors=True)
        os.makedirs(f"{WORK}/{name}")
    project = f"{WORK}/p"
    setup(project)
    cmd, env = command(agent, f"http://127.0.0.1:{proxy.server_address[1]}", prompt)
    before = len(proxy.rows)
    began = time.monotonic()
    child = subprocess.Popen(cmd, cwd=project, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        said, errors = child.communicate(timeout=600)
        code = child.returncode
    except subprocess.TimeoutExpired:
        os.killpg(child.pid, signal.SIGKILL)
        said, errors = child.communicate()
        code = -1
    wall = time.monotonic() - began
    time.sleep(0.5)
    used = proxy.rows[before:]
    total = lambda key: sum(r[key] or 0 for r in used)
    return {"agent": agent, "task": task, "wall_s": round(wall, 2), "exit": code, "passed": bool(check(project, said)),
            "requests": len(used), "prompt": total("prompt"), "cached": total("cached"), "completion": total("completion"),
            "tool_calls": total("tool_calls"), "tool_names": [n for r in used for n in r["tool_names"]],
            "failed_requests": sum(r["status"] != 200 for r in used), "model_s": round(total("seconds"), 2),
            "tools_offered": sorted({r["tools_offered"] for r in used}), "first_request_prompt": used[0]["prompt"] if used else 0,
            "first_request_cached": used[0]["cached"] if used else 0,
            "asked": sorted({json.dumps(r["asked"], sort_keys=True) for r in used}), "stderr": errors[-600:]}


def save(rows):
    with open(args.out, "w") as f:
        json.dump([{k: v for k, v in row.items() if k != "stderr"} for row in rows], f, indent=1)


def series(name, rows):
    servers, proxies = {}, {}
    tasks = [t for t in TASKS if not args.only_tasks or t in args.only_tasks.split(",")]
    try:
        if args.stub:
            proxies = {a: Proxy(args.stub) for a in AGENTS}
        elif name == "A":
            for port, agent in zip((18811, 18812), AGENTS):
                servers[agent] = Server(name, agent, port)
                proxies[agent] = Proxy(port)
        else:
            shared = Server(name, "both", 18813)
            servers = {a: shared for a in AGENTS}
            proxies = {a: Proxy(18813) for a in AGENTS}
        if name == "A":
            for agent in AGENTS:
                row = run_once(agent, "lookup", proxies[agent])
                rows.append({"series": name, **row, "repeat": -1, "warmup": True})
                save(rows)
                log(f"{name} warm-up {agent}: {row['wall_s']} s passed={row['passed']}")
        for repeat in range(args.repeats):
            for n, task in enumerate(tasks):
                turn = (repeat + n) % 2
                for agent in AGENTS[turn:] + AGENTS[:turn]:
                    if name == "B" and not args.stub:
                        servers[agent].erase()
                    row = {"series": name, **run_once(agent, task, proxies[agent]), "repeat": repeat}
                    if not row["requests"]:
                        raise RuntimeError(f"{agent} made no request: {row['stderr']}")
                    rows.append(row)
                    save(rows)
                    log(f"{name} {repeat} {task:9} {agent:11} {row['wall_s']:7.2f} s passed={row['passed']} req={row['requests']} "
                        f"prompt={row['prompt']} cached={row['cached']} tools={row['tool_calls']}")
    finally:
        for server in set(servers.values()):
            server.close()
        for proxy in proxies.values():
            proxy.shutdown()


def totals(rows):
    for name in args.series.split(","):
        for agent in AGENTS:
            mine = [r for r in rows if r["series"] == name and r["agent"] == agent and not r.get("warmup")]
            add = lambda key: sum(r[key] for r in mine)
            log(f"{name} {agent:11} passed {add('passed')}/{len(mine)} wall {add('wall_s'):.1f} s prompt {add('prompt')} "
                f"cached {add('cached')} output {add('completion')} tool calls {add('tool_calls')}")


def stop(*_):
    raise SystemExit(143)


signal.signal(signal.SIGTERM, stop)
for program in [[CLAUDE, "--version"]] + ([] if args.stub else [["llama-server", "--version"]]):
    said = subprocess.run(program, capture_output=True, text=True)
    log((said.stdout or said.stderr).strip())
rows = []
for name in args.series.split(","):
    series(name, rows)
totals(rows)
