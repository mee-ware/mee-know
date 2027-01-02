# Launch texts (final)

Final versions from the OpenRouter Fusion review of the DeepSeek V4 Pro draft, 15/12/2026.

> **Archived copy, kept verbatim for provenance.** The numbers in these launch
> texts come from an early 8-question / 185-note run (and a 2,268-token
> benchmark block, 8,670 for the full note map); a "typical block" of about
> 1,600 tokens was that run's estimate. They are not the current measurements:
> `README.md` and `docs/TUTORIAL.md` report the later 112-question run and an
> average block of about 746 tokens. The two sets describe different runs, not
> a contradiction in one run. Do not quote the figures below as current.

## 1) awesome-claude-code (PR)

- [mee-know](https://github.com/mee-ware/mee-know) by [mee-ware](https://github.com/mee-ware) - Local markdown knowledge base. Before each answer, a hook injects your rules, note map, status and matching lines into context. Works with Claude Code, Codex, OpenCode and DeepSeek Harness. MIT, no API keys, no network calls at query time, optional local Qwen3 embeddings.

## 2) Reddit r/ClaudeAI

**Title:** I got tired of re-explaining my project to Claude Code every session, so I built a local fix (my own project, MIT)

**Body:**

Every new Claude Code session started from zero. I kept retyping the same decisions and the same rules.

So I built mee-know. Disclosure: it's my project. It's free and there's nothing to buy.

How it works:
- Your notes are plain markdown files in a folder.
- On every message, a hook searches them.
- Before the model answers, a short block goes into its context: your rules, a map of the notes, the current status and the lines that match.
- It works through hooks in Claude Code, Codex, OpenCode and DeepSeek Harness.

What I measured on my own 185 notes, with 8 test questions I wrote:
- Word search put the right note first 1 time out of 8.
- Local Qwen3 embeddings put it first 8 times out of 8.
- A typical block is about 1,600 tokens. That's 1.3% of the whole base.
- In the benchmark, the block was 2,268 tokens. Sending the full note map was 8,670.

8 questions is a small sample. Treat it as a signal, not proof.

What I learned:
- Word search alone is weak. Without embeddings this tool is much less useful.
- Injecting context doesn't force the model to use it. It makes it more likely.
- Each of the four hook APIs behaves differently. That took most of the work.

Install: `git clone` and then `./installa.sh`. No account, no API key. Team sharing is a git repo, so there's no per-seat plan.

Repo: https://github.com/mee-ware/mee-know
Docs and tutorial: https://mee-ware.com/mee-know/

I'd like feedback on the hooks and on how it behaves in your setup.

## 3) Show HN

**Title (73 characters):** Show HN: mee-know, so Claude Code stops forgetting your project decisions

**First comment:**

Every coding agent session started from zero for me. I kept re-explaining the same decisions.

mee-know keeps your notes as plain markdown. On every message, a hook injects a short block into the model's context before it answers. The block holds rules, a note map, status and matching lines. It works with Claude Code, Codex, OpenCode and DeepSeek Harness.

Word search works out of the box but is weak. Local Qwen3 embeddings are the accurate path. On 185 notes and 8 test questions, word search ranked the right note first 1 time and embeddings 8 times. The sample is small. In the benchmark the block was 2,268 tokens. The full note map was 8,670.

MIT. No keys. No network calls at query time.

The hard parts:
- four different hook APIs
- the OpenCode 2.3.x plugin shape
- reusing the block across turns
- measuring retrieval honestly

It adds context. It can't force the model to use it.

Feedback welcome, especially on the retrieval method.

## 4) dev.to

**Title:** Claude Code forgets what you told it. Here is how I put a local knowledge base in front of the model

**Intro:**

Every session starts from zero. A rule in CLAUDE.md gets read once, and then the conversation buries it. I built mee-know to put the right rules and notes next to every question instead. It's a local markdown knowledge base. A hook injects a short block into context before the model answers.

This post covers how it works and what I measured on my own 185 notes. Word search found the right note first in 1 of 8 test questions. Local Qwen3 embeddings found it in 8 of 8. A typical block is about 1,600 tokens, 1.3% of the base. I'll also cover what it can't do: it adds context, but it can't force the model to use it. And I'll cover what I'd change.

## 5) LinkedIn

I kept re-explaining the same decisions to my coding agents. Every session started from zero.

So I built mee-know.

Your notes stay as markdown on your disk. Before the model answers, a short block reaches it on every message: rules, note map, status and matching lines.

It works with Claude Code, Codex, OpenCode and DeepSeek Harness. It's free and MIT licensed, with no API keys and no cloud. Team sharing is a git repo.

What I measured on 185 notes and 8 test questions:
• Word search: right note first 1 time out of 8.
• Local Qwen3 embeddings: 8 out of 8.
• Benchmark block: 2,268 tokens, against 8,670 for the full note map.

It's a small test, and I'm sharing it as one.

https://github.com/mee-ware/mee-know

---

**Cosa ho cambiato e perché:** Tutte e due le bozze mettevano 1.600 accanto a 8.670, ma il benchmark che mi hai dato confronta 2.268 con 8.670. Ora 1.600 indica il blocco tipico e 2.268 quello del benchmark. Controlla che sia giusto. Ho corretto anche l'errore "5 hard parts" seguito da quattro voci. Ho scritto "8 test questions, small sample", perché su HN un 8/8 senza contesto viene attaccato subito. Ho scritto "no network calls at query time", perché git e il download del modello usano la rete.

Il titolo HN ora dice il dolore in 73 caratteri. Il post Reddit dichiara che il progetto è tuo, insegna qualcosa e mette i limiti in evidenza. Su dev.to ho tolto una contraddizione: la bozza diceva che CLAUDE.md "si può ignorare", ma vale anche per mee-know. Ho tolto "Proactive", che suonava da marketing, e ho spezzato le frasi lunghe.
