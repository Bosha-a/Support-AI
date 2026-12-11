import assert from "node:assert/strict";
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import path from "node:path";
import { spawnSync } from "node:child_process";
import test from "node:test";
import { fileURLToPath } from "node:url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const scriptPath = path.join(__dirname, "check-public-env.mjs");

function runGuardWithFixture(sourceText) {
  const dir = mkdtempSync(path.join(tmpdir(), "public-env-guard-"));
  try {
    const srcDir = path.join(dir, "src");
    mkdirSync(srcDir, { recursive: true });
    writeFileSync(path.join(srcDir, "fixture.ts"), sourceText, "utf8");
    return spawnSync(process.execPath, [scriptPath, srcDir], {
      encoding: "utf8",
    });
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
}

test("exits 1 when an unlisted NEXT_PUBLIC_* variable is referenced", () => {
  const res = runGuardWithFixture("export const x = process.env.NEXT_PUBLIC_FOO;");
  assert.equal(res.status, 1);
  assert.match(res.stderr, /NEXT_PUBLIC_FOO/);
});

test("exits 0 when only the three allowed NEXT_PUBLIC_* names are referenced", () => {
  const res = runGuardWithFixture(`
    export const a = process.env.NEXT_PUBLIC_SUPABASE_URL;
    export const b = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
    export const c = process.env.NEXT_PUBLIC_API_URL;
  `);
  assert.equal(res.status, 0);
});
