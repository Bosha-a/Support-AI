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
});
