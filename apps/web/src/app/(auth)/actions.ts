"use server";

import { redirect } from "next/navigation";
import { safeNext } from "@/lib/auth/safe-next";
import {
  firstFieldErrors,
  newPasswordSchema,
  resetRequestSchema,
  signInSchema,
  signUpSchema,
} from "@/lib/auth/validation";
import { createServerSupabase } from "@/lib/supabase/server";

export type AuthActionState = {
  fieldErrors?: Record<string, string>;
  formError?: string;
  message?: string;
  unconfirmedEmail?: string;
};

type AuthLikeError = {
  code?: string;
  message?: string;
  status?: number;
};

function isRateLimitError(error: AuthLikeError | null | undefined): boolean {
  return (
    error?.status === 429 ||
    error?.code === "over_request_rate_limit" ||
    error?.code === "over_email_send_rate_limit"
  );
}

export async function signUp(
  _prevState: AuthActionState,
  formData: FormData,
): Promise<AuthActionState> {
  const parsed = signUpSchema.safeParse({
    email: formData.get("email"),
    password: formData.get("password"),
  });

  if (!parsed.success) {
    return { fieldErrors: firstFieldErrors(parsed) };
  }

  const supabase = await createServerSupabase();
  const { error } = await supabase.auth.signUp({
    email: parsed.data.email,
    password: parsed.data.password,
  });

  if (isRateLimitError(error)) {
    return { formError: "Too many attempts. Try again in a few minutes." };
  }

  redirect(`/check-email?email=${encodeURIComponent(parsed.data.email)}`);
}

export async function signIn(
  _prevState: AuthActionState,
  formData: FormData,
): Promise<AuthActionState> {
  const parsed = signInSchema.safeParse({
    email: formData.get("email"),
    password: formData.get("password"),
  });

  if (!parsed.success) {
    return { fieldErrors: firstFieldErrors(parsed) };
  }

  const supabase = await createServerSupabase();
  const { error } = await supabase.auth.signInWithPassword({
    email: parsed.data.email,
    password: parsed.data.password,
  });

  if (error) {
    if (isRateLimitError(error)) {
      return { formError: "Too many attempts. Try again in a few minutes." };
    }
    if (error.code === "email_not_confirmed") {
      return {
        formError: "Confirm your email first. We can resend the link.",
        unconfirmedEmail: parsed.data.email,
      };
    }
    return { formError: "Email or password is incorrect." };
  }

  const rawNext = formData.get("next");
  redirect(safeNext(typeof rawNext === "string" ? rawNext : null));
}

export async function resendConfirmation(
  _prevState: AuthActionState,
  formData: FormData,
): Promise<AuthActionState> {
  const parsed = resetRequestSchema.safeParse({
    email: formData.get("email"),
  });

  if (!parsed.success) {
    return { fieldErrors: firstFieldErrors(parsed) };
  }

  const supabase = await createServerSupabase();
  const { error } = await supabase.auth.resend({
    type: "signup",
    email: parsed.data.email,
  });

  if (isRateLimitError(error)) {
    return { formError: "Too many attempts. Try again in a few minutes." };
  }

  return { message: "Check your email to confirm your account." };
}

export async function signOut(): Promise<never> {
  const supabase = await createServerSupabase();
  await supabase.auth.signOut({ scope: "local" });
  redirect("/sign-in");
}

export async function requestPasswordReset(
  _prevState: AuthActionState,
  formData: FormData,
): Promise<AuthActionState> {
  const parsed = resetRequestSchema.safeParse({
    email: formData.get("email"),
  });

  if (!parsed.success) {
    return { fieldErrors: firstFieldErrors(parsed) };
  }

  const supabase = await createServerSupabase();
  const { error } = await supabase.auth.resetPasswordForEmail(parsed.data.email);
  if (error) {
    console.warn("resetPasswordForEmail error code:", error.code ?? "unknown");
  }

  return { message: "If an account exists for that email, we sent a reset link." };
}

export async function updatePassword(
  _prevState: AuthActionState,
  formData: FormData,
): Promise<AuthActionState> {
  const supabase = await createServerSupabase();
  const { data } = await supabase.auth.getClaims();
  if (!data?.claims) {
    redirect("/forgot-password");
  }

  const parsed = newPasswordSchema.safeParse({
    password: formData.get("password"),
  });

  if (!parsed.success) {
    return { fieldErrors: firstFieldErrors(parsed) };
  }

  const { error } = await supabase.auth.updateUser({
    password: parsed.data.password,
  });

  if (error) {
    if (isRateLimitError(error)) {
      return { formError: "Too many attempts. Try again in a few minutes." };
    }
    return { formError: "Could not update your password. Request a new reset link." };
  }

  redirect("/?message=Your%20password%20was%20updated.");
}
