import { useState } from "react";
import { AuthLink, AuthPanel } from "@/components/layout/AuthLayout";
import { forgotPassword } from "@/features/auth/api";
import {
  AuthField,
  FormError,
  SubmitButton,
  useAuthForm,
} from "@/features/auth/forms";
import { forgotPasswordSchema } from "@/features/auth/schemas";

export function ForgotPasswordPage() {
  const [sent, setSent] = useState(false);
  const {
    onSubmit,
    register,
    formState: { errors, isSubmitting },
  } = useAuthForm(forgotPasswordSchema, async (values) => {
    await forgotPassword(values);
    setSent(true);
  });
  const back = <AuthLink to="/login">Back to sign in</AuthLink>;

  if (sent) {
    return (
      <AuthPanel
        title="Check your inbox"
        description="If your account is eligible, you’ll receive an email with a password reset link."
      >
        {back}
      </AuthPanel>
    );
  }

  return (
    <AuthPanel
      title="Forgot password?"
      description="Enter your email address to request a password reset link."
      footer={back}
    >
      <form className="grid gap-5" onSubmit={onSubmit} noValidate>
        <AuthField
          label="Email"
          type="email"
          autoComplete="email"
          registration={register("email")}
          error={errors.email?.message}
        />
        <FormError message={errors.root?.message} />
        <SubmitButton pending={isSubmitting}>Send reset link</SubmitButton>
      </form>
    </AuthPanel>
  );
}
