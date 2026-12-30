#!/usr/bin/env python3
"""A scripted model: a server that answers from a file, so a run repeats exactly. It speaks Chat
Completions (/chat/completions), Anthropic Messages (/messages) and OpenAI Responses (/responses).

    python3 -I bench/replay.py SCRIPT.json [--port 0] [--log requests.jsonl]

It prints `listening PORT` when ready. The script is

    {"turns": [{"tool_calls": [{"name": "read", "arguments": {"path": "a.txt"}}]},
               {"content": "done", "repeat": 1}],
     "first_ms": 0, "chunk_ms": 0, "chunk": 16}

"branches": [{"user_has": "TEXT", "turns": [...]}] gives requests with TEXT in a user message
turns of their own, which is how a child agent is told from its parent.

The reply is chosen by how many assistant messages the request already holds, not by any state
here, so any number of sessions can share one server. Past the end the last turn repeats. A request
with no tools (a summary) gets "Summary.". Usage counts a token per four bytes, and reports as
cached the prefix the request shares with an earlier one.

With --log, each request adds a line: when it arrived, when the reply had been sent, its size, how
much of it was that shared prefix, and the status.
"""
import argparse
import gzip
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
    """The request as a prompt cache would see it: tools, the system prompt, then each message."""
    parts = [json.dumps(request.get("tools", [])), json.dumps(request.get("system", request.get("instructions", "")))]
    history = request.get("messages", request.get("input", []))
    parts += [json.dumps(m, sort_keys=True) for m in history] if isinstance(history, list) else [json.dumps(history)]
    return "\n".join(parts).encode()


def arguments_of(call):
    given = call["arguments"]
    return given if isinstance(given, str) else json.dumps(given)


def pieces(text, size):
    return [text[at:at + size] for at in range(0, len(text), size)]


def anthropic_events(model, turn, index, size, usage):
    """(event name, data) pairs of a Messages stream."""
    message = {"id": f"msg_replay_{index}", "type": "message", "role": "assistant", "model": model, "content": [],
               "stop_reason": None, "stop_sequence": None, "usage": {"input_tokens": usage["prompt_tokens"], "output_tokens": 1}}
    yield "message_start", {"type": "message_start", "message": message}
    blocks = []
    if turn.get("content"):
        blocks.append(({"type": "text", "text": ""}, [{"type": "text_delta", "text": t} for t in pieces(turn["content"], size)]))
    for n, call in enumerate(turn.get("tool_calls", [])):
        blocks.append(({"type": "tool_use", "id": f"toolu_{index}_{n}", "name": call["name"], "input": {}},
                       [{"type": "input_json_delta", "partial_json": t} for t in pieces(arguments_of(call), size)]))
    for n, (start, deltas) in enumerate(blocks):
        yield "content_block_start", {"type": "content_block_start", "index": n, "content_block": start}
        for delta in deltas:
            yield "content_block_delta", {"type": "content_block_delta", "index": n, "delta": delta}
        yield "content_block_stop", {"type": "content_block_stop", "index": n}
    reason = "tool_use" if turn.get("tool_calls") else "end_turn"
    yield "message_delta", {"type": "message_delta", "delta": {"stop_reason": reason, "stop_sequence": None},
                            "usage": {"output_tokens": usage["completion_tokens"]}}
    yield "message_stop", {"type": "message_stop"}


def response_events(model, turn, index, size, usage):
    """(event name, data) pairs of a Responses stream."""
    response = {"id": f"resp_replay_{index}", "object": "response", "model": model, "status": "in_progress", "output": []}
    yield "response.created", {"response": dict(response)}
    output = []
    if turn.get("content"):
        item = {"type": "message", "id": f"msg_{index}", "role": "assistant", "status": "in_progress", "content": []}
        yield "response.output_item.added", {"output_index": 0, "item": item}
        yield "response.content_part.added", {"item_id": item["id"], "output_index": 0, "content_index": 0,
                                              "part": {"type": "output_text", "text": "", "annotations": []}}
        for t in pieces(turn["content"], size):
            yield "response.output_text.delta", {"item_id": item["id"], "output_index": 0, "content_index": 0, "delta": t}
        yield "response.output_text.done", {"item_id": item["id"], "output_index": 0, "content_index": 0, "text": turn["content"]}
        done = dict(item, status="completed", content=[{"type": "output_text", "text": turn["content"], "annotations": []}])
        yield "response.output_item.done", {"output_index": 0, "item": done}
        output.append(done)
    for n, call in enumerate(turn.get("tool_calls", [])):
        at = len(output)
        item = {"type": "function_call", "id": f"fc_{index}_{n}", "call_id": f"call_{index}_{n}", "name": call["name"],
                "arguments": "", "status": "in_progress"}
        yield "response.output_item.added", {"output_index": at, "item": item}
        for t in pieces(arguments_of(call), size):
            yield "response.function_call_arguments.delta", {"item_id": item["id"], "output_index": at, "delta": t}
        done = dict(item, arguments=arguments_of(call), status="completed")
        yield "response.function_call_arguments.done", {"item_id": item["id"], "output_index": at, "arguments": done["arguments"]}
        yield "response.output_item.done", {"output_index": at, "item": done}
        output.append(done)
    tokens = {"input_tokens": usage["prompt_tokens"], "output_tokens": usage["completion_tokens"],
              "total_tokens": usage["total_tokens"],
              "input_tokens_details": usage["prompt_tokens_details"], "output_tokens_details": {"reasoning_tokens": 0}}
    yield "response.completed", {"response": dict(response, status="completed", output=output, usage=tokens)}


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
        if self.headers.get("Content-Encoding") == "gzip":
            raw = gzip.decompress(raw)
        path = self.path.split("?")[0]
        api = next((a for a in ("/chat/completions", "/messages", "/responses", "/messages/count_tokens") if path.endswith(a)), None)
        if api is None:
            self.send_json(404, {"error": "not found"})
            return
        request = json.loads(raw)
        if api == "/messages/count_tokens":
            self.send_json(200, {"input_tokens": len(cacheable(request)) // 4})
            return
        prompt = cacheable(request)
        with lock:
            cached = max((shared_prefix(prompt, old) for old in seen), default=0)
            seen.append(prompt)
            del seen[:-32]
        script = self.server.script
        turns = self.server.turns
        if api == "/responses":
            index = sum(1 for m in request.get("input", []) if isinstance(m, dict) and m.get("type") == "function_call")
        else:
            index = sum(1 for m in request.get("messages", []) if m.get("role") == "assistant")
        for branch in script.get("branches", []):
            said = (json.dumps(m.get("content")) for m in request.get("messages", request.get("input", []))
                    if isinstance(m, dict) and m.get("role") == "user")
            if any(branch["user_has"] in text for text in said):
                turns = expand(branch["turns"])
                break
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

        model, size = request.get("model", "replay"), script.get("chunk", 16)
        if api == "/chat/completions":
            events = [(None, e) for e in chat_events(model, turn, index, size, usage)]
        elif api == "/messages":
            events = anthropic_events(model, turn, index, size, usage)
        else:
            events = ((name, dict(data, type=name, sequence_number=n))
                      for n, (name, data) in enumerate(response_events(model, turn, index, size, usage)))
        for name, event in events:
            head = f"event: {name}\n" if name else ""
            write(f"{head}data: {json.dumps(event)}\n\n".encode())
            time.sleep(script.get("chunk_ms", 0) / 1000)
        if api == "/chat/completions":
            write(b"data: [DONE]\n\n")
        self.wfile.write(b"0\r\n\r\n")
        if self.server.log:
            with lock:
                self.server.log.write(json.dumps({"arrived": arrived, "sent": time.time(), "bytes": len(raw), "api": api,
                                                  "tools": len(request.get("tools") or []),
                                                  "tools_bytes": len(json.dumps(request.get("tools") or [])), "needles": raw.count(b"NEEDLE"),
                                                  "tool_names": [t.get("name") or t.get("function", {}).get("name") or t.get("type") for t in request.get("tools") or []],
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
