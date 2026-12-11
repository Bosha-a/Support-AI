"use client";

import { createClient } from "@supabase/supabase-js";
import { FormEvent, useMemo, useState } from "react";
import { getPublicEnv } from "@/lib/env";

export default function SignInPage() {
  const [email, setEmail] = useState("dev@marketly.local");
  const [password, setPassword] = useState("");
  const [status, setStatus] = useState<"idle" | "loading" | "signed-in" | "error">("idle");
  const [message, setMessage] = useState<string>("");

  const supabase = useMemo(() => {
    const env = getPublicEnv();
    return createClient(env.NEXT_PUBLIC_SUPABASE_URL, env.NEXT_PUBLIC_SUPABASE_ANON_KEY);
  }, []);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setStatus("loading");
    setMessage("");

    const { data, error } = await supabase.auth.signInWithPassword({
      email,
      password,
    });

    if (error) {
      setStatus("error");
      setMessage(error.message);
      return;
    }

    setStatus("signed-in");
    setMessage(`Signed in as ${data.user?.email ?? email}`);
  }

  async function handleSignOut() {
    await supabase.auth.signOut();
    setStatus("idle");
    setMessage("Signed out.");
  }

  return (
    <main style={{ maxWidth: "24rem" }}>
      <h1>Sign in to Marketly El Posts</h1>
      <form onSubmit={handleSubmit} style={{ display: "grid", gap: "0.75rem" }}>
        <label htmlFor="email">
          Email
          <input
            id="email"
            type="email"
            required
            dir="auto"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            style={{ display: "block", width: "100%", padding: "0.5rem", marginTop: "0.25rem" }}
          />
        </label>
        <label htmlFor="password">
          Password
          <input
            id="password"
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            style={{ display: "block", width: "100%", padding: "0.5rem", marginTop: "0.25rem" }}
          />
        </label>
        <button type="submit" disabled={status === "loading"} style={{ padding: "0.5rem 1rem" }}>
          {status === "loading" ? "Signing in..." : "Sign in"}
        </button>
      </form>

      {status === "error" && (
        <p role="alert" style={{ color: "crimson", marginTop: "1rem" }}>
          {message}
        </p>
      )}
      {status === "signed-in" && (
        <div style={{ marginTop: "1rem" }}>
          <p role="status">{message}</p>
          <button type="button" onClick={handleSignOut}>
            Sign out
          </button>
        </div>
      )}
    </main>
  );
}
