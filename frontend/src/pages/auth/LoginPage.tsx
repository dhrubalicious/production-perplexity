import { AuthLink, AuthPanel } from "@/components/layout/AuthLayout";
import { login } from "@/features/auth/api";
import {
  AuthField,
  FormError,
  SubmitButton,
  useAuthForm,
} from "@/features/auth/forms";
import { loginSchema } from "@/features/auth/schemas";

export function LoginPage() {
  const {
    onSubmit,
    register,
    formState: { errors, isSubmitting },
  } = useAuthForm(loginSchema, login);
  return (
    <AuthPanel
      title="Sign in"
      description="Enter your email and password to access your workspace."
      footer={
        <>
          New here? <AuthLink to="/register">Create an account</AuthLink>
        </>
      }
    >
      <form className="grid gap-5" onSubmit={onSubmit} noValidate>
        <AuthField
          label="Email"
          type="email"
          autoComplete="email"
          registration={register("email")}
          error={errors.email?.message}
        />
        <div className="grid gap-2">
          <AuthField
            label="Password"
            type="password"
            autoComplete="current-password"
            registration={register("password")}
            error={errors.password?.message}
          />
          <div className="justify-self-end text-sm">
            <AuthLink to="/forgot-password">Forgot password?</AuthLink>
          </div>
        </div>
        <FormError message={errors.root?.message} />
        <SubmitButton pending={isSubmitting}>Sign in</SubmitButton>
      </form>
    </AuthPanel>
  );
}
