"use client";

import Link from "next/link";
import { useActionState } from "react";
import { resendConfirmation, signIn, type AuthActionState } from "../actions";

const initialState: AuthActionState = {};

export function SignInForm({ next }: { next: string }) {
  const [state, formAction, pending] = useActionState(signIn, initialState);
  const [resendState, resendAction, resendPending] = useActionState(
    resendConfirmation,
    initialState,
  );

  return (
    <main style={{ maxWidth: "24rem" }}>
      <h1>Sign in to Marketly El Posts</h1>
      <form action={formAction} style={{ display: "grid", gap: "0.75rem" }} noValidate>
        <input type="hidden" name="next" value={next} />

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
            autoComplete="current-password"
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
          {pending ? "Working…" : "Sign in"}
        </button>
      </form>

      {state.unconfirmedEmail && (
        <form action={resendAction} style={{ marginTop: "0.75rem" }}>
          <input type="hidden" name="email" value={state.unconfirmedEmail} />
          <button type="submit" disabled={resendPending} style={{ padding: "0.5rem 1rem" }}>
            {resendPending ? "Working…" : "Resend confirmation email"}
          </button>
          {resendState.message && (
            <p role="status" style={{ marginTop: "0.5rem" }}>
              {resendState.message}
            </p>
          )}
          {resendState.formError && (
            <p role="alert" style={{ color: "crimson", marginTop: "0.5rem" }}>
              {resendState.formError}
            </p>
          )}
        </form>
      )}

      <p style={{ marginTop: "1rem" }}>
        <Link href="/forgot-password">Forgot password?</Link>
      </p>
      <p>
        Need an account? <Link href="/sign-up">Sign up</Link>
      </p>
    </main>
  );
}
