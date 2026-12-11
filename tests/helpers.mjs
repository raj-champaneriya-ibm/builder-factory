import assert from "node:assert/strict";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT_DIR = fileURLToPath(new URL("../", import.meta.url));
export const repoPath = (...segments) => path.join(ROOT_DIR, ...segments);
export const readText = (...segments) => fs.readFileSync(repoPath(...segments), "utf8");
export const readJson = (...segments) => JSON.parse(readText(...segments));

export function parseFrontmatter(markdown) {
  const match = /^---\r?\n([\s\S]*?)\r?\n---\r?\n([\s\S]*)$/.exec(markdown);
  assert.ok(match, "expected YAML frontmatter");
  return { frontmatter: match[1], body: match[2] };
}

export function withTempDir(t, prefix) {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), prefix));
  t.after(() => fs.rmSync(directory, { recursive: true, force: true }));
  return directory;
}
