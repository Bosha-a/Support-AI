import { describe, expect, it } from "vitest";
import { safeNext } from "./safe-next";

describe("safeNext", () => {
  it("keeps relative paths with query strings", () => {
    expect(safeNext("/library?x=1")).toBe("/library?x=1");
  });

  it("rejects protocol-relative, backslash, external URLs, schemes, empty, and null", () => {
    expect(safeNext("//evil.example")).toBe("/");
    expect(safeNext("/\\evil")).toBe("/");
    expect(safeNext("https://evil.example")).toBe("/");
    expect(safeNext("javascript:alert(1)")).toBe("/");
    expect(safeNext("")).toBe("/");
    expect(safeNext(null)).toBe("/");
    expect(safeNext(undefined)).toBe("/");
  });

  it("rejects paths that normalize to a protocol-relative URL", () => {
    expect(safeNext("/a/..//evil.example")).toBe("/");
    expect(safeNext("/./%2e/..//evil.example/x")).toBe("/");
  });
});
