import { describe, expect, it } from "vitest";
import { validatePublicEnv } from "./env";

const validEnv = {
  NEXT_PUBLIC_SUPABASE_URL: "http://127.0.0.1:54321",
  NEXT_PUBLIC_SUPABASE_ANON_KEY: "local-anon-key",
  NEXT_PUBLIC_API_URL: "http://127.0.0.1:8000",
};

describe("validatePublicEnv", () => {
  it("accepts valid required public variables", () => {
    expect(validatePublicEnv(validEnv)).toEqual(validEnv);
  });

  it("throws a clear error naming NEXT_PUBLIC_API_URL when missing", () => {
    expect(() =>
      validatePublicEnv({
        NEXT_PUBLIC_SUPABASE_URL: validEnv.NEXT_PUBLIC_SUPABASE_URL,
        NEXT_PUBLIC_SUPABASE_ANON_KEY: validEnv.NEXT_PUBLIC_SUPABASE_ANON_KEY,
      })
    ).toThrowError(/Invalid environment variable NEXT_PUBLIC_API_URL:/);
  });

  it("throws a clear error naming NEXT_PUBLIC_API_URL when malformed or trailing slash", () => {
    expect(() =>
      validatePublicEnv({ ...validEnv, NEXT_PUBLIC_API_URL: "not-a-url" })
    ).toThrowError(/Invalid environment variable NEXT_PUBLIC_API_URL:/);

    expect(() =>
      validatePublicEnv({
        ...validEnv,
        NEXT_PUBLIC_API_URL: "http://127.0.0.1:8000/",
      })
    ).toThrowError(/Invalid environment variable NEXT_PUBLIC_API_URL:/);
  });

  it("requires https for a non-loopback Supabase URL but allows local http", () => {
    expect(() =>
      validatePublicEnv({ ...validEnv, NEXT_PUBLIC_SUPABASE_URL: "http://abc.supabase.co" })
    ).toThrowError(/Invalid environment variable NEXT_PUBLIC_SUPABASE_URL:/);

    for (const url of ["http://localhost:54321", "http://127.0.0.1:54321", "https://abc.supabase.co"]) {
      expect(validatePublicEnv({ ...validEnv, NEXT_PUBLIC_SUPABASE_URL: url }).NEXT_PUBLIC_SUPABASE_URL).toBe(url);
    }
  });

  it("keeps the shared http rule for NEXT_PUBLIC_API_URL", () => {
    expect(
      validatePublicEnv({ ...validEnv, NEXT_PUBLIC_API_URL: "http://api.internal:8000" }).NEXT_PUBLIC_API_URL
    ).toBe("http://api.internal:8000");
  });
});
