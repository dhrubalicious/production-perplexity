import { z } from "zod";

const email = z.string().trim().pipe(z.email("Enter a valid email address."));

const newPassword = z
  .string()
  .refine((value) => [...value].length >= 15, "Use at least 15 characters.")
  .refine((value) => [...value].length <= 128, "Use 128 characters or fewer.")
  .refine(
    (value) =>
      new Set(value.trim()).size > 1 &&
      !["password12345678", "123456789012345", "qwertyuiop12345"].includes(
        value.toLowerCase(),
      ),
    "Choose a less predictable password.",
  );

const token = z
  .string()
  .regex(/^[a-zA-Z0-9_-]{32,256}$/, "Open a valid link from your email.");

export const loginSchema = z.object({
  email,
  password: z
    .string()
    .min(1, "Enter your password.")
    .refine(
      (value) => [...value].length <= 128,
      "Use 128 characters or fewer.",
    ),
});

export const registerSchema = z.object({
  email,
  full_name: z
    .string()
    .trim()
    .refine(
      (value) => [...value].length <= 120,
      "Use 120 characters or fewer.",
    ),
  password: newPassword,
});

export const verifyEmailSchema = z.object({ token });
export const forgotPasswordSchema = z.object({ email });
export const resetPasswordSchema = z.object({
  token,
  new_password: newPassword,
});
