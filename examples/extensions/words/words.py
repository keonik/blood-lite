"""A Blood Light extension: one tool, one command, one guard. Copy the folder to
~/.blood-light/extensions/. One JSON line comes in, one JSON object goes out."""
import json
import sys

request = json.loads(sys.stdin.readline())
reply = {}
if request["type"] == "tool":
    reply = {"content": str(len(request["arguments"]["text"].split()))}
elif request["type"] == "command":
    reply = {"prompt": f"Write a haiku about {request['args'] or 'blood'}."}
elif request["type"] == "event" and request["tool"] == "bash":
    if "git push --force" in (request["arguments"] or {}).get("command", ""):
        reply = {"block": True, "reason": "no force pushes"}
print(json.dumps(reply))
