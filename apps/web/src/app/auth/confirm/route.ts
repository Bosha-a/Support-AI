import { NextResponse, type NextRequest } from "next/server";
import { safeNext } from "@/lib/auth/safe-next";
import { createServerSupabase } from "@/lib/supabase/server";

export async function GET(request: NextRequest) {
  const { searchParams } = request.nextUrl;
  const tokenHash = searchParams.get("token_hash");
  const type = searchParams.get("type");
  const next = safeNext(searchParams.get("next"));

  if (!tokenHash || (type !== "email" && type !== "recovery")) {
    const errorUrl = new URL("/auth/error?reason=link_invalid", request.url);
    return NextResponse.redirect(errorUrl, 307);
  }

  const supabase = await createServerSupabase();
  const { error } = await supabase.auth.verifyOtp({
    type,
    token_hash: tokenHash,
  });

  if (error) {
    const errorUrl = new URL(
      `/auth/error?reason=link_invalid&type=${encodeURIComponent(type)}`,
      request.url,
    );
    return NextResponse.redirect(errorUrl, 307);
  }

  // Enforce the origin on the exact URL we send, not only on the pre-normalized input.
  // Compare with the raw request URL: nextUrl rewrites 127.0.0.1 to localhost.
  const base = new URL(request.url);
  const target = new URL(next, base);
  const destination = target.origin === base.origin ? target : new URL("/", base);
  return NextResponse.redirect(destination, 307);
}
