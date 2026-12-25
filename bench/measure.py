#!/usr/bin/env python3
"""Startup, memory and tokens per request for a blood-lite binary.

    BLOOD_LITE_BASE_URL=... python3 -I bench/measure.py ./blood-lite [--quick]

"0 skills" is an empty HOME; "with skills" is yours. Needs a model server at BLOOD_LITE_BASE_URL
(and BLOOD_LITE_API_KEY if it wants one).
"""
import fcntl, os, pty, re, select, shutil, signal, statistics, struct, subprocess, sys, tempfile, termios, time

binary = os.path.abspath(sys.argv[1])
quick = "--quick" in sys.argv
work = tempfile.mkdtemp(prefix="bl-bench-")
project = os.path.join(work, "p")
empty = os.path.join(work, "home")
os.mkdir(project), os.mkdir(empty)
homes = [("0 skills", empty), ("with skills", os.environ["HOME"])]


def env(home):
    return dict(os.environ, HOME=home, TERM="xterm-256color")


def rss(pid):
    out = subprocess.run(["ps", "-o", "rss=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return int(out or 0)


def start(home, extra, marker):
    pid, fd = pty.fork()
    if pid == 0:
        os.chdir(project)
        os.execve(binary, [binary] + extra, env(home))
    fcntl.ioctl(fd, termios.TIOCSWINSZ, struct.pack("HHHH", 30, 100, 0, 0))
    began, seen = time.time(), b""
    while marker not in seen:
        if not select.select([fd], [], [], 15)[0]:
            raise SystemExit("no prompt: %r" % seen[-300:])
        seen += os.read(fd, 65536)
    return pid, fd, (time.time() - began) * 1000


def stop(pid, fd):
    os.kill(pid, signal.SIGKILL)
    os.waitpid(pid, 0)
    os.close(fd)


def run(home, args):
    began, peak = time.time(), 0
    log = tempfile.TemporaryFile()
    child = subprocess.Popen([binary] + args, cwd=project, env=env(home), stdout=log, stderr=log)
    while child.poll() is None:
        peak = max(peak, rss(child.pid))
        time.sleep(0.01)
    log.seek(0)
    return peak, time.time() - began, child.returncode, log.read().decode(errors="replace")


print("binary %.2f MB" % (os.path.getsize(binary) / 1e6))
for label, home in homes:
    for mode, extra, marker in (("plain", ["--plain"], b"> "), ("screen", [], b"ask Blood Lite")):
        times, idle = [], 0
        for i in range(10 if quick else 30):
            pid, fd, ms = start(home, extra, marker)
            times.append(ms)
            if i == 0:
                time.sleep(1)
                idle = rss(pid)
            stop(pid, fd)
            time.sleep(0.05)
        print("%-11s %-6s start %.1f ms   idle %.1f MB" % (label, mode, statistics.median(times), idle / 1024))
    out = run(home, ["-p", "Reply with just: ok"])[3]
    tokens = re.search(r"tokens (\d+) prompt", out)
    print("%-11s tokens per request: %s" % (label, tokens.group(1) if tokens else "?"))
if not quick:
    results = [run(homes[1][1], ["--permissions", "yolo", "-p", "Create fizzbuzz.py printing fizzbuzz for 1 to 15, run it, and tell me the output."]) for _ in range(3)]
    print("task        peak %.1f MB   wall %.2f s   exit %s" % (max(r[0] for r in results) / 1024, statistics.median(r[1] for r in results), [r[2] for r in results]))
shutil.rmtree(work)
