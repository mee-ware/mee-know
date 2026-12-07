# Credits

mee-know is a thin client and a gate. The heavy lifting belongs to other
projects; these are the ones that matter.

## Agent Memory

- **Project:** Agent Memory
- **Author:** Rohit Ghumare
- **License:** Apache-2.0
- **Repository:** https://github.com/rohitg00/agentmemory
- **Used for:** storage and semantic search of the knowledge base.
- **What mee-know changes:** it provides a small CLI that calls the
  `/agentmemory/remember` and `/agentmemory/smart-search` endpoints, and a
  deterministic gate around tool calls. mee-know does not include or modify
  Agent Memory's source.

## Qwen3-Embedding-0.6B

- **Project:** Qwen3-Embedding-0.6B
- **Author:** Qwen (Alibaba)
- **License:** Apache-2.0
- **Model card:** https://huggingface.co/Qwen/Qwen3-Embedding-0.6B
- **Used for:** the recommended local embedding model (1024 dimensions in the
  reference setup).

## OpenCode

- **Project:** OpenCode
- **License:** see the upstream repository
- **Repository:** https://github.com/anomalyco/opencode
- **Used for:** the plugin API (`chat.message`, `shell.env`,
  `tool.execute.before`) that runs the gate.

## Python

The `mee-know` CLI uses only the Python standard library.
