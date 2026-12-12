import { z } from "zod";

export const ALLOWED_PUBLIC_ENV_VARS = [
  "NEXT_PUBLIC_SUPABASE_URL",
  "NEXT_PUBLIC_SUPABASE_ANON_KEY",
  "NEXT_PUBLIC_API_URL",
];

/** zod 4 reports a missing value and a wrong type through one `error` callback. */
const requiredString = () =>
  z.string({
    error: (issue) => (issue.input === undefined ? "is required" : "must be a string"),
  });

const absoluteHttpUrl = requiredString()
  .trim()
  .min(1, "must be non-empty")
  .url("must be a valid absolute URL")
  .refine((val) => val.startsWith("http://") || val.startsWith("https://"), {
    message: "must use http:// or https://",
  });

const LOOPBACK_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]"]);

/** Auth traffic carries passwords and tokens: plain HTTP only for loopback (local stack). */
const supabaseUrl = absoluteHttpUrl.refine(
  (val) => {
    try {
      const url = new URL(val);
      return url.protocol === "https:" || LOOPBACK_HOSTS.has(url.hostname);
    } catch {
      // Malformed values are already reported by the URL check; don't throw past validatePublicEnv.
      return false;
    }
  },
  { message: "must use https:// unless the host is localhost or 127.0.0.1" },
);

export const publicEnvSchema = z.object({
  NEXT_PUBLIC_SUPABASE_URL: supabaseUrl,
  NEXT_PUBLIC_SUPABASE_ANON_KEY: requiredString()
    .trim()
    .min(1, "must be non-empty"),
  NEXT_PUBLIC_API_URL: absoluteHttpUrl.refine((val) => !val.endsWith("/"), {
    message: "must not have a trailing slash",
  }),
});

/**
 * Validate public web environment variables.
 * @param {Record<string, string | undefined>} raw
 */
export function validatePublicEnv(raw) {
  const result = publicEnvSchema.safeParse(raw);
  if (!result.success) {
    const first = result.error.issues[0];
    const name = first?.path[0] ? String(first.path[0]) : "UNKNOWN";
    const reason = first?.message ?? "invalid value";
    throw new Error(`Invalid environment variable ${name}: ${reason}`);
  }
  return result.data;
}
