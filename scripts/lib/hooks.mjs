import fs from "node:fs";
import path from "node:path";
import { spawnSync } from "node:child_process";
import { denial } from "./policy.mjs";

export function resolveRepoRoot(cwd) {
  const result = spawnSync("git", ["rev-parse", "--show-toplevel"], {
    cwd, env: { ...process.env, LC_ALL: "C" }, encoding: "utf8", timeout: 1000, killSignal: "SIGKILL",
  });
  if (!result.error && result.status === 0 && result.stdout.trim()) return path.resolve(cwd, result.stdout.trim());
  if (result.error?.code === "ENOENT" || result.status === 128 && /not a git repository/i.test(result.stderr)) return cwd;
  throw new Error(result.error?.message ?? (result.stderr.trim() || "could not resolve repository root"));
}

function ifPresent(read) {
  try {
    return read();
  } catch (error) {
    if (error.code !== "ENOENT") throw error;
  }
}

function discover(directory) {
  const manifest = ifPresent(() => fs.readFileSync(path.join(directory, "hooks.json"), "utf8"));
  const folder = path.join(directory, "hooks");
  const entries = ifPresent(() => fs.readdirSync(folder, { withFileTypes: true })) ?? [];
  const files = entries.filter((entry) => entry.isFile() && /\.(mjs|sh)$/i.test(entry.name)).map((entry) => entry.name);
  if (manifest === undefined) {
    return files.sort((a, b) => a.localeCompare(b)).filter((name) => fs.statSync(path.join(folder, name)).mode & 0o111);
  }
  const { hooks } = JSON.parse(manifest) ?? {};
  if (!Array.isArray(hooks) || new Set(hooks).size !== hooks.length || hooks.some((name) => !files.includes(name))) {
    throw new TypeError("hooks.json must list unique .mjs or .sh filenames from the hooks directory");
  }
  return hooks;
}

export function runLocalHooks(cwd, rawPayload) {
  const directory = path.join(cwd, ".github", "factory");
  const env = Object.fromEntries(Object.entries(process.env)
    .filter(([name]) => /^(path|home|userprofile|systemroot|temp|tmp|tmpdir)$/i.test(name)));
  try {
    const deadline = Date.now() + 5000;
    for (const name of discover(directory)) {
      const hook = path.join(directory, "hooks", name);
      const module = /\.mjs$/i.test(name);
      if (!module && process.platform === "win32") return denial(`hook-error: ${name}: shell hooks are not supported on Windows`);
      const remaining = deadline - Date.now();
      if (remaining <= 0) return denial(`hook-timeout: ${name}`);
      const result = spawnSync(module ? process.execPath : hook, module ? [hook] : [], {
        cwd, env, input: rawPayload, encoding: "utf8", timeout: remaining, killSignal: "SIGKILL",
      });
      if (result.error?.code === "ETIMEDOUT") return denial(`hook-timeout: ${name}`);
      if (result.error || result.signal) return denial(`hook-error: ${name}: ${result.error?.message ?? result.signal}`);
      if (result.status !== 0) return denial(`policy-deny: ${name}: ${result.stderr.trim() || `exit code ${result.status}`}`);
      if (result.stdout.trim().startsWith("{")) {
        const output = JSON.parse(result.stdout);
        const decision = output.hookSpecificOutput?.permissionDecision ?? output.permissionDecision ?? output.decision;
        if (output.continue === false || /^(deny|block|reject)$/i.test(String(decision))) {
          const reason = output.hookSpecificOutput?.permissionDecisionReason ?? output.permissionDecisionReason ?? output.reason ?? "denied";
          return denial(`policy-deny: ${name}: ${reason}`);
        }
      }
    }
    return null;
  } catch (error) {
    if (!error.code && !(error instanceof TypeError || error instanceof SyntaxError)) throw error;
    return denial(`hook-error: ${error.message}`);
  }
}
