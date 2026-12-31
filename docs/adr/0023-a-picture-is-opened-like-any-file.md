---
status: accepted
summary: read opens pictures through the same gate and sandbox as text, and the model gets them in a message after the tool results.
governs:
  - images.blood
  - tools.blood
  - model.blood
  - extensions.blood
  - subagents.blood
  - session.blood
  - read_images_tests.blood
---

# A picture is opened like any file

`read` used to turn a PNG into 50 KB of garbled text, which filled the context and showed the model nothing. It now returns the picture. What the file is comes from its first bytes, never its name, and only after the permission gate and the sandbox have agreed to the path a link leads to.

## Rules

- `Output` carries the text and the picture apart, so no file can pretend to be a picture by what it says.
- A tool result on the wire is text only, because OpenAI's API and many servers refuse an image there. `request_body` sends the pictures in one user message after the last result of the step, as pi does. The session keeps each picture with its own result.
- A text-only model is told so in the result and the picture is dropped. Sending it later, after a switch of model, would put a picture under a result that says there is none.
- `oversized_picture` looks at the length and the first bytes before the file is read. `PICTURE_SIDE_MOST` is checked before `sips` decodes anything: a file of a few KB can unpack to gigabytes.
- `sips` parses a file a repository may have brought, so with the sandbox on it runs inside it. It gets a copy of the bytes that were judged, not the path, which could lead elsewhere by then.
- Shrinking happens after parallel reads have joined, one picture at a time.
- An extension that rewrites the text of a read takes the picture away. It meant to hide what was read.
- `Session.stub` drops the pictures of the message it cuts.
