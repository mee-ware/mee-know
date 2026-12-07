# mee-know

**The proactive knowledge base for coding agents.**

Most "agent memory" is a folder of notes the model may read. mee-know is a
knowledge base that acts before the model writes: a deterministic gate blocks
the tool call until the agent has searched the project and the local index.

- Local-first: markdown in, local vector index out.
- No LLM call for indexing or retrieval; embeddings run on your machine.
- Deterministic: the gate is a state file, not a polite request in a prompt.
- Small: one CLI, one OpenCode plugin, one example memory folder.

## The problem

Adding another rule to `CLAUDE.md` is not memory. It is a suggestion the model
can nod at, spend tokens to read, and ignore. You pay for the reading, then pay
again to argue with the model, and the same bug comes back.

The missing piece is not a better prompt. It is a gate: before an agent edits
code, it must have searched what the project already knows.

## How it works

```
markdown files ──► mee-know index ──► Agent Memory (local vector DB)
                                              │
user message ──► gate: pending                │
                    │                         │
                    └── mee-know search ◄─────┘
                              │
                        gate: ready
                              │
                     write / edit / bash
```

1. `mee-know index` sends markdown chunks to an
   [Agent Memory](https://github.com/rohitg00/agentmemory) service.
2. The OpenCode plugin resets a per-session gate on every user message.
3. Before `write`, `edit`, `multiedit` or `bash`, the plugin calls
   `mee-know gate`. If the session has not searched, the tool call fails with
   a short instruction.
4. `mee-know search "words"` queries the index and marks the session ready.

The gate is intentionally local and boring: a JSON file per session. It does
not call a model, and it does not need one.

## Quick start

Requirements: Python 3.10+, Node.js 20+, and an Agent Memory service with a
local embedding model. The reference setup uses
[Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B)
(0.6B parameters, Apache-2.0) through an OpenAI-compatible endpoint.

```bash
git clone https://github.com/your-org/mee-know.git
cd mee-know
chmod +x bin/mee-know
export PATH="$PWD/bin:$PATH"

# Terminal 1: Agent Memory, with its embedding endpoint configured
npx -y @agentmemory/agentmemory@latest --data-dir "$HOME/.agentmemory/mee-know"

# Terminal 2
export MEE_KNOW_URL="http://127.0.0.1:3111"
export MEE_KNOW_SECRET_FILE="$HOME/.agentmemory/secret"

mee-know status
mee-know index examples/memory
mee-know search "how should a booking flow handle an empty state"
```

### OpenCode gate

Copy the plugin into the global OpenCode plugin folder:

```bash
mkdir -p "$HOME/.config/opencode/plugin"
cp hooks/opencode/mee-know-gate.js "$HOME/.config/opencode/plugin/"
```

OpenCode loads it on the next session. If `mee-know` is not on `PATH`, set
`MEE_KNOW_BIN` to its absolute path.

## Commands

| Command | What it does |
| --- | --- |
| `mee-know index <path>` | Index every `.md` file under a folder. |
| `mee-know search "<query>"` | Search the local index and unlock the gate. |
| `mee-know gate` | Exit 2 until the session has searched. |
| `mee-know prompt` | Reset the gate for a new user message. |
| `mee-know mark` | Mark the current session as searched. |
| `mee-know status` | Check that Agent Memory is reachable. |

All commands accept `--session`; the plugin exports `MEE_KNOW_SESSION` to the
shell, so a normal `mee-know search` inside the agent unlocks the right session.

## What it is not

- Not a model. It does not reason, summarize or rewrite your notes.
- Not a cloud service. Your notes and vectors stay on the machine.
- Not a replacement for Agent Memory. It is a thin client and a gate on top of
  it; Agent Memory does the storage and search.
- Not a promise of "zero bugs". It removes blind edits and repeated searches,
  which is measurable; it does not replace tests.

## Credits

See [CREDITS.md](CREDITS.md). mee-know would not exist without Agent Memory and
Qwen3-Embedding; both are Apache-2.0.

## License

MIT for mee-know's own code. Upstream dependencies keep their own licenses.
