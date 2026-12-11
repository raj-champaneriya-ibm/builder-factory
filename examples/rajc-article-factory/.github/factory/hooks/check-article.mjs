#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const PATH_KEYS = ["path", "file", "filePath", "file_path", "target", "targetPath", "target_path", "targetFile", "target_file", "fileName", "filename", "uri"];
const BODY_RULES = [
  [/—/, "em dash: replace it with a sentence or comma"],
  [/–/, "en dash: replace it with a hyphen or sentence"],
  [/[“”‘’]/, "curly quote: replace it with a straight quote or apostrophe"],
  [/^\s*(?:[-*+]\s+)?\*\*[^*]+\*\*:\s*/, "bold-colon list prefix: write a complete lead sentence"],
  ...wordRules("additionally|crucial|delve|enhance|foster|landscape|pivotal|showcase|testament|underscore|vibrant", "banned Unslop word", "use a concrete alternative"),
  ...wordRules("substrate|wedge|vector|nexus|primitive|harness|surface|scaffolding|paradigm|ratchet|north star|flywheel", "abstract metaphor noun", "name the actor or mechanism"),
];

function wordRules(words, category, remedy) {
  return words.split("|").map((word) => [
    new RegExp(`\\b${word.replace(" ", "\\s+")}\\b`, "i"), `${category} "${word}": ${remedy}`,
  ]);
}

function preview(value, file, previous) {
  if (typeof value.file_text === "string") return value.file_text;
  if (typeof value.content === "string") return value.content;
  if (!("edits" in value || "old_str" in value || "oldString" in value || "oldText" in value)) return undefined;
  const edits = value.edits ?? [value];
  if (!Array.isArray(edits)) throw new TypeError("expected an edits array");
  return edits.reduce((text, edit) => {
    const old = edit?.old_str ?? edit?.oldString ?? edit?.oldText;
    const next = edit?.new_str ?? edit?.newString ?? edit?.newText;
    if (typeof old !== "string" || !old || typeof next !== "string" || !text.includes(old)) {
      throw new TypeError(`cannot preview a replacement for ${path.basename(file)}`);
    }
    return text.replace(old, () => next);
  }, previous ?? fs.readFileSync(file, "utf8"));
}

function collect(value, cwd, targets) {
  if (!value || typeof value !== "object") return;
  const target = PATH_KEYS.map((key) => value[key]).find((item) => typeof item === "string" && item.trim());
  if (target) {
    const file = path.resolve(cwd, /^file:\/\//i.test(target) ? fileURLToPath(target) : target);
    if (/(?:^|\/)content\/blog\/.*\/index\.md$/i.test(file.split(path.sep).join("/"))) {
      const content = preview(value, file, targets.get(file));
      if (content !== undefined) targets.set(file, content);
    }
  }
  for (const [key, child] of Object.entries(value)) if (key !== "edits") collect(child, cwd, targets);
}

function hookTargets() {
  const payload = JSON.parse(fs.readFileSync(0, "utf8"));
  const cwd = path.resolve(payload.cwd ?? payload.workspaceRoot ?? payload.workspace_root ?? process.cwd());
  const input = payload.toolInput ?? payload.tool_input ?? payload.toolArgs ?? payload.tool_args
    ?? payload.arguments ?? payload.input ?? payload.tool?.input ?? payload.tool?.arguments ?? {};
  const targets = new Map();
  collect(typeof input === "string" ? JSON.parse(input) : input, cwd, targets);
  return targets;
}

function validate(file, proposed) {
  const shown = path.relative(process.cwd(), file) || path.basename(file);
  const lines = (proposed ?? fs.readFileSync(file, "utf8")).split(/\r?\n/);
  const failures = [];
  const fail = (index, message) => failures.push(`${shown}:${index + 1}: ${message}`);
  const closing = lines.indexOf("---", 1);
  if (lines[0] !== "---") return [`${shown}:1: frontmatter: first line must be ---`];
  if (closing < 0) return [`${shown}:1: frontmatter: missing closing ---`];
  const fields = lines.slice(1, closing);
  const checks = {
    title: [(value) => value.length >= 8, "title is too short"],
    date: [(value) => /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(`${value}T00:00:00Z`)), "date must be YYYY-MM-DD"],
    draft: [(value) => /^(true|false)$/i.test(value), "draft must be true or false"],
    description: [(value) => value.length >= 20, "description is too short"],
  };
  let published = false;
  for (const [key, [valid, message]] of Object.entries(checks)) {
    const field = new RegExp(`^${key}\\s*:\\s*(.*)$`, "i");
    const index = fields.findIndex((line) => field.test(line));
    const value = (field.exec(fields[index] ?? "")?.[1] ?? "").trim().replace(/^"(.*)"$/, "$1").trim();
    if (!value || !valid(value)) fail(index + 1, `frontmatter: ${value ? message : `${key} is required`}`);
    if (key === "draft") published = /^false$/i.test(value);
  }
  let openFence;
  for (let index = closing + 1; index < lines.length; index++) {
    const line = lines[index];
    const fence = /^ {0,3}(`{3,}|~{3,})(.*)$/.exec(line);
    if (openFence) {
      if (fence && fence[1][0] === openFence[0] && fence[1].length >= openFence.length && !fence[2].trim()) openFence = undefined;
    } else if (fence && (fence[1][0] === "~" || !fence[2].includes("`"))) {
      openFence = fence[1];
    } else {
      for (const [pattern, message] of BODY_RULES) if (pattern.test(line)) fail(index, message);
      if (published && /\[TK:/i.test(line)) fail(index, "unresolved [TK: marker: verify it or keep draft: true");
    }
  }
  return failures;
}

try {
  const args = process.argv.slice(2);
  const targets = args.length ? args.map((target) => [path.resolve(target)]) : [...hookTargets()];
  const failures = targets.flatMap(([file, proposed]) => validate(file, proposed));
  if (failures.length) throw new Error(failures.join("\n"));
} catch (error) {
  process.stderr.write(`${error.message}\n`);
  process.exitCode = 1;
}
