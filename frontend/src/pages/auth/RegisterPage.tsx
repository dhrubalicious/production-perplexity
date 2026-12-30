import { useState } from "react";
import { Mail } from "lucide-react";
import { AuthLink, AuthPanel } from "@/components/layout/AuthLayout";
import { register as createAccount } from "@/features/auth/api";
import {
  AuthField,
  FormError,
  SubmitButton,
  useAuthForm,
} from "@/features/auth/forms";
import { registerSchema } from "@/features/auth/schemas";

export function RegisterPage() {
  const [sentTo, setSentTo] = useState<string>();
  const {
    onSubmit,
    register,
    formState: { errors, isSubmitting },
  } = useAuthForm(registerSchema, async (values) => {
    await createAccount({ ...values, full_name: values.full_name || null });
    setSentTo(values.email);
  });

  if (sentTo) {
    return (
      <AuthPanel
        title="Check your inbox"
        description={
          <>
            We sent a verification link to <strong>{sentTo}</strong>. Open it to
            verify your email.
          </>
        }
      >
        <Mail className="mb-6 size-9 text-primary" aria-hidden />
        <AuthLink to="/login">Back to sign in</AuthLink>
      </AuthPanel>
    );
  }

  return (
    <AuthPanel
      title="Create an account"
      description="Set up your account to get started."
      footer={
        <>
          Already have an account? <AuthLink to="/login">Sign in</AuthLink>
        </>
      }
    >
      <form className="grid gap-5" onSubmit={onSubmit} noValidate>
        <AuthField
          label="Full name (optional)"
          autoComplete="name"
          registration={register("full_name")}
          error={errors.full_name?.message}
        />
        <AuthField
          label="Email"
          type="email"
          autoComplete="email"
          registration={register("email")}
          error={errors.email?.message}
        />
        <AuthField
          label="Password"
          type="password"
          autoComplete="new-password"
          registration={register("password")}
          error={errors.password?.message}
          hint="Use at least 15 characters."
        />
        <FormError message={errors.root?.message} />
        <SubmitButton pending={isSubmitting}>Create account</SubmitButton>
      </form>
    </AuthPanel>
  );
}
