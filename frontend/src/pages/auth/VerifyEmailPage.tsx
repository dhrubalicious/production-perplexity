import { CheckCircle2 } from "lucide-react";
import { useLocation, useNavigate } from "react-router";
import { AuthLink, AuthPanel } from "@/components/layout/AuthLayout";
import { verifyEmail } from "@/features/auth/api";
import { FormError, SubmitButton, useAuthForm } from "@/features/auth/forms";
import { verifyEmailSchema } from "@/features/auth/schemas";
import { useAuthStore } from "@/features/auth/store";
import { useEmailLink } from "@/hooks/use-email-link";
import { apiClient } from "@/lib/apiClient";

export function VerifyEmailPage() {
  const token = useEmailLink();
  const location = useLocation();
  const navigate = useNavigate();
  const user = useAuthStore((state) => state.user);
  const {
    onSubmit,
    register,
    setValue,
    formState: { errors, isSubmitting },
  } = useAuthForm(verifyEmailSchema, async (data) => {
    await verifyEmail(data);
    if (user) {
      const { sessionVersion } = useAuthStore.getState();
      const updatedUser = await apiClient("/api/v1/auth/me", "get").catch(
        () => null,
      );
      if (
        updatedUser &&
        useAuthStore.getState().sessionVersion === sessionVersion
      ) {
        useAuthStore.getState().setUser(updatedUser);
      }
    }
    navigate(location.pathname, { replace: true, state: { verified: true } });
  });

  const back = (
    <AuthLink to={user ? "/" : "/login"}>
      {user ? "Return to workspace" : "Continue to sign in"}
    </AuthLink>
  );

  if (location.state?.verified) {
    return (
      <AuthPanel
        title="Email verified"
        description="Your email address is confirmed."
      >
        <CheckCircle2 className="mb-6 size-9 text-primary" aria-hidden />
        {back}
      </AuthPanel>
    );
  }

  if (!verifyEmailSchema.safeParse({ token }).success) {
    return (
      <AuthPanel
        title="Verification link required"
        description="Open the verification link from your email to continue."
      >
        {back}
      </AuthPanel>
    );
  }

  return (
    <AuthPanel
      title="Verify your email"
      description="Confirm your email address to finish setting up your account."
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
        <FormError message={errors.token?.message ?? errors.root?.message} />
        <SubmitButton pending={isSubmitting}>Verify email</SubmitButton>
      </form>
    </AuthPanel>
  );
}
