import { create } from "zustand";
import type { components } from "@/types/openapi.generated";

export type User = components["schemas"]["UserResponse"];

type AuthState = {
  accessToken: string | null;
  user: User | null;
  status: "restoring" | "authenticated" | "anonymous";
  sessionVersion: number;
  setAccessToken: (accessToken: string) => void;
  setUser: (user: User) => void;
  clearSession: () => void;
};

export const useAuthStore = create<AuthState>((set) => ({
  accessToken: null,
  user: null,
  status: "restoring",
  sessionVersion: 0,
  setAccessToken: (accessToken) => set({ accessToken }),
  setUser: (user) => set({ user, status: "authenticated" }),
  clearSession: () =>
    set((state) => ({
      accessToken: null,
      user: null,
      status: "anonymous",
      sessionVersion: state.sessionVersion + 1,
    })),
}));
