#!/usr/bin/env node
import fs from "node:fs";
import path from "node:path";

const BANNED = ["additionally", "crucial", "delve", "enhance", "foster", "landscape", "pivotal", "showcase", "testament", "underscore", "vibrant"];
const ABSTRACT = ["substrate", "wedge", "vector", "nexus", "primitive", "harness", "surface", "scaffolding", "paradigm", "ratchet", "north star", "flywheel"];
const PATH_KEYS = new Set(["path", "file", "filePath", "file_path", "target", "targetPath", "target_path", "uri"]);

function toolInput(payload) {
  const value = payload?.toolInput ?? payload?.tool_input ?? payload?.toolArgs ?? payload?.tool_args ?? payload?.arguments ?? payload?.input ?? payload?.tool?.input ?? payload?.tool?.arguments ?? {};
  if (typeof value !== "string") return value;
  try { return JSON.parse(value); } catch { return {}; }
}

function firstPath(value) {
  for (const key of PATH_KEYS) {
    if (typeof value?.[key] === "string" && value[key].trim()) return value[key];
  }
  return "";
}

function previewTargets(value, cwd, found = []) {
  if (Array.isArray(value)) {
    for (const child of value) previewTargets(child, cwd, found);
    return found;
  }
  if (!value || typeof value !== "object") return found;
  const rawTarget = firstPath(value);
  if (rawTarget) {
    const stripped = rawTarget.startsWith("file://") ? decodeURI(rawTarget.slice(7)) : rawTarget;
    if (/(?:^|\/)content\/blog\/.*\/index\.md$/i.test(stripped)) {
      const filePath = path.resolve(cwd, stripped);
      let content;
      if (typeof value.file_text === "string") content = value.file_text;
      else if (typeof value.content === "string") content = value.content;
      else {
        const oldText = value.old_str ?? value.oldString;
        const newText = value.new_str ?? value.newString;
        if (typeof oldText === "string" && typeof newText === "string" && fs.existsSync(filePath)) {
          const existing = fs.readFileSync(filePath, "utf8");
          if (existing.includes(oldText)) content = existing.replace(oldText, () => newText);
        }
      }
      if (content !== undefined) found.push({ filePath, content });
    }
  }
  for (const child of Object.values(value)) {
    if (child && typeof child === "object") previewTargets(child, cwd, found);
  }
  return found;
}

function hookTargets() {
  const raw = fs.readFileSync(0, "utf8");
  if (!raw.trim()) return [];
  try {
    const payload = JSON.parse(raw);
    const cwd = path.resolve(payload.cwd ?? payload.workspaceRoot ?? payload.workspace_root ?? process.cwd());
    return previewTargets(toolInput(payload), cwd);
  } catch { return []; }
}

function valueFor(fields, key) {
  const index = fields.findIndex((line) => new RegExp(`^${key}\\s*:`, "i").test(line));
  if (index < 0) return { value: "", line: 1 };
  let value = fields[index].replace(new RegExp(`^${key}\\s*:\\s*`, "i"), "").trim();
  if (value.startsWith("\"") && value.endsWith("\"")) value = value.slice(1, -1);
  return { value, line: index + 2 };
}

function validateContent(filePath, content) {
  const shown = path.relative(process.cwd(), filePath) || path.basename(filePath);
  const failures = [];
  const lines = content.split(/\r?\n/);
  if (lines[0] !== "---") return [`${shown}:1: frontmatter: first line must be ---`];
  const closing = lines.findIndex((line, index) => index > 0 && line === "---");
  if (closing < 0) return [`${shown}:1: frontmatter: missing closing ---`];
  const fields = lines.slice(1, closing);
  const title = valueFor(fields, "title");
  const date = valueFor(fields, "date");
  const draft = valueFor(fields, "draft");
  const description = valueFor(fields, "description");
  for (const [key, field] of [["title", title], ["date", date], ["draft", draft], ["description", description]]) {
    if (!field.value) failures.push(`${shown}:${field.line}: frontmatter: ${key} is required`);
  }
  if (date.value && (!/^\d{4}-\d{2}-\d{2}$/.test(date.value) || Number.isNaN(Date.parse(`${date.value}T00:00:00Z`)))) failures.push(`${shown}:${date.line}: frontmatter: date must be YYYY-MM-DD`);
  if (draft.value && !/^(?:true|false)$/i.test(draft.value)) failures.push(`${shown}:${draft.line}: frontmatter: draft must be true or false`);
  if (title.value && title.value.trim().length < 8) failures.push(`${shown}:${title.line}: frontmatter: title is too short`);
  if (description.value && description.value.trim().length < 20) failures.push(`${shown}:${description.line}: frontmatter: description is too short`);

  const bodyStart = closing + 1;
  lines.slice(bodyStart).forEach((line, offset) => {
    const lineNumber = bodyStart + offset + 1;
    if (line.includes("—")) failures.push(`${shown}:${lineNumber}: em dash: replace it with a sentence or comma`);
    if (line.includes("–")) failures.push(`${shown}:${lineNumber}: en dash: replace it with a hyphen or sentence`);
    if (/[“”‘’]/.test(line)) failures.push(`${shown}:${lineNumber}: curly quote: replace it with a straight quote or apostrophe`);
    if (/^\s*(?:[-*+]\s+)?\*\*[^*]+\*\*:\s*/.test(line)) failures.push(`${shown}:${lineNumber}: bold-colon list prefix: write a complete lead sentence`);
    for (const word of BANNED) {
      if (new RegExp(`\\b${word}\\b`, "i").test(line)) failures.push(`${shown}:${lineNumber}: banned Unslop word "${word}": use a concrete alternative`);
    }
    for (const noun of ABSTRACT) {
      const pattern = noun.replace(" ", "\\s+");
      if (new RegExp(`\\b${pattern}\\b`, "i").test(line)) failures.push(`${shown}:${lineNumber}: abstract metaphor noun "${noun}": name the actor or mechanism`);
    }
    if (/^false$/i.test(draft.value) && /\[TK:/i.test(line)) failures.push(`${shown}:${lineNumber}: unresolved [TK: marker: verify it or keep draft: true`);
  });
  return failures;
}

function validate(filePath) {
  try {
    return validateContent(filePath, fs.readFileSync(filePath, "utf8"));
  } catch (error) {
    const shown = path.relative(process.cwd(), filePath) || path.basename(filePath);
    return [`${shown}:1: frontmatter: can not read article (${error.message})`];
  }
}

const targets = process.argv.length > 2
  ? process.argv.slice(2).map((target) => ({ filePath: path.resolve(target) }))
  : hookTargets();
const failures = targets.flatMap((target) => target.content === undefined
  ? validate(target.filePath)
  : validateContent(target.filePath, target.content));
if (failures.length) {
  process.stderr.write(`${failures.join("\n")}\n`);
  process.exitCode = 1;
}
