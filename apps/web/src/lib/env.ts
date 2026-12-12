// Typed access to the public web settings. The schema itself lives in env-schema.mjs,
// the single source shared with next.config.mjs (which can only import JavaScript).
import { validatePublicEnv, type PublicEnv } from "./env-schema.mjs";

export { ALLOWED_PUBLIC_ENV_VARS, publicEnvSchema, validatePublicEnv } from "./env-schema.mjs";
export type { PublicEnv } from "./env-schema.mjs";

export function getPublicEnv(): PublicEnv {
  // Static property reads are required so Next.js inlines NEXT_PUBLIC_* in client bundles.
  return validatePublicEnv({
    NEXT_PUBLIC_SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL,
    NEXT_PUBLIC_SUPABASE_ANON_KEY: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY,
    NEXT_PUBLIC_API_URL: process.env.NEXT_PUBLIC_API_URL,
  });
}
