"use client";

import { useActionState } from "react";
import { resendConfirmation, type AuthActionState } from "../actions";

const initialState: AuthActionState = {};

export function ResendConfirmationForm({ email }: { email: string }) {
  const [state, formAction, pending] = useActionState(resendConfirmation, initialState);

  return (
    <form action={formAction} style={{ display: "grid", gap: "0.75rem", marginTop: "1rem" }}>
      {email ? (
        <input type="hidden" name="email" value={email} />
      ) : (
        <label htmlFor="resend-email">
          Email
          <input
            id="resend-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            dir="auto"
            style={{ display: "block", width: "100%", padding: "0.5rem", marginTop: "0.25rem" }}
          />
        </label>
      )}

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
        {pending ? "Working…" : "Resend confirmation email"}
      </button>
    </form>
  );
}
