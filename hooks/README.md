# mee-know hooks — install and optionality

Thin adapters for Claude Code, Codex, OpenCode, DeepSeek Harness and
Freehand, one job: before the model answers, run
`mee-know context "<prompt>"` and put the returned block in front of it.
The hooks only ever *add context*. None of them can block a tool call; the
blocking gate (`mee-know gate`) is a separate, opt-in feature (see
`README.md`).

Every hook is optional. If you install none, `mee-know` still works by hand.
Each one is silent when something goes wrong: CLI missing, non-zero exit,
empty output or timeout (40 s for Claude Code and Codex, 25 s for OpenCode,
DSH and Freehand) leaves the turn exactly as it was.

## Where the CLI is found

The hooks do not hard-code paths. In order:

1. `MEE_KNOW_BIN` — absolute path to the `mee-know` executable, if set.
2. `bin/mee-know` inside this checkout, found relative to the hook file.
3. `mee-know` on `PATH`.

The knowledge base itself is configured with the environment variables from
`README.md` (`MEE_KNOW_DIR`, `MEE_KNOW_STATUS`, `MEE_KNOW_STATE`, …). The
hooks inherit them from the agent that runs them, so set them where the agent
starts, not only in an interactive shell.

If you copy a hook instead of using the checkout, step 2 becomes
`$HOME/bin/mee-know`; either link the CLI there:

```bash
ln -s "$PWD/bin/mee-know" "$HOME/bin/mee-know"
```

or set `MEE_KNOW_BIN` in the agent's environment.

## Claude Code

Copy the file:

```bash
mkdir -p "$HOME/.claude/hooks"
cp hooks/claude-code/kb-context.py "$HOME/.claude/hooks/kb-context.py"
```

Add it to `$HOME/.claude/settings.json` under `hooks.UserPromptSubmit`:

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

## Codex

The file is the same code under a different path. Copy it:

```bash
mkdir -p "$HOME/.codex/hooks"
cp hooks/codex/kb-context.py "$HOME/.codex/hooks/kb-context.py"
```

Add it to `$HOME/.codex/hooks.json` under `hooks.UserPromptSubmit`:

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

Keep the `hooks.UserPrompt*` entries you already have: merge, do not replace
the file.

## OpenCode

Copy the plugin:

```bash
mkdir -p "$HOME/.config/opencode/plugin"
cp hooks/opencode/mee-know-context.js "$HOME/.config/opencode/plugin/mee-know-context.js"
```

OpenCode loads it on the next session. It appends the block to the message as
one more `text` part. If `mee-know` is not on `PATH`, set `MEE_KNOW_BIN`.

## DeepSeek Harness (DSH)

DSH loads every plugin folder in `$HOME/.dsh/plugins/`. Link the folder, so
the checkout-relative `bin/mee-know` keeps working:

```bash
ln -s "$PWD/hooks/dsh" "$HOME/.dsh/plugins/mee-know"
```

A plain copy also works, but then the CLI must be on `PATH` or in
`MEE_KNOW_BIN`. Restart DSH (or the plugin host) after adding it. The plugin
prepends one `system` message with the block to every `llm/stream` call.

## Checking that it works

Claude Code and Codex hooks read one JSON object from stdin and print one
JSON object:

```bash
echo '{"prompt":"booking deposit"}' \
  | MEE_KNOW_DIR=examples/memory MEE_KNOW_STATE=/tmp/mee-know-prova \
    python3 hooks/claude-code/kb-context.py
```

A healthy run prints `{"hookSpecificOutput": {...}}` with a non-empty
`additionalContext` (at most 8000 characters). Any other outcome — no output,
`python3` errors — means the knowledge base or the CLI path is wrong, not that
the turn is broken: the agent keeps going without the block.

## Freehand

Freehand runs prompt hooks: its message hook `~/.freehand/hooks/user-prompt.py`
prepends the block before the user message, and its prompt builder calls
`~/bin/kb-context`. Point that file at the CLI:

    #!/bin/sh
    exec python3 /path/to/mee-know/bin/mee-know context "$@"

Freehand also runs the Claude Code hooks bridge
(`~/.freehand/hooks/freehand-claude.py`), so the Claude Code hook above works
there as well. No `AGENTS.md` instruction is needed.


## Contradictions (optional, Claude Code)

`controlla-simili.py` is a PostToolUse hook: after Write or Edit on a markdown
note it runs `mee-know conflicts <file>` and adds the list of similar notes as
additionalContext, so the model can mark the old note superseded if the new one
contradicts it. It never blocks.

```bash
cp hooks/claude-code/controlla-simili.py "$HOME/.claude/hooks/controlla-simili.py"
```

Add it to `$HOME/.claude/settings.json` under `hooks.PostToolUse` with the
matcher `Edit|Write|MultiEdit`:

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

## cattura-note.py (Stop, 22/12/2026)

`cattura-note.py` is a Stop hook: at the end of each turn it reads the last
user message and the last assistant reply from the transcript, asks a free
model (Groq `openai/gpt-oss-120b`, key in `~/.groq-key`) for durable facts,
rules, decisions or procedures, and writes up to two markdown notes into
`MEE_KNOW_DIR` (frontmatter `name`, `description`, `metadata.cattura: automatica`).
It skips notes that already exist or look too similar, never blocks and never
raises, and keeps a fingerprint per session under `MEE_KNOW_STATE/cattura-note`
so the same exchange is not written twice.

    cp hooks/claude-code/cattura-note.py "$HOME/.claude/hooks/cattura-note.py"

It is called by the Stop wrapper (`stop-unico.py` in this machine) so it runs
on Claude Code and on every engine bridged to the same Stop hooks.
