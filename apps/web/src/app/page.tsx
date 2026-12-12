import { signOut } from "./(auth)/actions";
import { createServerSupabase } from "@/lib/supabase/server";

// Only these fixed strings are ever shown, so the query string cannot inject text.
const NOTICES = new Set(["Your password was updated.", "Sign-out failed. Try again."]);

export default async function HomePage({
  searchParams,
}: {
  searchParams: Promise<{ message?: string }>;
}) {
  const supabase = await createServerSupabase();
  const { data } = await supabase.auth.getClaims();
  const email = typeof data?.claims?.email === "string" ? data.claims.email : null;
  const params = await searchParams;
  const notice =
    params.message && NOTICES.has(params.message) ? params.message : null;

  return (
    <main style={{ maxWidth: "28rem" }}>
      <h1>Marketly El Posts</h1>
      {notice && <p role="status">{notice}</p>}
      <p>Signed in{email ? ` as ${email}` : ""}.</p>
      <form action={signOut}>
        <button type="submit" style={{ padding: "0.5rem 1rem" }}>
          Sign out
        </button>
      </form>
    </main>
  );
}
