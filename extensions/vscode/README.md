# mee-know for VS Code — CLI, not MCP

A tiny VS Code extension that puts the local markdown base in front of chat by
running the `mee-know` CLI. **No MCP server, no language-model tool, no chat
participant, no npm dependency, no build step.** Tool definitions cost tokens
on every message; here the only permanent cost is the extension's commands.

## What VS Code can and cannot do (verified against the 2026 docs)

- VS Code has **no pre-answer hook API** for Copilot chat comparable to Claude
  Code's `UserPromptSubmit`. An extension cannot silently inject context into
  a request the model is about to answer.
- The **Chat Participant API is deprecated** (VS Code docs, 18/11/2026) and
  *not supported in the Copilot harness*; its suggested replacement is an agent
  plugin with skills **and an MCP server**, which this project deliberately
  does not adopt.
- What does work: an extension **command** runs the CLI via `child_process`,
  then calls `workbench.action.chat.open` with the block prefilled in the chat
  input. The block is in the request the model sees, with zero tool definitions.
  `workbench.action.chat.open` accepts `{ query, isPartialQuery }`.
- VS Code 1.109+ reads `AGENTS.md` at the workspace root (setting
  `chat.useAgentsMdFile`) and supports the `chatSkills` contribution point, so
  `mee-know briefing` and the shipped `SKILL.md` work without any extension.

So this extension is a **one-keystroke adapter**, not a hidden hook. It is
deterministic and CLI-first; the honest limitation is that you invoke the
command (or use the zero-code fallback below) instead of it being automatic.

## Commands

| Command | What it does |
| --- | --- |
| `mee-know: Open chat with context for a question` | Asks for the question, runs `mee-know context -- "<question>"`, opens chat with the capped block prefilled (`isPartialQuery: true`, so you can still edit). |
| `mee-know: Show the context block in an editor` | Same CLI call, shows the block as an untitled markdown document. |
| `mee-know: Refresh the briefing in the instructions file` | Runs `mee-know briefing --write --file <file>` on `mee-know.instructionsFile`. |
| `mee-know: Show status` | Runs `mee-know status` and shows it in the **mee-know** output channel. |

The shipped `skills/mee-know/SKILL.md` is registered through `chatSkills`, so
Copilot can load the CLI instructions on demand. It is a byte-for-byte copy of
`skills/mee-know/SKILL.md` at the repository root (a test enforces the sync).

## Install

Requirements: a working `mee-know` CLI (`python3 scripts/install.py`, or
`PATH="$PWD/bin:$PATH"`), VS Code 1.109+ and `MEE_KNOW_DIR` set where VS Code
starts (or in `~/.config/mee-know/env`, which the CLI reads on every run).

```bash
python3 scripts/install.py --vscode     # copies the extension folder
python3 scripts/install.py --skill      # optional: ~/.copilot/skills/mee-know/
# then "Developer: Reload Window"
```

Or, with no packaging tool at all:

```bash
mkdir -p ~/.vscode/extensions/mee-ware.mee-know-0.1.0
cp -R extensions/vscode/* ~/.vscode/extensions/mee-ware.mee-know-0.1.0/
```

Or package a `.vsix` with `npx @vscode/vsce package` from this folder and use
`code --install-extension <file>.vsix`. `vsce` is a developer tool only: the
extension itself has no dependencies.

Settings: `mee-know.cliPath` (empty = `MEE_KNOW_BIN` → `bin/mee-know` in the
checkout → `PATH`), `mee-know.maxBytes` (7500, same cap as the CLI and hooks),
`mee-know.timeoutMs` (10000), `mee-know.instructionsFile` (`AGENTS.md`).

The CLI is spawned with `shell: false`, stdout is capped at a line boundary,
the process is killed at the timeout, and every failure resolves to an empty
block: a missing CLI or a dead embedding endpoint never breaks the turn.

## Zero-code fallback (no extension at all)

Copy `examples/copilot-instructions.md` to `.github/copilot-instructions.md`
(or put the same rule in `AGENTS.md` / `CLAUDE.md`), and optionally
`examples/tasks.json` to `.vscode/tasks.json`. The instructions file tells the
agent to run `mee-know context -- "<question>"` before answering; the task
writes the block to `.vscode/mee-know-context.md` for manual attachment.

This fallback depends on the agent following the instructions, so it is **less
reliable** than a hook or the extension command. It still uses zero tool
definitions and no MCP server. On VS Code, enable `chat.useAgentsMdFile` if
you use `AGENTS.md`; `AGENTS.md` is read automatically at the workspace root
with that setting enabled.
