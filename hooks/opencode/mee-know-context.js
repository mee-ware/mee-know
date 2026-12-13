// mee-know plugin for OpenCode: put the context block in front of the model.
//
// On every user message the plugin joins the text parts, calls
// `mee-know context "<text>"` with a 25 s timeout and appends the block as
// one more text part. It never throws: if the CLI fails or times out, the
// message is sent unchanged.
//
// Install: copy this file to ~/.config/opencode/plugin/mee-know-context.js
// (see hooks/README.md). The CLI is found through MEE_KNOW_BIN, then next to
// the checkout (../../bin/mee-know), then on PATH.
import { spawnSync } from "node:child_process";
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

function textOf(parts) {
  return (Array.isArray(parts) ? parts : [])
    .filter((part) => part && part.type === "text" && typeof part.text === "string")
    .map((part) => part.text)
    .join("\n")
    .trim();
}

function block(prompt) {
  const result = spawnSync(bin(), ["context", prompt], {
    encoding: "utf8",
    timeout: TIMEOUT_MS,
    maxBuffer: MAX_BUFFER,
  });
  if (result.error || result.status !== 0) return "";
  return String(result.stdout || "").trim();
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

// OpenCode 2.3.2 (quella dentro OpenMausBot) vuole un default export con id e
// setup/effect; le versioni precedenti leggevano un export nominato che
// restituisce gli handlers. Teniamo tutte e due le forme: chi carica l'una
// ignora l'altra, e nessuna delle due fa fallire il caricamento.
export default {
  id: "mee-know",
  async setup() {
    return MeeKnowContext();
  },
};
