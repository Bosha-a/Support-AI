"use client";

import Link from "next/link";
import { useActionState } from "react";
import { requestPasswordReset, type AuthActionState } from "../actions";

const initialState: AuthActionState = {};

export default function ForgotPasswordPage() {
  const [state, formAction, pending] = useActionState(requestPasswordReset, initialState);

  return (
    <main style={{ maxWidth: "24rem" }}>
      <h1>Reset your password</h1>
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
        {state.formError && (
          <p role="alert" style={{ color: "crimson", margin: 0 }}>
            {state.formError}
          </p>
        )}
        {state.message && (
          <p role="status" style={{ margin: 0 }}>
            {state.message}
          </p>
        )}

        <button type="submit" disabled={pending} style={{ padding: "0.5rem 1rem" }}>
          {pending ? "Working…" : "Send reset link"}
        </button>
      </form>

      <p style={{ marginTop: "1rem" }}>
        <Link href="/sign-in">Back to sign in</Link>
      </p>
    </main>
  );
}
