// mee-know per OpenCode V2 (2.3.x, quella dentro OpenMausBot).
//
// V2 legge solo il default export con id e setup, e i ganci si registrano
// dentro setup. Per mettere la knowledge base davanti al modello si usa
// l'hook `prompt`, che gira prima che il messaggio entri, e si aggiunge un
// messaggio sintetico: V2 non ha piu' parti sintetiche dentro il prompt.
//
// Install: copia questa cartella in <config>/plugins/mee-know/ (V2 legge le
// cartelle, non i file singoli). Non lancia niente se il comando manca.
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
          // un gancio non deve mai far cadere il turno
        }
      });
    } catch {
      // host senza session.hook: plugin inerte
    }
  },
};
