#!/usr/bin/env python3
"""Kills Blood Lite, or its model server, while child agents run commands, and looks for survivors.

    python3 -I bench/attack.py ./blood-lite

Each child's `sleep` notes its process group; they run one at a time. A case passes when Blood Lite has gone
and no noted group, nor any process started for the run, is left.
"""
import json
import os
import pty
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time

here = os.path.dirname(os.path.abspath(__file__))
binary = os.path.abspath(sys.argv[1])
CHILDREN = 3


def alive(group):
    try:
        os.killpg(group, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def wait_for(test, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if test():
            return True
        time.sleep(0.05)
    return False


def noted(path):
    try:
        with open(path) as f:
            return [int(line) for line in f.read().split()]
    except FileNotFoundError:
        return []


def run(name, screen, strike, in_model=False):
    work = os.path.realpath(tempfile.mkdtemp(prefix="bl-attack-", dir="/tmp"))
    pids = os.path.join(work, "pids")
    tasks = [f"CHILD {i}" for i in range(CHILDREN)]
    child = [{"tool_calls": [{"name": "bash", "arguments": {"command": f"echo $$ >> {pids}; sleep 60"}}]}, {"content": "ok"}]
    script = {"turns": [{"tool_calls": [{"name": "agent", "arguments": {"tasks": tasks}}]}, {"content": "done"}],
              "branches": [{"user_has": "CHILD", "turns": child}]}
    if in_model:
        # The server dies while the children wait for their second reply.
        child[0]["tool_calls"][0]["arguments"]["command"] = f"echo $$ >> {pids}; sleep 2"
        script["first_ms"] = 1500
    with open(os.path.join(work, "script.json"), "w") as f:
        json.dump(script, f)
    server = subprocess.Popen([sys.executable, "-I", os.path.join(here, "replay.py"), os.path.join(work, "script.json")],
                              stdout=subprocess.PIPE, text=True)
    port = server.stdout.readline().split()[1]
    env = {"PATH": "/usr/bin:/bin", "HOME": work, "TERM": "xterm", "BLOOD_LITE_BASE_URL": f"http://127.0.0.1:{port}/v1",
           "BLOOD_LITE_MODEL": "replay"}
    argv = [binary, "--permissions", "yolo"]
    master = None
    if screen:
        pid, master = pty.fork()
        if pid == 0:
            os.chdir(work)
            os.execve(binary, argv, env)
        proc = None
    else:
        proc = subprocess.Popen(argv + ["-p", "go"], cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                start_new_session=True)
        pid = proc.pid

    def pump():
        if master is not None and select.select([master], [], [], 0)[0]:
            try:
                os.read(master, 65536)
            except OSError:
                pass

    def close_terminal(pid, master_fd, server):
        nonlocal master
        os.close(master_fd)
        master = None

    def gone():
        pump()
        if proc is not None:
            return proc.poll() is not None
        try:
            return os.waitpid(pid, os.WNOHANG)[0] != 0
        except ChildProcessError:
            return True

    if screen:
        wait_for(lambda: pump() or False, 1.5)
        os.write(master, b"go\r")

    def started():
        pump()
        return len(noted(pids)) >= (CHILDREN if in_model else 1)

    ok = wait_for(started, 20)
    if ok:
        # Past the point where a long command gets its watcher.
        wait_for(lambda: pump() or False, 0.6)
        (close_terminal if strike is None else strike)(pid, master, server)
        ok = wait_for(lambda: not any(alive(g) for g in noted(pids)), 45)
        if screen and master is not None and not gone():
            # Ctrl+C leaves the screen at its prompt; Ctrl+D quits it.
            try:
                os.write(master, b"\x04")
            except OSError:
                pass
        ok = wait_for(gone, 45) and ok
    left = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout.splitlines()
    left = [line.strip() for line in left if work in line and "replay.py" not in line]
    ok = ok and not left
    print(f"{'ok  ' if ok else 'FAIL'} {name}: {len(noted(pids))} commands started, "
          f"{sum(alive(g) for g in noted(pids))} groups left, {len(left)} other processes left")
    for group in noted(pids):
        if alive(group):
            os.killpg(group, signal.SIGKILL)
    if not gone():
        os.kill(pid, signal.SIGKILL)
    server.kill()
    server.wait()
    shutil.rmtree(work, ignore_errors=True)
    return ok


def signal_one(number):
    return lambda pid, master, server: os.kill(pid, number)


results = [
    run("SIGKILL", False, signal_one(signal.SIGKILL)),
    run("SIGTERM", False, signal_one(signal.SIGTERM)),
    run("SIGHUP", False, signal_one(signal.SIGHUP)),
    run("Ctrl+C, one-shot", False, lambda pid, master, server: os.killpg(pid, signal.SIGINT)),
    run("Ctrl+C, screen", True, lambda pid, master, server: os.write(master, b"\x03")),
    run("terminal closed, screen", True, None),
    run("model server gone", False, lambda pid, master, server: server.kill(), in_model=True),
]
sys.exit(0 if all(results) else 1)
