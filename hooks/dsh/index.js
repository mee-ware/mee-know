// mee-know plugin for DeepSeek Harness (DSH): put the context block in front
// of the model.
//
// On every llm/stream call the plugin takes the last user message, calls
// `mee-know context -- "<text>"` with a 25 s timeout and prepends a system
// message with the block, cut to MEE_KNOW_MAX_BYTES (7500 by default) at a line
// boundary. It never throws and never blocks: if the CLI fails or times out,
// the turn continues with the messages unchanged.
//
// Install: copy or symlink this folder to ~/.dsh/plugins/mee-know/ (see
// hooks/README.md). The CLI is found through MEE_KNOW_BIN, then next to the
// checkout (../../bin/mee-know), then on PATH.
import { execFileSync } from "node:child_process";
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
  const local = resolve(HERE, "..", "..", "bin", "mee-know");
  return existsSync(local) ? local : "mee-know";
}

function textOf(message) {
  if (!message) return "";
  if (typeof message.content === "string") return message.content.trim();
  if (Array.isArray(message.content)) {
    return message.content
      .map((part) => {
        if (typeof part === "string") return part;
        if (part && typeof part === "object" && typeof part.text === "string") return part.text;
        return "";
      })
      .join("\n")
      .trim();
  }
  return "";
}

function lastUser(messages) {
  if (!Array.isArray(messages)) return "";
  for (let i = messages.length - 1; i >= 0; i -= 1) {
    const message = messages[i];
    if (!message || message.role !== "user") continue;
    const text = textOf(message);
    if (text) return text;
  }
  return "";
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
  try {
    const { file, args } = command(prompt);
    const output = execFileSync(file, args, {
      encoding: "utf8",
      timeout: TIMEOUT_MS,
      maxBuffer: MAX_BUFFER,
      stdio: ["ignore", "pipe", "ignore"],
    });
    return capText(String(output || "").trim());
  } catch {
    return "";
  }
}

export function apply(ctx) {
  if (!ctx || typeof ctx.on !== "function") return undefined;
  return ctx.on(
    "llm/stream",
    (options, next) => {
      let nextOptions = options;
      try {
        const messages = Array.isArray(options?.messages) ? options.messages : [];
        const prompt = lastUser(messages);
        if (prompt) {
          const context = block(prompt);
          if (context) {
            nextOptions = { ...options, messages: [{ role: "system", content: context }, ...messages] };
          }
        }
      } catch {
        // A hook must never take the turn down with it.
      }
      return next(nextOptions);
    },
    { global: true },
  );
}

export default apply;
