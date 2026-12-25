"""A logging pass-through to an OpenAI-compatible server, so every contender's requests and tokens
are counted the same way. It adds the key, so no contender's configuration holds it.
The real server is BLOOD_LITE_BASE_URL."""
import http.client
import json
import os
import threading
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


class Proxy(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        upstream = urlsplit(os.environ["BLOOD_LITE_BASE_URL"])
        self.upstream, self.base, self.secure = upstream.netloc, upstream.path.rstrip("/"), upstream.scheme == "https"
        self.key, self.rows, self.lock = os.environ.get("BLOOD_LITE_API_KEY", "x"), [], threading.Lock()
        threading.Thread(target=self.serve_forever, daemon=True).start()

    @property
    def url(self):
        return f"http://127.0.0.1:{self.server_address[1]}/v1"

    def handle_error(self, request, client_address):
        pass


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def forward(self, method, body=None):
        connect = http.client.HTTPSConnection if self.server.secure else http.client.HTTPConnection
        upstream = connect(self.server.upstream, timeout=600)
        headers = {"Authorization": f"Bearer {self.server.key}", "Content-Type": "application/json"}
        upstream.request(method, self.server.base + self.path.removeprefix("/v1"), body, headers)
        response = upstream.getresponse()
        self.send_response(response.status)
        self.send_header("Content-Type", response.getheader("Content-Type", "application/json"))
        self.send_header("Connection", "close")
        self.end_headers()
        seen = b""
        while chunk := response.read1(65536):
            self.wfile.write(chunk)
            self.wfile.flush()
            seen += chunk
        upstream.close()
        self.close_connection = True
        return response.status, seen

    def do_GET(self):
        self.forward("GET")

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        request = json.loads(raw)
        if request.get("stream"):
            request["stream_options"] = {"include_usage": True}
        status, seen = self.forward("POST", json.dumps(request).encode())
        usage = {}
        for line in seen.decode(errors="replace").split("\n"):
            line = line.removeprefix("data: ").strip()
            if line.startswith("{"):
                try:
                    usage = json.loads(line).get("usage") or usage
                except ValueError:
                    pass
        with self.server.lock:
            self.server.rows.append({"status": status, "bytes": len(raw), "prompt": usage.get("prompt_tokens", 0),
                                     "completion": usage.get("completion_tokens", 0),
                                     "cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)})
