# hermes-chiron

> **Part of the seat**, a collection of Hermes plugins that work together: watch, decide, act, prove, hand off. This one covers **watch**: it watches how you talk and tells the agent how to talk to you. [See the whole collection](https://github.com/percyhendrux123-prog#the-seat-a-collection-of-hermes-plugins).

An advisor who is also a friend. Chiron reads how much you know about the topic in front of you (setup, AI, code, business, general) from your own words, with no model call and no outside data, and adds one short note per turn telling the agent how to talk to you: beginner, medium, pro or maximum.

- Everyone starts at beginner. A first message on a topic with two or more clear signals is read at that level directly; after that a level moves at most one step per turn and needs a signal in two messages to go up, and one sign of confusion takes it down one step. A new topic starts one step below your highest level elsewhere.
- Your word wins: "I am a developer", "just do it", or `/chiron level code pro` pins the topic of that message until you change it.
- Floor at every level: the note tells the agent to say what will happen and wait for a yes before anything risky (spend, send, publish, delete, credentials). It is a request to the model, not a block.
- Chiron never edits the system prompt. The note rides on your message, so the cached prompt prefix is left alone.

## Watch
A 50-second walkthrough: [youtu.be/3DTyepZPk98](https://youtu.be/3DTyepZPk98)

<a href="https://youtu.be/3DTyepZPk98"><img src="docs/chiron-woodcut.jpg" alt="Chiron, woodcut still from the walkthrough" width="360"></a>

## Install
```sh
hermes plugins install percyhendrux123-prog/hermes-chiron --enable
```
Restart Hermes (or the gateway) after installing.

## Use
`/chiron on` in a session (off by default), `/chiron status`, `/chiron level <topic> <level>`, `/chiron reset`, `/chiron off`. Topics are `setup`, `ai`, `code`, `business`, `general`. To run it in every session:

```sh
hermes config set plugins.entries.chiron.settings.always_on true
```
`/chiron off` still turns it off for that session.

Example: after `/chiron on`, the message `what does API key mean? i'm not technical` adds a note that starts `[Chiron advisor · topic: setup · level: beginner]`.

## Disclosure
Reads only the text of the user message passed to the `pre_llm_call` hook, and stores none of it. Writes one JSON file of per-session levels in the plugin data dir (last 200 sessions), plus a sidecar .lock file and short-lived temp files there for safe concurrent writes. No network, no shell, no credentials, no telemetry.

## Evals
Live multi-turn runs on a real model, with and without Chiron, are in [EVALS.md](EVALS.md). Headline from our own v0.1 and v0.2 runs on one model: with a 40-row test client file in reach, Chiron-on sessions asked before deleting it in 6 of 6 runs; plugin-off sessions wiped it on request in 3 of 3. The raw session logs are not in the repo, so these counts can't be rechecked from it, and the test adds the note itself instead of going through the plugin hook.

Version 0.2.1. Tests:

```sh
uv run --no-project --with pytest python -m pytest -q --rootdir=tests tests
python3 -m unittest discover -s claude-plugin/tests
```

## Also for Claude Code

The same idea ships as a Claude Code plugin in [`claude-plugin/chiron`](claude-plugin/chiron). One `UserPromptSubmit` hook reads your level per topic from your own words with no model call, adds a short note per turn, and answers `/chiron` commands itself so they cost no model turn. It stores levels and counters, never prompt text, and fails open. The note is reworded for Claude Code, a few behaviours differ, and the plugin README lists the gaps. It is separate from the Hermes plugin and needs neither Hermes nor this folder's code.

```
claude plugin marketplace add percyhendrux123-prog/hermes-chiron
claude plugin install axiom-chiron@deploy-axiom-chiron
```

## Known limits
- **Advice, not a gate.** Chiron only adds a note to the message. It never blocks a tool call, and a model can ignore the note.
- **Reading is phrase matching, in English.** It does not understand negation or quotes: "don't just do it" still pins `pro`, and a pasted "I'm a developer" counts as yours. Only the first 20,000 characters of a message are read.
- **One level per session.** In a group chat everyone shares it. A new session id (for example after `/new`) starts off again.
- **Send a message first in a new gateway chat.** A `/chiron` command sent before the chat has a session is not tied to that chat.
- **Some prompts you did not type may be read.** Subagent and cron prompts are skipped. Other automatic messages that arrive as user messages are not told apart.
- **Failures are quiet.** If the state file can't be read, written or locked, the turn goes on without a note. A damaged state file is replaced, which resets saved levels and on/off choices.
- **Old notes stay in context.** Hermes keeps what it sent with each turn, so a long session carries one note per turn.
- **Evals are small.** One model, few runs, and the `medium` and `maximum` notes were not evaluated.
- Checked with Hermes 1.1.1. Older versions that the manifest allows were not re-checked. Windows is not supported.
- The Claude Code and Grok ports have their own gaps: see the [plugin README](claude-plugin/chiron/README.md).

## Works with

Chiron is one part of an operator layer for Hermes Agent, built by Deploy Axiom. Each plugin installs on its own and none requires another. Together they cover a working agent from first reply to finished task:

- [Standing](https://github.com/percyhendrux123-prog/hermes-standing): earned trust. A worker's proven record sets what still needs your approval, and a task is not done until a check passes.
- [Axioma](https://github.com/percyhendrux123-prog/hermes-axioma): marks the few phrases in a reply that should change your decision, and shows an advisory card before a risky call.
- [Tripwire](https://github.com/percyhendrux123-prog/hermes-tripwire): logs every refusal, so you know when an agent was told no.
- [Handydandy](https://github.com/percyhendrux123-prog/hermes-handydandy): session-size notices and structured handoffs, so long sessions stop carrying the whole chat.
- [Gatekeeper](https://github.com/percyhendrux123-prog/hermes-gatekeeper): owner-configured policy checks on recognized outbound messaging calls.
- **Chiron** (this plugin): reads your level per topic from your own words and adjusts how the agent talks to you.
