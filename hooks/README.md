# mee-know hooks — install and optionality

Thin adapters for Claude Code, Codex, OpenCode (v1 and v2) and DeepSeek Harness
(DSH), one job: before the model answers, run `mee-know context -- "<prompt>"`
and put the returned block in front of it. The hooks only ever *add context*;
none of them can block a tool call. The blocking gate (`mee-know gate`) is a
separate, opt-in feature (see `README.md`).

Every hook is optional. If you install none, `mee-know` still works by hand.
Each one is silent when something goes wrong: CLI missing, non-zero exit, empty
output or timeout (40 s for Claude Code and Codex, 25 s for OpenCode and DSH)
leaves the turn exactly as it was.

## The installer (recommended)

```bash
python3 scripts/install.py --dry-run    # print what it would write
python3 scripts/install.py              # copy the hooks for the agents it finds
python3 scripts/install.py --check      # compare installed files, exit 1 on drift
python3 scripts/install.py --only-cli   # link the command, no hooks
python3 scripts/install.py --skill      # Agent Skill for VS Code Copilot (CLI-first)
python3 scripts/install.py --vscode     # VS Code CLI extension, no MCP server
python3 scripts/install.py --selftest   # run the CLI on examples/
```

`scripts/install.sh` and `./installa.sh` are wrappers around the same file
(`installa.sh` keeps its Italian flags: `--dry-run`, `--solo-cli`, `--prova`,
`--note DIR`, `--stato FILE`). One manifest, one installer:

| agent | source | installed to |
| --- | --- | --- |
| Claude Code | `hooks/claude-code/kb-context.py` | `~/.claude/hooks/kb-context.py` |
| Claude Code | `hooks/claude-code/controlla-simili.py` | `~/.claude/hooks/controlla-simili.py` |
| Codex | `hooks/codex/kb-context.py` | `~/.codex/hooks/kb-context.py` |
| OpenCode v1 | `hooks/opencode/v1/mee-know-context.js` | `~/.config/opencode/plugin/mee-know-context.js` |
| OpenCode v2 | `hooks/opencode/v2/index.js` | `~/.config/opencode/plugins/mee-know/index.js` |
| DSH | `hooks/dsh/index.js` | `~/.dsh/plugins/mee-know/index.js` |

A host whose folder does not exist is skipped. An existing file is copied to
`<name>.bak-<timestamp>` before it is replaced, and a file that already matches
is left alone. `hooks/optional/` is **not** in the manifest.

## Where the CLI is found

The hooks do not hard-code paths. In order:

1. `MEE_KNOW_BIN` — absolute path to the `mee-know` executable, if set.
2. `bin/mee-know` inside this checkout, found relative to the hook file.
3. `mee-know` on `PATH`.

On Windows the Python hooks run that launcher through the current interpreter
(an extensionless script cannot be exec'd there), and the JavaScript hooks go
through `python` — override it with `MEE_KNOW_PYTHON` if your interpreter has
another name.

The knowledge base itself is configured with the environment variables from
`README.md` (`MEE_KNOW_DIR`, `MEE_KNOW_STATUS`, `MEE_KNOW_STATE`, …). The hooks
inherit them from the agent that runs them, so set them where the agent starts,
not only in an interactive shell — or write them once into
`~/.config/mee-know/env`, which the CLI reads on every run.

The hooks cap their output at `MEE_KNOW_MAX_BYTES` (7500 by default), the same
number the engine uses, and cut at a line boundary with a marker line. The engine
therefore trims first: its block already says what was left out.

## Dash prompts, stdin, and why `--` is there

Every adapter calls the CLI as `mee-know context -- "<prompt>"`. Without the
`--`, a prompt that starts with a dash was parsed as a flag: `context "-h"` and
`context "--json"` printed `argparse` help instead of a block, and the model got
nothing. With `--`, the prompt is always the question. `mee-know context` with no
argument at all reads the question from stdin, which is what the Claude Code and
Codex hooks could use instead of argv if a prompt ever gets very long.

## Claude Code

The installer copies the file; register it once in `~/.claude/settings.json`
under `hooks.UserPromptSubmit`:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$HOME/.claude/hooks/kb-context.py\"",
            "timeout": 45
          }
        ]
      }
    ]
  }
}
```

Manual install, if you prefer:

```bash
mkdir -p "$HOME/.claude/hooks"
cp hooks/claude-code/kb-context.py "$HOME/.claude/hooks/kb-context.py"
```

## Codex

The file is the same code under a different path. The installer copies it;
register it in `~/.codex/hooks.json`:

```json
{
  "hooks": {
    "UserPromptSubmit": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$HOME/.codex/hooks/kb-context.py\"",
            "timeout": 45
          }
        ]
      }
    ]
  }
}
```

Keep the `hooks.UserPrompt*` entries you already have: merge, do not replace the
file.

## OpenCode

Two generations, two shapes:

- **v1** (`~/.config/opencode/plugin/mee-know-context.js`): a plugin file. On
  every message it joins the text parts, runs the CLI and appends the block as
  one more `text` part.
- **v2** (OpenCode 2.3.x, the one inside OpenMausBot,
  `~/.config/opencode/plugins/mee-know/index.js`): V2 reads *folders*, and hooks
  are registered inside `setup()`. It uses the `prompt` hook and adds the block
  as a synthetic message before the turn starts.

OpenCode loads them on the next session. Nothing to register. If `mee-know` is
not on `PATH`, set `MEE_KNOW_BIN`.

## DeepSeek Harness (DSH)

DSH loads every plugin folder in `~/.dsh/plugins/`. The installer copies the
folder; a symlink also works and keeps the checkout-relative `bin/mee-know`
alive:

```bash
ln -s "$PWD/hooks/dsh" "$HOME/.dsh/plugins/mee-know"
```

The plugin prepends one `system` message with the block to every `llm/stream`
call. Restart DSH (or the plugin host) after adding it.

## Freehand

Freehand runs prompt hooks and also runs the Claude Code hooks bridge
(`~/.freehand/hooks/freehand-claude.py`), so the Claude Code hook above works
there as well. If you use its own `~/bin/kb-context` prompt builder, point that
file at the CLI and keep the `--`:

    #!/bin/sh
    exec python3 /path/to/mee-know/bin/mee-know context -- "$@"

## Checking that it works

```bash
echo '{"prompt":"booking deposit"}' \
  | MEE_KNOW_DIR=examples/memory MEE_KNOW_STATE=/tmp/mee-know-prova \
    python3 hooks/claude-code/kb-context.py
```

A healthy run prints `{"hookSpecificOutput": {...}}` with a non-empty
`additionalContext` of at most `MEE_KNOW_MAX_BYTES` bytes (7500 by default). Any
other outcome — no output, `python3` errors — means the knowledge base or the
CLI path is wrong, not that the turn is broken: the agent keeps going without the
block. `scripts/check.sh` runs the same checks in the test suite.

## Contradictions (optional, Claude Code)

`controlla-simili.py` is a PostToolUse hook: after Write or Edit on a markdown
note it runs `mee-know conflicts -- <file>` and adds the list of similar notes as
additionalContext, so the model can mark the old note superseded if the new one
contradicts it. It never blocks; it is installed by default because it is local
and read-only.

```json
{
  "hooks": {
    "PostToolUse": [
      {
        "matcher": "Edit|Write|MultiEdit",
        "hooks": [
          {
            "type": "command",
            "command": "python3 \"$HOME/.claude/hooks/controlla-simili.py\"",
            "timeout": 35
          }
        ]
      }
    ]
  }
}
```

## The optional Stop hook: the only egress

`hooks/optional/cattura-note.py` turns a finished exchange into notes. At the end
of a turn it takes the last user message and the last assistant reply from the
transcript, sends both to the **Groq API** (`https://api.groq.com`, model
`openai/gpt-oss-120b`) and, if the model finds a durable fact, rule, decision or
procedure, writes up to two markdown notes into `MEE_KNOW_DIR`.

That is the only part of mee-know that sends private conversation text off the
machine, so:

- it is **not installed** by `scripts/install.py`: `hooks/optional/` is not in
  its manifest;
- it has no default paths and no hidden credentials: it needs `GROQ_API_KEY` (or
  `GROQ_KEY_FILE`, default `~/.config/mee-know/groq.key`) and `MEE_KNOW_DIR`, and
  refuses to guess the notes folder;
- it never blocks and never raises: the turn ends as it would have.

Install it yourself, only if you accept the egress:

```bash
mkdir -p "$HOME/.claude/hooks"
cp hooks/optional/cattura-note.py "$HOME/.claude/hooks/cattura-note.py"
```

Nothing else in this repository talks to a service. The embedding endpoint
defaults to `127.0.0.1`; `ingest` needs `MEE_KNOW_CHAT_URL` to be set before it
does anything.
