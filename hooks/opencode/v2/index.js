// mee-know for OpenCode V2 (2.3.x, the one inside OpenMausBot).
//
// V2 reads only the default export with an id and a setup function, and hooks
// are registered inside setup. To put the knowledge base in front of the model
// it uses the `prompt` hook, which runs before the message enters, and adds a
// synthetic message: V2 no longer has synthetic parts inside the prompt.
//
// Install: copy this folder to <config>/plugins/mee-know/ (V2 reads folders,
// not single files). It does nothing when the command is missing.
import { spawnSync } from "node:child_process";
import { existsSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const TIMEOUT_MS = 25000;
const MAX_BUFFER = 8 * 1024 * 1024;
const HERE = dirname(fileURLToPath(import.meta.url));

function bin() {
  if (process.env.MEE_KNOW_BIN) return process.env.MEE_KNOW_BIN;
  const local = resolve(HERE, "..", "..", "..", "bin", "mee-know");
  return existsSync(local) ? local : "mee-know";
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
          // synthetic arriva prima del prompt, senza avviare un turno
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
      // host senza session.hook: plugin inerte
    }
  },
};
