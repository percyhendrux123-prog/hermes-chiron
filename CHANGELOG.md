# Changelog

## 0.2.1

Claude Code and Grok packaging moves from 0.1.0 to 0.1.1 with the same fixes.

Fixed:

- `/chiron off` now holds when `always_on` is set. It used to be ignored.
- Turning `always_on` off again ends the notes in open sessions that never typed `/chiron on`. A session opened on an earlier version may need `/chiron off` once.
- "I am a developer" (and "I am new to this") now pins the level. Only "I'm" matched before.
- Curly apostrophes are read like straight ones.
- A message with many blank lines no longer takes seconds to minutes to read. Only the first 20,000 characters are read.
- Claude Code: a prompt with many unclosed pasted blocks no longer slows the hook.
- `always_on: "false"` in the config is read as off.
- Subagent and cron prompts are no longer read.
- Messages with images: only the text parts are read.
- A locked, full or unwritable state file ends `/chiron` with a message, and the wait for the lock is limited to 5 seconds.

Changed: the descriptions say the plugin tells the agent to ask before risky steps. It is a note to the model, not a block.

Added: CI, `SECURITY.md`, a Known limits section.

## 0.2.0

- Per-topic level reader, advisor notes, floor, `/chiron` command.
