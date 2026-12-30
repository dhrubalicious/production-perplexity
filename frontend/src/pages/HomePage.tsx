import { useMutation } from "@tanstack/react-query";
import { Mail, ShieldCheck } from "lucide-react";
import { Button } from "@/components/ui/button";
import { resendVerification } from "@/features/auth/api";
import { FormError } from "@/features/auth/forms";
import { useAuthStore } from "@/features/auth/store";
import { errorMessage } from "@/lib/apiClient";

export function HomePage() {
  const user = useAuthStore((state) => state.user);
  const resend = useMutation({ mutationFn: resendVerification });
  if (!user) return null;

  return (
    <div className="space-y-7">
      <h1 className="text-4xl font-semibold tracking-tight sm:text-5xl">
        {user.full_name?.trim()
          ? `Welcome, ${user.full_name.trim()}`
          : "Welcome"}
      </h1>
      <section
        className="flex max-w-xl items-start gap-4 rounded-2xl border bg-card p-5 sm:p-6"
        aria-labelledby="email-status"
      >
        <div className="grid size-10 shrink-0 place-items-center rounded-xl bg-accent text-accent-foreground">
          {user.is_verified ? (
            <ShieldCheck className="size-5" aria-hidden />
          ) : (
            <Mail className="size-5" aria-hidden />
          )}
        </div>
        <div className="min-w-0 space-y-2">
          <h2 className="font-semibold" id="email-status">
            {user.is_verified ? "Email verified" : "Verify your email"}
          </h2>
          <p className="text-sm break-words text-muted-foreground">
            {user.is_verified
              ? user.email
              : "Check your inbox for the link to verify your account."}
          </p>
          {!user.is_verified && (
            <div className="space-y-2">
              <Button
                size="sm"
                variant="outline"
                disabled={resend.isPending}
                onClick={() => resend.mutate()}
              >
                {resend.isPending ? "Sending…" : "Resend verification"}
              </Button>
              {resend.data && (
                <p className="text-sm text-muted-foreground" role="status">
                  {resend.data.message}
                </p>
              )}
              <FormError
                message={
                  resend.isError ? errorMessage(resend.error) : undefined
                }
              />
            </div>
          )}
        </div>
      </section>
    </div>
  );
}
