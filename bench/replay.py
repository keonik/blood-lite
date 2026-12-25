#!/usr/bin/env python3
"""A scripted model: an OpenAI-compatible server that answers from a file, so a run repeats exactly.

    python3 -I bench/replay.py SCRIPT.json [--port 0] [--log requests.jsonl]

It prints `listening PORT` when ready. The script is

    {"turns": [{"tool_calls": [{"name": "read", "arguments": {"path": "a.txt"}}]},
               {"content": "done", "repeat": 1}],
     "first_ms": 0, "chunk_ms": 0, "chunk": 16}

The reply is chosen by how many assistant messages the request already holds, not by any state
here, so any number of sessions can share one server. Past the end the last turn repeats. A request
with no tools (a summary) gets "Summary.". Usage counts a token per four bytes, and reports as
cached the prefix the request shares with an earlier one.

With --log, each request adds a line: when it arrived, when the reply had been sent, its size, how
much of it was that shared prefix, and the status.
"""
import argparse
import json
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

lock = threading.Lock()
seen = []  # recent request bodies, for the shared-prefix count


def shared_prefix(a, b):
    low, high = 0, min(len(a), len(b))
    while low < high:
        mid = (low + high + 1) // 2
        if a[:mid] == b[:mid]:
            low = mid
        else:
            high = mid - 1
    return low


def cacheable(request):
    """The request as a prompt cache would see it: tools first, then each message."""
    parts = [json.dumps(request.get("tools", []))]
    parts += [json.dumps(m, sort_keys=True) for m in request.get("messages", [])]
    return "\n".join(parts).encode()


def expand(turns):
    out = []
    for turn in turns:
        out += [turn] * turn.get("repeat", 1)
    return out


def chat_events(model, turn, index, size, usage):
    base = {"id": f"replay-{index}", "object": "chat.completion.chunk", "model": model}

    def chunk(delta, finish=None):
        return dict(base, choices=[{"index": 0, "delta": delta, "finish_reason": finish}])

    yield chunk({"role": "assistant"})
    text = turn.get("content", "")
    for at in range(0, len(text), size):
        yield chunk({"content": text[at:at + size]})
    calls = turn.get("tool_calls", [])
    for n, call in enumerate(calls):
        arguments = call["arguments"]
        if not isinstance(arguments, str):
            arguments = json.dumps(arguments)
        yield chunk({"tool_calls": [{"index": n, "id": f"call_{index}_{n}", "type": "function",
                                     "function": {"name": call["name"], "arguments": ""}}]})
        for at in range(0, len(arguments), size):
            yield chunk({"tool_calls": [{"index": n, "function": {"arguments": arguments[at:at + size]}}]})
    yield chunk({}, "tool_calls" if calls else "stop")
    yield dict(base, choices=[], usage=usage)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def send_json(self, status, body):
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_GET(self):
        if self.path.endswith("/models"):
            self.send_json(200, {"object": "list", "data": [{"id": "replay", "object": "model", "context_length": 131072}]})
        else:
            self.send_json(404, {"error": "not found"})

    def do_POST(self):
        arrived = time.time()
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if not self.path.endswith("/chat/completions"):
            self.send_json(404, {"error": "not found"})
            return
        request = json.loads(raw)
        prompt = cacheable(request)
        with lock:
            cached = max((shared_prefix(prompt, old) for old in seen), default=0)
            seen.append(prompt)
            del seen[:-32]
        script = self.server.script
        turns = self.server.turns
        index = sum(1 for m in request.get("messages", []) if m.get("role") == "assistant")
        turn = turns[min(index, len(turns) - 1)] if request.get("tools") else {"content": "Summary."}
        usage = {"prompt_tokens": len(prompt) // 4, "completion_tokens": len(json.dumps(turn)) // 4,
                 "prompt_tokens_details": {"cached_tokens": cached // 4}}
        usage["total_tokens"] = usage["prompt_tokens"] + usage["completion_tokens"]
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        time.sleep(script.get("first_ms", 0) / 1000)

        def write(data):
            self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
            self.wfile.flush()

        for event in chat_events(request.get("model", "replay"), turn, index, script.get("chunk", 16), usage):
            write(f"data: {json.dumps(event)}\n\n".encode())
            time.sleep(script.get("chunk_ms", 0) / 1000)
        write(b"data: [DONE]\n\n")
        self.wfile.write(b"0\r\n\r\n")
        if self.server.log:
            with lock:
                self.server.log.write(json.dumps({"arrived": arrived, "sent": time.time(), "bytes": len(raw),
                                                  "shared": cached, "prompt": len(prompt), "turn": index}) + "\n")
                self.server.log.flush()


class Server(ThreadingHTTPServer):
    request_queue_size = 1024
    daemon_threads = True

    def handle_error(self, request, client_address):
        # A client that drops a kept-alive connection is not news.
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("script")
    parser.add_argument("--port", type=int, default=0)
    parser.add_argument("--log")
    args = parser.parse_args()
    server = Server(("127.0.0.1", args.port), Handler)
    with open(args.script) as f:
        server.script = json.load(f)
    server.turns = expand(server.script["turns"])
    server.log = open(args.log, "a") if args.log else None
    print(f"listening {server.server_address[1]}", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    sys.exit(main())
