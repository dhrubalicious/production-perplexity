import { apiClient, endSession, refreshSession } from "@/lib/apiClient";
import type { components } from "@/types/openapi.generated";
import { useAuthStore } from "./store";

type Schemas = components["schemas"];

const guest = { auth: false };
const getCurrentUser = () => apiClient("/api/v1/auth/me", "get");

export const register = (json: Schemas["RegisterRequest"]) =>
  apiClient("/api/v1/auth/register", "post", { ...guest, json });

export const verifyEmail = (json: Schemas["VerifyEmailRequest"]) =>
  apiClient("/api/v1/auth/verify-email", "post", { ...guest, json });

export const forgotPassword = (json: Schemas["ForgotPasswordRequest"]) =>
  apiClient("/api/v1/auth/forgot-password", "post", { ...guest, json });

export const resetPassword = (json: Schemas["ResetPasswordRequest"]) =>
  apiClient("/api/v1/auth/reset-password", "post", { ...guest, json });

export const resendVerification = () =>
  apiClient("/api/v1/auth/resend-verification", "post");

export const logout = endSession;

export async function login(json: Schemas["LoginRequest"]) {
  const { access_token } = await apiClient("/api/v1/auth/login", "post", {
    ...guest,
    json,
  });
  useAuthStore.getState().setAccessToken(access_token);
  try {
    useAuthStore.getState().setUser(await getCurrentUser());
  } catch (error) {
    await endSession().catch(() => useAuthStore.getState().clearSession());
    throw error;
  }
}

let restoreFlight: Promise<void> | undefined;

export function restoreSession() {
  if (useAuthStore.getState().status !== "restoring") return;
  restoreFlight ??= (async () => {
    if (!(await refreshSession())) return;
    try {
      useAuthStore.getState().setUser(await getCurrentUser());
    } catch {
      useAuthStore.getState().clearSession();
    }
  })().finally(() => {
    restoreFlight = undefined;
  });
  return restoreFlight;
}
