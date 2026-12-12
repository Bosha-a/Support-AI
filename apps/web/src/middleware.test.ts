import { NextRequest, NextResponse } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const updateSessionMock = vi.fn();

vi.mock("@/lib/supabase/middleware", () => ({
  updateSession: updateSessionMock,
}));

describe("auth middleware", () => {
  beforeEach(() => {
    updateSessionMock.mockReset();
  });

  it("redirects signed-out visitors on protected routes with 307 and encoded next", async () => {
    updateSessionMock.mockResolvedValue({
      response: NextResponse.next(),
      claims: null,
    });
    const { middleware } = await import("./middleware");

    const res = await middleware(new NextRequest("http://127.0.0.1:3000/library"));
    expect(res.status).toBe(307);
    const location = new URL(res.headers.get("location")!);
    expect(`${location.pathname}${location.search}`).toBe("/sign-in?next=%2Flibrary");
  });

  it.each([
    "/sign-in",
    "/sign-up",
    "/check-email",
    "/forgot-password",
    "/auth/confirm",
    "/reset-password",
  ])("allows signed-out visitor through public route %s", async (path) => {
    const baseResponse = NextResponse.next();
    updateSessionMock.mockResolvedValue({
      response: baseResponse,
      claims: null,
    });
    const { middleware } = await import("./middleware");

    const res = await middleware(new NextRequest(`http://127.0.0.1:3000${path}`));
    expect(res.status).toBe(200);
  });

  it("allows signed-in visitors through protected routes and preserves refreshed cookies", async () => {
    const baseResponse = NextResponse.next();
    baseResponse.cookies.set("sb-test-auth-token", "refreshed-cookie");
    updateSessionMock.mockResolvedValue({
      response: baseResponse,
      claims: { sub: "user-123" },
    });
    const { middleware } = await import("./middleware");

    const res = await middleware(new NextRequest("http://127.0.0.1:3000/library"));
    expect(res.status).toBe(200);
    expect(res.cookies.get("sb-test-auth-token")?.value).toBe("refreshed-cookie");
  });

  it("keeps Supabase cookie updates (e.g. a cleared session) on the sign-in redirect", async () => {
    const baseResponse = NextResponse.next();
    baseResponse.cookies.set("sb-test-auth-token", "", { maxAge: 0 });
    updateSessionMock.mockResolvedValue({ response: baseResponse, claims: null });
    const { middleware } = await import("./middleware");

    const res = await middleware(new NextRequest("http://127.0.0.1:3000/library"));
    expect(res.status).toBe(307);
    const cleared = res.cookies.get("sb-test-auth-token");
    expect(cleared?.value).toBe("");
    expect(cleared?.maxAge).toBe(0);
  });
});
