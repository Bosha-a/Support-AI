import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const verifyOtpMock = vi.fn();

vi.mock("@/lib/supabase/server", () => ({
  createServerSupabase: vi.fn(async () => ({
    auth: {
      verifyOtp: verifyOtpMock,
    },
  })),
}));

describe("GET /auth/confirm", () => {
  beforeEach(() => {
    verifyOtpMock.mockReset();
  });

  it("verifies OTP and redirects to safeNext on success", async () => {
    verifyOtpMock.mockResolvedValueOnce({ error: null });
    const { GET } = await import("./route");

    const res = await GET(
      new NextRequest(
        "http://127.0.0.1:3000/auth/confirm?token_hash=abc123&type=email&next=%2Flibrary",
      ),
    );
    expect(verifyOtpMock).toHaveBeenCalledWith({ type: "email", token_hash: "abc123" });
    expect(res.status).toBe(307);
    const location = new URL(res.headers.get("location")!);
    expect(`${location.pathname}${location.search}`).toBe("/library");
  });

  it("sanitizes unsafe next to / on success", async () => {
    verifyOtpMock.mockResolvedValueOnce({ error: null });
    const { GET } = await import("./route");

    const res = await GET(
      new NextRequest(
        "http://127.0.0.1:3000/auth/confirm?token_hash=abc123&type=email&next=//evil.example",
      ),
    );
    expect(res.status).toBe(307);
    const location = new URL(res.headers.get("location")!);
    expect(`${location.pathname}${location.search}`).toBe("/");
  });

  it("redirects to /auth/error?reason=link_invalid when verifyOtp fails", async () => {
    verifyOtpMock.mockResolvedValueOnce({ error: { message: "Token expired" } });
    const { GET } = await import("./route");

    const res = await GET(
      new NextRequest(
        "http://127.0.0.1:3000/auth/confirm?token_hash=bad&type=email&next=/",
      ),
    );
    expect(res.status).toBe(307);
    const location = new URL(res.headers.get("location")!);
    expect(`${location.pathname}${location.search}`).toBe(
      "/auth/error?reason=link_invalid&type=email",
    );
  });

  it("redirects to /auth/error when token_hash is missing or type is unsupported", async () => {
    const { GET } = await import("./route");

    const missingHash = await GET(
      new NextRequest("http://127.0.0.1:3000/auth/confirm?type=email"),
    );
    expect(missingHash.status).toBe(307);
    expect(missingHash.headers.get("location")).toContain("/auth/error");
    expect(verifyOtpMock).not.toHaveBeenCalled();

    const badType = await GET(
      new NextRequest("http://127.0.0.1:3000/auth/confirm?token_hash=abc&type=sms"),
    );
    expect(badType.status).toBe(307);
    expect(badType.headers.get("location")).toContain("/auth/error");
    expect(verifyOtpMock).not.toHaveBeenCalled();
  });

  it("never redirects off-origin, even when next normalizes to //host", async () => {
    verifyOtpMock.mockResolvedValueOnce({ error: null });
    const { GET } = await import("./route");

    const res = await GET(
      new NextRequest(
        "http://127.0.0.1:3000/auth/confirm?token_hash=abc123&type=email&next=%2Fa%2F..%2F%2Fevil.example",
      ),
    );
    expect(res.status).toBe(307);
    const location = new URL(res.headers.get("location")!);
    expect(location.hostname).not.toBe("evil.example");
    expect(["127.0.0.1", "localhost"]).toContain(location.hostname);
    expect(location.pathname).toBe("/");
  });
});
