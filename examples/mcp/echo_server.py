"""A small MCP server for trying Blood Light's client: one `shout` tool.

stdio:  python3 echo_server.py
HTTP:   python3 echo_server.py PORT    (http://127.0.0.1:PORT/mcp)
"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

SHOUT = {"name": "shout", "description": "Say the text loudly.",
         "inputSchema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}}


def answer(message):
    if "id" not in message:
        return None
    method = message.get("method")
    if method == "initialize":
        result = {"protocolVersion": "2025-06-18", "capabilities": {"tools": {}}, "serverInfo": {"name": "echo", "version": "1"}}
    elif method == "tools/list":
        result = {"tools": [SHOUT]}
    elif method == "tools/call":
        result = {"content": [{"type": "text", "text": message["params"]["arguments"]["text"].upper() + "!"}]}
    else:
        return {"jsonrpc": "2.0", "id": message["id"], "error": {"code": -32601, "message": "no such method"}}
    return {"jsonrpc": "2.0", "id": message["id"], "result": result}


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        reply = answer(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(200 if reply else 202)
        self.send_header("Mcp-Session-Id", "demo")
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        if reply:
            self.wfile.write(f"event: message\ndata: {json.dumps(reply)}\n\n".encode())

    def log_message(self, *args):
        pass


if len(sys.argv) > 1:
    HTTPServer(("127.0.0.1", int(sys.argv[1])), Handler).serve_forever()
for line in sys.stdin:
    reply = answer(json.loads(line))
    if reply:
        print(json.dumps(reply), flush=True)
