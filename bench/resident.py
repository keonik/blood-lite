#!/usr/bin/env python3
"""The resident server against the replay model: it answers, its schedules call the model only when
their check passes, and what it costs while idle.

    python3 -I bench/resident.py ./blood-lite [IDLE_SECONDS]
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time

binary = os.path.abspath(sys.argv[1])
idle = int(sys.argv[2]) if len(sys.argv) > 2 else 60
here = os.path.dirname(os.path.abspath(__file__))
work = tempfile.mkdtemp(prefix="bl-res-", dir="/tmp")
home, project, log = (os.path.join(work, n) for n in ("home", "p", "log.jsonl"))
os.makedirs(os.path.join(home, ".blood-lite"))
os.makedirs(project)
script = os.path.join(work, "script.json")
with open(script, "w") as f:
    json.dump({"turns": [{"content": "done"}]}, f)
with open(os.path.join(home, ".blood-lite", "schedules.json"), "w") as f:
    json.dump({"schedules": [
        {"name": "quiet", "every": "1s", "precheck": "test -e never", "prompt": "no"},
        {"name": "flag", "every": "1s", "precheck": "test -e flag && rm flag && echo found", "prompt": "handle the flag"}]}, f)
model = subprocess.Popen([sys.executable, "-I", os.path.join(here, "replay.py"), script, "--log", log], stdout=subprocess.PIPE, text=True)
env = {"HOME": home, "PATH": os.environ["PATH"], "BLOOD_LITE_MODEL": "replay",
       "BLOOD_LITE_BASE_URL": f"http://127.0.0.1:{model.stdout.readline().split()[1]}/v1"}
server = None


def requests():
    if not os.path.exists(log):
        return 0
    with open(log) as f:
        return len(f.readlines())


def call(*args):
    began = time.time()
    done = subprocess.run([binary, "call", *args], env=env, cwd=project, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stdout + done.stderr
    return json.loads(done.stdout)["result"], (time.time() - began) * 1000


def usage(pid):
    out = subprocess.run(["ps", "-o", "rss=,time=", "-p", str(pid)], capture_output=True, text=True).stdout.split()
    minutes, seconds = out[1].split(":")
    return int(out[0]) / 1024, int(minutes) * 60 + float(seconds)


def serve():
    process = subprocess.Popen([binary, "serve"], env=env, cwd=project, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(200):
        if os.path.exists(os.path.join(home, ".blood-lite", "serve.sock")):
            return process
        time.sleep(0.01)
    raise SystemExit("the server did not start")


try:
    server = serve()
    time.sleep(2.5)
    assert requests() == 0, "a failed check called the model"
    open(os.path.join(project, "flag"), "w").close()
    time.sleep(2.5)
    assert requests() == 1, f"{requests()} model requests for one flag"
    status, _ = call("status")
    rows = {r["name"]: r for r in status["schedules"]}
    assert rows["quiet"]["runs"] == 0 and rows["quiet"]["skipped"] >= 3 and rows["flag"]["runs"] == 1, rows
    times = []
    for _ in range(10):
        answer, ms = call("prompt", "hello")
        assert answer["outcome"] == "done" and answer["answer"] == "done", answer
        times.append(ms)
    print(f"ok: checks gate the model; a call is answered in {sorted(times)[5]:.1f} ms (median of 10)")
    call("stop")
    assert server.wait(timeout=10) == 0 and not os.path.exists(os.path.join(home, ".blood-lite", "serve.sock"))

    for label, schedules in (("no schedules", []), ("one schedule every 60 s", [{"name": "m", "every": "60s", "precheck": "false", "prompt": "x"}])):
        with open(os.path.join(home, ".blood-lite", "schedules.json"), "w") as f:
            json.dump({"schedules": schedules}, f)
        server = serve()
        time.sleep(1)
        rss, before = usage(server.pid)
        time.sleep(idle)
        rss_after, after = usage(server.pid)
        print(f"idle {idle} s, {label}: RSS {rss_after:.1f} MB, CPU {after - before:.2f} s")
        call("stop")
        server.wait(timeout=10)
finally:
    if server and server.poll() is None:
        server.kill()
    model.kill()
    shutil.rmtree(work)
