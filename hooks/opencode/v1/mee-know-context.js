// mee-know plugin for OpenCode (v1): put the context block in front of the model.
//
// On every user message the plugin joins the text parts, calls
// `mee-know context -- "<text>"` with a 25 s timeout and appends the block as
// one more text part. The block is cut to MEE_KNOW_MAX_BYTES (7500 by default,
// the same budget the engine uses) at a line boundary. It never throws: if the
// CLI fails or times out, the message is sent unchanged.
//
// Install: copy this file to ~/.config/opencode/plugin/mee-know-context.js
// (see hooks/README.md). The CLI is found through MEE_KNOW_BIN, then next to
// the checkout (../../../bin/mee-know from this file), then on PATH.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const TIMEOUT_MS = 25000;
const MAX_BUFFER = 8 * 1024 * 1024;
const DEFAULT_CAP = 7500;
const HERE = dirname(fileURLToPath(import.meta.url));

function cap() {
  const value = Number.parseInt(process.env.MEE_KNOW_MAX_BYTES || "", 10);
  if (Number.isFinite(value)) return value > 0 ? value : 0;
  return DEFAULT_CAP;
}

function capText(text) {
  const limit = cap();
  if (!limit || Buffer.byteLength(text, "utf8") <= limit) return text;
  const marker = `... [mee-know: block cut at ${limit} bytes (MEE_KNOW_MAX_BYTES)]`;
  const room = limit - Buffer.byteLength(marker, "utf8") - 1;
  const kept = [];
  let used = 0;
  for (const line of text.split("\n")) {
    const size = Buffer.byteLength(line, "utf8") + 1;
    if (used + size > room) break;
    kept.push(line);
    used += size;
  }
  return `${kept.join("\n")}\n${marker}`;
}

function bin() {
  if (process.env.MEE_KNOW_BIN) return process.env.MEE_KNOW_BIN;
  const local = resolve(HERE, "..", "..", "..", "bin", "mee-know");
  return existsSync(local) ? local : "mee-know";
}

function textOf(parts) {
  return (Array.isArray(parts) ? parts : [])
    .filter((part) => part && part.type === "text" && typeof part.text === "string")
    .map((part) => part.text)
    .join("\n")
    .trim();
}

function command(prompt) {
  const cli = bin();
  // Windows cannot exec an extensionless script: go through the interpreter.
  if (process.platform === "win32" && !cli.toLowerCase().endsWith(".exe")) {
    return {
      file: process.env.MEE_KNOW_PYTHON || "python",
      args: [cli, "context", "--", prompt],
    };
  }
  return { file: cli, args: ["context", "--", prompt] };
}

function block(prompt) {
  // "--" ends the options: a prompt starting with a dash is a question, never a flag.
  const { file, args } = command(prompt);
  const result = spawnSync(file, args, {
    encoding: "utf8",
    timeout: TIMEOUT_MS,
    maxBuffer: MAX_BUFFER,
  });
  if (result.error || result.status !== 0) return "";
  return capText(String(result.stdout || "").trim());
}

export const MeeKnowContext = async () => ({
  "chat.message": async (_input, output) => {
    try {
      const prompt = textOf(output?.parts);
      if (!prompt) return;
      const context = block(prompt);
      if (!context) return;
      output.parts = Array.isArray(output?.parts)
        ? [...output.parts, { type: "text", text: context }]
        : [{ type: "text", text: context }];
    } catch {
      // A hook must never take the turn down with it.
    }
  },
});
