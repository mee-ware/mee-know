<!-- Copy to .github/copilot-instructions.md, or put the rule in AGENTS.md / CLAUDE.md. -->
<!-- Zero-code fallback: relies on the agent following instructions, unlike the extension command. -->

# Project knowledge base (mee-know)

Before answering a question about this project, run:

    mee-know context -- "<the user's question>"

It prints a bounded block with the rules, areas, note map, recent status and
matching lines with `path:line`. Cite the file and date for any fact you use.
If the fact is not in the block, say you don't know; do not invent it, and do
not quote a note you did not see.

There is no MCP server and no search tool for mee-know: it is CLI-first because
tool definitions cost tokens on every message. `mee-know lint` checks the notes,
`mee-know status` shows the configuration, `mee-know briefing --write --file
AGENTS.md` refreshes this project's briefing between the MEE-KNOW markers.
