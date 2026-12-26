# Dev log: how this folder works

This folder is the complete, append-only record of work on this project across
coding-agent sessions (Claude Code, Codex and others). Long conversations get
summarized, and new sessions start cold. A summary always leaves things out, so
if something seems missing from memory or from `HANDOFF.md`, look here.

## The two files

**`HANDOFF.md`** (repo root) is a snapshot of where things stand and what to do
next. Each wrap-up overwrites it. That's safe because this folder keeps the
full history: if a new handoff drops something, the entry it came from is still
here. `HANDOFF.md` is a convenience; this folder is the record.

**`docs/dev-log/YYYY-MM-DD-NN.md`** (this folder) holds one file per work
session. NN goes up when there's more than one session in a day. **An entry is
never edited after the session it describes ends.** If it was wrong or
incomplete, a later entry corrects it and the old one stays as it was. That
rule is what keeps anything from being lost without a trace. `INDEX.md` lists
one line per entry and is append-only too.

**One exception:** if a secret (an API key, a token, a password) or a private
personal detail lands in an entry, it's removed in place and replaced with
`[redacted: what it was]`, and a newer entry says this was done. Git history
still has the old text, so treat anything that was pushed as exposed and
rotate it.

## What goes in an entry

A full account, written for a person or an agent who has to pick the work back
up. It isn't a transcript of the conversation.

- **What changed**, with file paths, so it can be found in the code.
- **Why**, when the diff doesn't show it: the bug that was fixed, the tradeoff
  that was chosen, what was measured instead of assumed.
- **What was decided**, including decisions that produced no code: a direction
  ruled out, a question answered, a constraint found.
- **What's still open**: bugs not fixed, paths not tested, and things put off
  on purpose, with the reason.
- **What was discussed but not settled.** A half-finished conversation that
  never produced a commit is the easiest context to lose.

## When to write one

At the end of a substantial session, not after every small fix. Only when the
person asks for it (`/wrap-up` in Claude Code, `$wrap-up` in Codex); the agent
never decides on its own that it's time.

## How this relates to the agent's memory

The agent's own cross-session memory, outside this repo, keeps facts,
preferences and decisions that apply to every project, and this folder doesn't
replace it. This folder is local to the project, tracked in git, and the full
record for this codebase. The memory should point here for detail instead of
copying it.
