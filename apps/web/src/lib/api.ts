import { createApiClient } from "@marketly/api-client";
import { safeNext } from "@/lib/auth/safe-next";
import { getPublicEnv } from "@/lib/env";
import { createBrowserSupabase } from "@/lib/supabase/browser";

const REFRESH_LEEWAY_SECONDS = 60;

export function redirectToSignIn(): void {
  if (typeof window === "undefined") {
    return;
  }
  const currentPath = safeNext(`${window.location.pathname}${window.location.search}`);
  window.location.assign(`/sign-in?next=${encodeURIComponent(currentPath)}`);
}

export async function getAccessToken(): Promise<string | null> {
  const supabase = createBrowserSupabase();
  const { data } = await supabase.auth.getSession();
  const session = data.session;

  if (!session) {
    redirectToSignIn();
    return null;
  }

  const nowSeconds = Math.floor(Date.now() / 1000);
  if (typeof session.expires_at === "number" && session.expires_at - nowSeconds < REFRESH_LEEWAY_SECONDS) {
    const { data: refreshed, error } = await supabase.auth.refreshSession();
    if (error || !refreshed.session) {
      redirectToSignIn();
      return null;
    }
    return refreshed.session.access_token;
  }

  return session.access_token;
}

export const api = createApiClient(getPublicEnv().NEXT_PUBLIC_API_URL, getAccessToken);

api.use({
  async onResponse({ response }) {
    if (response.status === 401) {
      try {
        const body = (await response.clone().json()) as { error?: { code?: string } };
        const code = body.error?.code;
        if (code === "auth.token_expired" || code === "auth.invalid_token") {
          redirectToSignIn();
        }
      } catch {
        // Ignore non-JSON 401 responses.
      }
    }
    return response;
  },
});
