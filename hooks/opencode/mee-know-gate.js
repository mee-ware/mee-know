// mee-know gate for OpenCode.
//
// OpenCode calls `tool.execute.before` before every tool. This plugin asks
// mee-know whether the session has searched the knowledge base; if not, the
// tool call fails with a short instruction. It also resets the gate on every
// new user message and exports the session id to the shell.
//
// Install: copy this file to ~/.config/opencode/plugin/mee-know-gate.js
// and make sure `mee-know` is on PATH (or set MEE_KNOW_BIN).
import { spawnSync } from "node:child_process";

const BIN = process.env.MEE_KNOW_BIN || "mee-know";
const GATED = new Set(["bash", "write", "edit", "multiedit"]);

function run(args, blocking) {
  const result = spawnSync(BIN, args, {
    encoding: "utf8",
    timeout: 15000,
    env: process.env,
  });
  if (result.error) {
    if (blocking) throw new Error(`mee-know: ${result.error.message}`);
    return;
  }
  if (result.status === 2) {
    const reason = (result.stderr || result.stdout || "blocked by mee-know").trim();
    if (blocking) throw new Error(reason);
  }
}

function session(input) {
  return input?.sessionID || "default";
}

export const MeeKnowGate = async () => ({
  "chat.message": async (input) => {
    run(["prompt", "--session", session(input)], false);
  },

  "shell.env": async (input, output) => {
    output.env = output.env || {};
    output.env.MEE_KNOW_SESSION = session(input);
  },

  "tool.execute.before": async (input) => {
    if (!GATED.has(input.tool)) return;
    run(["gate", "--session", session(input), "--tool", input.tool], true);
  },
});
