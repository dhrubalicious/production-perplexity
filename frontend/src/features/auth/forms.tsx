import { zodResolver } from "@hookform/resolvers/zod";
import type { FieldValues, Path, UseFormRegisterReturn } from "react-hook-form";
import { useForm } from "react-hook-form";
import type { z } from "zod";
import type { ComponentProps, ReactNode } from "react";
import { LoaderCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiError, errorMessage } from "@/lib/apiClient";

export function useAuthForm<Values extends FieldValues>(
  schema: z.ZodType<Values, Values>,
  submit: (values: Values) => Promise<unknown>,
) {
  const form = useForm({ resolver: zodResolver(schema) });
  const onSubmit = form.handleSubmit(async (values) => {
    try {
      await submit(values);
    } catch (error) {
      let hasFieldError = false;
      if (error instanceof ApiError) {
        for (const [field, message] of Object.entries(error.fieldErrors)) {
          if (field in values) {
            form.setError(
              field as Path<Values>,
              { type: "server", message },
              { shouldFocus: !hasFieldError },
            );
            hasFieldError = true;
          }
        }
      }
      if (!hasFieldError)
        form.setError("root", { type: "server", message: errorMessage(error) });
    }
  });

  return { ...form, onSubmit };
}

export function AuthField({
  label,
  registration,
  error,
  hint,
  ...props
}: ComponentProps<typeof Input> & {
  label: string;
  registration: UseFormRegisterReturn;
  error?: string;
  hint?: string;
}) {
  const { name } = registration;
  const description = [hint && `${name}-hint`, error && `${name}-error`]
    .filter(Boolean)
    .join(" ");
  return (
    <div className="grid gap-2">
      <Label htmlFor={name}>{label}</Label>
      <Input
        id={name}
        aria-invalid={Boolean(error)}
        aria-describedby={description || undefined}
        {...props}
        {...registration}
      />
      {hint && (
        <p id={`${name}-hint`} className="text-xs text-muted-foreground">
          {hint}
        </p>
      )}
      <FormError id={`${name}-error`} message={error} />
    </div>
  );
}

export function FormError({ message, id }: { message?: string; id?: string }) {
  return message ? (
    <p id={id} className="text-sm text-destructive" role="alert">
      {message}
    </p>
  ) : null;
}

export function SubmitButton({
  pending,
  children,
}: {
  pending: boolean;
  children: ReactNode;
}) {
  return (
    <Button
      className="w-full"
      type="submit"
      disabled={pending}
      aria-busy={pending}
    >
      {pending && <LoaderCircle className="animate-spin" aria-hidden />}
      {children}
    </Button>
  );
}
