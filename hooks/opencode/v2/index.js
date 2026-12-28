// mee-know for OpenCode V2 (2.3.x, the one inside OpenMausBot).
//
// V2 reads only the default export with an id and a setup function, and hooks
// are registered inside setup. To put the knowledge base in front of the model
// it uses the `prompt` hook, which runs before the message enters, and adds a
// synthetic message: V2 no longer has synthetic parts inside the prompt.
//
// The block is cut to MEE_KNOW_MAX_BYTES (7500 by default) on a line boundary,
// the same budget the engine enforces. Install: copy this folder to
// <config>/plugins/mee-know/ (V2 reads folders, not single files). It does
// nothing when the command is missing.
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
  const { file, args } = command(prompt);
  const result = spawnSync(file, args, {
    encoding: "utf8",
    timeout: TIMEOUT_MS,
    maxBuffer: MAX_BUFFER,
  });
  if (result.error || result.status !== 0) return "";
  return capText(String(result.stdout || "").trim());
}

export default {
  id: "mee-know",
  async setup(ctx) {
    try {
      await ctx.session.hook("prompt", async (event) => {
        try {
          const text = String(event?.prompt?.text || "").trim();
          if (!text) return;
          const context = block(text);
          if (!context) return;
          // synthetic arrives before the prompt, without starting a turn
          await ctx.session.synthetic({
            sessionID: event.sessionID,
            text: context,
            delivery: event.delivery,
            resume: false,
          });
        } catch {
          // a hook must never take the turn down with it
        }
      });
    } catch {
      // host without session.hook: plugin inert
    }
  },
};
