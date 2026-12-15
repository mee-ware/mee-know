---
title: Read the token limit before calling a model API
description: A reasoning model can burn the whole max_tokens in thinking and return an empty answer.
aliases: [token limit, max_tokens, reasoning, thinking, api, model]
trigger: deepseek|openrouter|fusion|max_tokens|reasoning|thinking|llm|claude|gpt|gemini|qwen|mistral
---

# Read the token limit before calling a model API

A model with thinking on can spend every max_tokens it was given on reasoning
and return an empty message. Before calling any API: read the model card, turn
thinking off, or raise the cap and check usage and reasoning_tokens. Never
retry the same call unchanged.
