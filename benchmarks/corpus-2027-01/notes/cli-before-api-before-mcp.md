---
title: Command line first, then API, then MCP
description: To save tokens the tool order is the local command line, then a direct API call with a short reply, and the connector last.
aliases: [CLI, API, MCP, token saving, tool order, connector]
---

# Command line first, then API, then MCP

- To save tokens the order of tools is: first the command line (local commands and tools), then a direct API call (a script whose reply is filtered and short), and last the connector (MCP), only when the first two are missing.
- When two versions of the same tool exist, one on the command line and one as a connector, use only the command line: connectors consume tokens.
- Turn off usage statistics flags of command-line tools where the vendor offers them.

Why: tokens are paid by the owner, and a command line adds no fixed context and returns shorter output than a connector.
