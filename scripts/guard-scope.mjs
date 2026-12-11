import { readFileSync } from "node:fs";
import { resolveRepoRoot, runLocalHooks } from "./lib/hooks.mjs";
import { parseHookPayload } from "./lib/payload.mjs";
import { denial, evaluatePolicy, TOOL_CLASSES } from "./lib/policy.mjs";

const raw = readFileSync(0, "utf8");
const parsed = parseHookPayload(raw);
const write = parsed.ok && TOOL_CLASSES.get(parsed.toolName) === "write";
let root = parsed.cwd;
let decision;
try {
  if (write || parsed.targets?.length && !TOOL_CLASSES.has(parsed.toolName)) root = resolveRepoRoot(root);
} catch (error) {
  decision = denial(`hook-error: ${error.message}`);
}
decision ??= evaluatePolicy(parsed, process.env, root);
if (!decision && write) decision = runLocalHooks(root, raw);
if (decision) process.stdout.write(JSON.stringify(decision));
