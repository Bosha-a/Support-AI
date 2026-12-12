"use client";

import { useActionState } from "react";
import { updatePassword, type AuthActionState } from "../actions";

const initialState: AuthActionState = {};

export function ResetPasswordForm({ subject }: { subject: string }) {
  const [state, formAction, pending] = useActionState(updatePassword, initialState);

  return (
    <main style={{ maxWidth: "24rem" }}>
      <h1>Set a new password</h1>
      <form action={formAction} style={{ display: "grid", gap: "0.75rem" }} noValidate>
        <input type="hidden" name="subject" value={subject} />
        <label htmlFor="password">
          New password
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
          {pending ? "Working…" : "Update password"}
        </button>
      </form>
    </main>
  );
}
