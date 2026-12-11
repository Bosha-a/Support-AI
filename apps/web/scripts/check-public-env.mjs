import { readdirSync, readFileSync, statSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { ALLOWED_PUBLIC_ENV_VARS } from "../src/lib/env-schema.mjs";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const defaultTargetDir = path.resolve(__dirname, "../src");
const targetDir = process.argv[2] ? path.resolve(process.argv[2]) : defaultTargetDir;

const ALLOWED = new Set(ALLOWED_PUBLIC_ENV_VARS);
const SOURCE_EXTENSIONS = new Set([".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs"]);
const NEXT_PUBLIC_PATTERN = /\bNEXT_PUBLIC_[A-Z0-9_]+\b/g;

function collectFiles(dir) {
  const results = [];
  for (const entry of readdirSync(dir)) {
    const fullPath = path.join(dir, entry);
    const stat = statSync(fullPath);
    if (stat.isDirectory()) {
      results.push(...collectFiles(fullPath));
    } else if (SOURCE_EXTENSIONS.has(path.extname(entry))) {
      results.push(fullPath);
    }
  }
  return results;
}

const violations = [];
for (const filePath of collectFiles(targetDir)) {
  const content = readFileSync(filePath, "utf8");
  const lines = content.split(/\r?\n/);
  lines.forEach((line, index) => {
    const matches = line.match(NEXT_PUBLIC_PATTERN);
    if (!matches) return;
    for (const name of matches) {
      if (!ALLOWED.has(name)) {
        violations.push(`${filePath}:${index + 1}: disallowed public env var ${name}`);
      }
    }
  });
}

if (violations.length > 0) {
  for (const v of violations) {
    console.error(v);
  }
  process.exit(1);
}

console.log(`check:env ok (${ALLOWED.size} allowed public variables)`);
