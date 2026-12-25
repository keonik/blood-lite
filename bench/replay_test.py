#!/usr/bin/env python3
"""The binary against the replay server, twice: the same events both times, and the tools really ran.

    python3 -I bench/replay_test.py ./blood-light
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

binary = os.path.abspath(sys.argv[1])
here = os.path.dirname(os.path.abspath(__file__))
work = tempfile.mkdtemp(prefix="bl-replay-")
script = os.path.join(work, "script.json")
with open(script, "w") as f:
    json.dump({"turns": [
        {"tool_calls": [{"name": "write", "arguments": {"path": "a.txt", "content": "hello\n"}}]},
        {"content": "Reading it back.", "tool_calls": [{"name": "read", "arguments": {"path": "a.txt"}}]},
        {"content": "It says hello."}]}, f)
server = subprocess.Popen([sys.executable, "-I", os.path.join(here, "replay.py"), script], stdout=subprocess.PIPE, text=True)


def normal(event):
    """An event without what a clock or a counter puts in it."""
    if isinstance(event, dict):
        return {k: normal(v) for k, v in event.items() if k not in ("id", "timestamp", "cwd", "sessionId")}
    if isinstance(event, list):
        return [normal(v) for v in event]
    return event


def run(n):
    # The same project path each time: tool results name it.
    home, project = os.path.join(work, f"home{n}"), os.path.join(work, "project")
    os.makedirs(home)
    os.makedirs(project)
    env = {"HOME": home, "PATH": os.environ["PATH"], "BLOOD_LIGHT_BASE_URL": f"http://127.0.0.1:{port}/v1", "BLOOD_LIGHT_MODEL": "replay"}
    done = subprocess.run([binary, "--json", "-p", "write and read a file"], cwd=project, env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    with open(os.path.join(project, "a.txt")) as f:
        assert f.read() == "hello\n"
    shutil.rmtree(project)
    return [normal(json.loads(line)) for line in done.stdout.splitlines()]


try:
    port = int(server.stdout.readline().split()[1])
    first, second = run(1), run(2)
    kinds = [e["type"] for e in first]
    assert kinds.count("tool_execution_end") == 2 and kinds[-1] == "agent_settled", kinds
    differ = [(a, b) for a, b in zip(first, second) if a != b]
    assert first == second, f"two runs differ ({len(first)} and {len(second)} events): {json.dumps(differ[:2])[:1500]}"
    print(f"ok: {len(first)} events, identical across two runs")
finally:
    server.kill()
    server.wait()
    shutil.rmtree(work)
