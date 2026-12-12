export function safeNext(value: string | null | undefined): string {
  if (!value) {
    return "/";
  }
  if (!value.startsWith("/") || value.startsWith("//") || value.includes("\\")) {
    return "/";
  }
  try {
    const parsed = new URL(value, "http://localhost.local");
    // Dot-segment normalization can turn "/a/..//evil.com" into "//evil.com", which a
    // browser treats as a network-path reference to another host.
    if (
      parsed.origin !== "http://localhost.local" ||
      !parsed.pathname.startsWith("/") ||
      parsed.pathname.startsWith("//")
    ) {
      return "/";
    }
    return `${parsed.pathname}${parsed.search}${parsed.hash}`;
  } catch {
    return "/";
  }
}
