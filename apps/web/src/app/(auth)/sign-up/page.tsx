"use client";

import Link from "next/link";
import { useActionState } from "react";
import { signUp, type AuthActionState } from "../actions";

const initialState: AuthActionState = {};

export default function SignUpPage() {
  const [state, formAction, pending] = useActionState(signUp, initialState);

  return (
    <main style={{ maxWidth: "24rem" }}>
      <h1>Create your Marketly El Posts account</h1>
      <form action={formAction} style={{ display: "grid", gap: "0.75rem" }} noValidate>
        <label htmlFor="email">
          Email
          <input
            id="email"
            name="email"
            type="email"
            autoComplete="email"
            required
            dir="auto"
            style={{ display: "block", width: "100%", padding: "0.5rem", marginTop: "0.25rem" }}
          />
        </label>
        {state.fieldErrors?.email && (
          <p role="alert" style={{ color: "crimson", margin: 0 }}>
            {state.fieldErrors.email}
          </p>
        )}

        <label htmlFor="password">
          Password
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            style={{ display: "block", width: "100%", padding: "0.5rem", marginTop: "0.25rem" }}
          />
        </label>
        {state.fieldErrors?.password && (
          <p role="alert" style={{ color: "crimson", margin: 0 }}>
            {state.fieldErrors.password}
          </p>
        )}

        {state.formError && (
          <p role="alert" style={{ color: "crimson", margin: 0 }}>
            {state.formError}
          </p>
        )}

        <button type="submit" disabled={pending} style={{ padding: "0.5rem 1rem" }}>
          {pending ? "Working…" : "Sign up"}
        </button>
      </form>

      <p style={{ marginTop: "1rem" }}>
        Already have an account? <Link href="/sign-in">Sign in</Link>
      </p>
    </main>
  );
}
