import { useLocation, useNavigate } from "react-router";
import { AuthLink, AuthPanel } from "@/components/layout/AuthLayout";
import { logout, resetPassword } from "@/features/auth/api";
import {
  AuthField,
  FormError,
  SubmitButton,
  useAuthForm,
} from "@/features/auth/forms";
import {
  resetPasswordSchema,
  verifyEmailSchema,
} from "@/features/auth/schemas";
import { useAuthStore } from "@/features/auth/store";
import { useEmailLink } from "@/hooks/use-email-link";

export function ResetPasswordPage() {
  const token = useEmailLink();
  const location = useLocation();
  const navigate = useNavigate();
  const {
    onSubmit,
    register,
    setValue,
    formState: { errors, isSubmitting },
  } = useAuthForm(resetPasswordSchema, async (values) => {
    await resetPassword(values);
    if (useAuthStore.getState().user) {
      await logout().catch(() => useAuthStore.getState().clearSession());
    }
    navigate(location.pathname, { replace: true, state: { reset: true } });
  });

  if (location.state?.reset) {
    return (
      <AuthPanel
        title="Password updated"
        description="You can now sign in with your new password."
      >
        <AuthLink to="/login">Continue to sign in</AuthLink>
      </AuthPanel>
    );
  }

  if (!verifyEmailSchema.safeParse({ token }).success) {
    return (
      <AuthPanel
        title="Reset link required"
        description="Open the password reset link from your email to continue."
      >
        <AuthLink to="/forgot-password">Request a reset link</AuthLink>
      </AuthPanel>
    );
  }

  return (
    <AuthPanel
      title="Reset your password"
      description="Choose a new password for your account."
    >
      <form
        className="grid gap-5"
        onSubmit={(event) => {
          setValue("token", token);
          void onSubmit(event);
        }}
        noValidate
      >
        <input type="hidden" {...register("token")} />
        <AuthField
          label="New password"
          type="password"
          autoComplete="new-password"
          registration={register("new_password")}
          error={errors.new_password?.message}
          hint="Use at least 15 characters."
        />
        <FormError message={errors.token?.message ?? errors.root?.message} />
        <SubmitButton pending={isSubmitting}>Update password</SubmitButton>
      </form>
    </AuthPanel>
  );
}
