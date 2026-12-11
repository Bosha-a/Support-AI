// Type declarations for env-schema.mjs (the runtime source of truth).
import type { ZodType } from "zod";

export declare const ALLOWED_PUBLIC_ENV_VARS: readonly [
  "NEXT_PUBLIC_SUPABASE_URL",
  "NEXT_PUBLIC_SUPABASE_ANON_KEY",
  "NEXT_PUBLIC_API_URL",
];

export type PublicEnv = {
  NEXT_PUBLIC_SUPABASE_URL: string;
  NEXT_PUBLIC_SUPABASE_ANON_KEY: string;
  NEXT_PUBLIC_API_URL: string;
};

export declare const publicEnvSchema: ZodType<PublicEnv>;

export declare function validatePublicEnv(raw: Record<string, string | undefined>): PublicEnv;
