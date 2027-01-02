// mee-know for VS Code: a CLI adapter, not an MCP server.
//
// VS Code has no "before the model answers" hook API for Copilot chat, and the
// Chat Participant API is deprecated (Nov 2026) and not supported in the
// Copilot harness. So this extension does the deterministic part itself:
// ask for the question, run `mee-know context -- "<question>"` through
// child_process (no shell, bounded, silent on failure), then open the chat
// with the block prefilled in the input. The model sees the notes in the
// request; there are zero tool definitions and no MCP round-trips.
//
// Plain CommonJS, no npm dependencies and no build step.

const vscode = require("vscode");
const { spawn } = require("node:child_process");
const { existsSync } = require("node:fs");
const { resolve } = require("node:path");

const DEFAULT_CAP = 7500;
const DEFAULT_TIMEOUT = 10000;
const CHECKOUT_CLI = resolve(__dirname, "..", "..", "bin", "mee-know");

function settings() {
  return vscode.workspace.getConfiguration("mee-know");
}

function cap() {
  // Same variable the hooks read, so every adapter cuts at the same boundary.
  const fromEnv = Number.parseInt(process.env.MEE_KNOW_MAX_BYTES || "", 10);
  if (Number.isFinite(fromEnv) && fromEnv > 0) return fromEnv;
  const value = Number(settings().get("maxBytes", DEFAULT_CAP));
  return Number.isFinite(value) && value > 0 ? value : DEFAULT_CAP;
}

function timeoutMs() {
  const value = Number(settings().get("timeoutMs", DEFAULT_TIMEOUT));
  return Number.isFinite(value) && value > 0 ? value : DEFAULT_TIMEOUT;
}

function cli() {
  const configured = String(settings().get("cliPath", "") || "");
  return configured || process.env.MEE_KNOW_VSCODE_BIN || process.env.MEE_KNOW_BIN ||
    (existsSync(CHECKOUT_CLI) ? CHECKOUT_CLI : "mee-know");
}

function command(args) {
  const file = cli();
  if (process.platform === "win32" && !file.toLowerCase().endsWith(".exe")) {
    return { file: process.env.MEE_KNOW_PYTHON || "python", args: [file, ...args] };
  }
  return { file, args };
}

function capText(text) {
  const limit = cap();
  if (Buffer.byteLength(text, "utf8") <= limit) return text;
  const marker = `... [mee-know: block cut at ${limit} bytes]`;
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

// Resolve "" rather than reject: a missing CLI or a dead endpoint must leave
// the turn exactly as it was, like every other mee-know hook.
function run(args) {
  const { file, args: full } = command(args);
  return new Promise((done) => {
    let child;
    try {
      child = spawn(file, full, { stdio: ["ignore", "pipe", "ignore"], shell: false });
    } catch {
      done("");
      return;
    }
    const parts = [];
    let finished = false;
    const finish = (text) => {
      if (finished) return;
      finished = true;
      done(text);
    };
    const timer = setTimeout(() => {
      try { child.kill(); } catch { /* already gone */ }
      finish("");
    }, timeoutMs());
    child.stdout.on("data", (chunk) => parts.push(Buffer.from(chunk)));
    child.on("error", () => { clearTimeout(timer); finish(""); });
    child.on("close", (code) => {
      clearTimeout(timer);
      finish(code === 0 ? capText(Buffer.concat(parts).toString("utf8").trim()) : "");
    });
  });
}

async function question() {
  return vscode.window.showInputBox({
    prompt: "What are you about to ask?",
    placeHolder: "e.g. how does the widget behave when there is no space?",
    ignoreFocusOut: true,
  });
}

async function openChat(block, prompt) {
  if (!block) {
    vscode.window.showWarningMessage("mee-know: no context block (is the CLI on PATH and MEE_KNOW_DIR set?)");
    return;
  }
  try {
    await vscode.commands.executeCommand("workbench.action.chat.open", {
      query: `${block}\n\n${prompt}`,
      isPartialQuery: true,
    });
  } catch {
    // Old VS Code or a chat extension that ignores the prefill: keep the block.
    const doc = await vscode.workspace.openTextDocument({ content: block, language: "markdown" });
    await vscode.window.showTextDocument(doc, { preview: true });
    vscode.window.showInformationMessage("mee-know: chat prefill unavailable; the block is in the editor.");
  }
}

function activate(context) {
  const output = vscode.window.createOutputChannel("mee-know");

  context.subscriptions.push(output);
  context.subscriptions.push(vscode.commands.registerCommand("mee-know.context", async () => {
    const prompt = (await question() || "").trim();
    if (!prompt) return;
    await openChat(await run(["context", "--", prompt]), prompt);
  }));
  context.subscriptions.push(vscode.commands.registerCommand("mee-know.showContext", async () => {
    const prompt = (await question() || "").trim();
    if (!prompt) return;
    const block = await run(["context", "--", prompt]);
    if (!block) {
      vscode.window.showWarningMessage("mee-know: no context block (is MEE_KNOW_DIR set?)");
      return;
    }
    const doc = await vscode.workspace.openTextDocument({ content: block, language: "markdown" });
    await vscode.window.showTextDocument(doc, { preview: true });
  }));
  context.subscriptions.push(vscode.commands.registerCommand("mee-know.briefing", async () => {
    const folder = vscode.workspace.workspaceFolders?.[0];
    if (!folder) {
      vscode.window.showWarningMessage("mee-know: open a workspace folder first");
      return;
    }
    const relative = String(settings().get("instructionsFile", "AGENTS.md") || "AGENTS.md");
    const target = resolve(folder.uri.fsPath, relative);
    const result = await run(["briefing", "--write", "--file", target, "--json"]);
    if (!result) {
      vscode.window.showWarningMessage("mee-know: cannot refresh the briefing");
      return;
    }
    try {
      const payload = JSON.parse(result);
      if (payload.error) throw new Error(payload.error);
      vscode.window.showInformationMessage(
        `mee-know: briefing ${payload.changed ? "updated" : "unchanged"} in ${relative}`);
    } catch (error) {
      vscode.window.showWarningMessage(`mee-know: ${error.message}`);
    }
  }));
  context.subscriptions.push(vscode.commands.registerCommand("mee-know.status", async () => {
    const text = await run(["status"]);
    output.clear();
    output.appendLine(text || "mee-know: CLI did not answer");
    output.show(true);
  }));
}

function deactivate() {}

module.exports = { activate, deactivate };
