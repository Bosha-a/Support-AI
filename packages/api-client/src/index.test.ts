import { describe, expect, it, vi } from "vitest";
import { createApiClient } from "./index";

describe("createApiClient", () => {
  it("adds Authorization header when token exists, omits when null, and sets unique UUID X-Request-ID", async () => {
    const captured: Array<{ auth: string | null; requestId: string | null }> = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const request = input instanceof Request ? input : new Request(input, init);
      captured.push({
        auth: request.headers.get("Authorization"),
        requestId: request.headers.get("X-Request-ID"),
      });
      return new Response(JSON.stringify({ status: "ok", commit: "abc" }), {
        status: 200,
        headers: { "Content-Type": "application/json" },
      });
    });

    const originalFetch = globalThis.fetch;
    globalThis.fetch = fetchMock as typeof fetch;

    try {
      let token: string | null = "test-jwt-token";
      const client = createApiClient("https://api.example.com", async () => token);

      await client.GET("/api/v1/health");
      token = null;
      await client.GET("/api/v1/health");

      expect(captured).toHaveLength(2);
      expect(captured[0].auth).toBe("Bearer test-jwt-token");
      expect(captured[1].auth).toBeNull();

      const uuidRegex =
        /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
      expect(captured[0].requestId).toMatch(uuidRegex);
      expect(captured[1].requestId).toMatch(uuidRegex);
      expect(captured[0].requestId).not.toBe(captured[1].requestId);
    } finally {
      globalThis.fetch = originalFetch;
    }
  });
});
