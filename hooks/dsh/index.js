// mee-know plugin for DeepSeek Harness (DSH): put the context block in front
// of the model.
//
// On every llm/stream call the plugin takes the last user message, calls
// `mee-know context "<text>"` with a 25 s timeout and prepends a system
// message with the block. It never throws and never blocks: if the CLI
// fails or times out, the turn continues with the messages unchanged.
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
const HERE = dirname(fileURLToPath(import.meta.url));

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

function block(prompt) {
  try {
    const output = execFileSync(bin(), ["context", prompt], {
      encoding: "utf8",
      timeout: TIMEOUT_MS,
      maxBuffer: MAX_BUFFER,
      stdio: ["ignore", "pipe", "ignore"],
    });
    return String(output || "").trim();
  } catch {
    return "";
  }
}

export function apply(ctx) {
  if (!ctx || typeof ctx.on !== "function") return undefined;
  return ctx.on(
    "llm/stream",
    (options, next) => {
      let next_options = options;
      try {
        const messages = Array.isArray(options?.messages) ? options.messages : [];
        const prompt = lastUser(messages);
        if (prompt) {
          const context = block(prompt);
          if (context) {
            next_options = { ...options, messages: [{ role: "system", content: context }, ...messages] };
          }
        }
      } catch {
        // A hook must never take the turn down with it.
      }
      return next(next_options);
    },
    { global: true },
  );
}

export default apply;
