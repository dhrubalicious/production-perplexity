import { LoaderCircle } from "lucide-react";
import {
  createBrowserRouter,
  Navigate,
  Outlet,
  useLocation,
  type RouteObject,
} from "react-router";
import { AuthLayout } from "@/components/layout/AuthLayout";
import { Brand } from "@/components/layout/Brand";
import { useAuthStore } from "@/features/auth/store";

function SessionSplash() {
  return (
    <main className="grid min-h-dvh place-items-center px-5">
      <div className="grid justify-items-center gap-5">
        <Brand />
        <div
          className="flex items-center gap-2 text-sm text-muted-foreground"
          role="status"
        >
          <LoaderCircle className="size-4 animate-spin" aria-hidden />
          Checking your session…
        </div>
      </div>
    </main>
  );
}

function SessionGate() {
  const status = useAuthStore((state) => state.status);
  return status === "restoring" ? <SessionSplash /> : <Outlet />;
}

export function ProtectedRoute() {
  const user = useAuthStore((state) => state.user);
  const { pathname, search, hash } = useLocation();
  return user ? (
    <Outlet />
  ) : (
    <Navigate to="/login" replace state={{ from: pathname + search + hash }} />
  );
}

export function GuestRoute() {
  const user = useAuthStore((state) => state.user);
  const location = useLocation();
  const from: unknown = location.state?.from;
  const redirect =
    typeof from === "string" &&
    from.startsWith("/") &&
    !from.startsWith("//") &&
    !from.includes("\\")
      ? from
      : "/";
  return user ? <Navigate to={redirect} replace /> : <Outlet />;
}

export const routes: RouteObject[] = [
  {
    element: <SessionGate />,
    HydrateFallback: SessionSplash,
    children: [
      {
        element: <AuthLayout />,
        children: [
          {
            element: <GuestRoute />,
            children: [
              {
                path: "/login",
                lazy: async () => ({
                  Component: (await import("@/pages/auth/LoginPage")).LoginPage,
                }),
              },
              {
                path: "/register",
                lazy: async () => ({
                  Component: (await import("@/pages/auth/RegisterPage"))
                    .RegisterPage,
                }),
              },
              {
                path: "/forgot-password",
                lazy: async () => ({
                  Component: (await import("@/pages/auth/ForgotPasswordPage"))
                    .ForgotPasswordPage,
                }),
              },
            ],
          },
          {
            path: "/verify-email",
            lazy: async () => ({
              Component: (await import("@/pages/auth/VerifyEmailPage"))
                .VerifyEmailPage,
            }),
          },
          {
            path: "/reset-password",
            lazy: async () => ({
              Component: (await import("@/pages/auth/ResetPasswordPage"))
                .ResetPasswordPage,
            }),
          },
        ],
      },
      {
        element: <ProtectedRoute />,
        children: [
          {
            lazy: async () => ({
              Component: (await import("@/app/AppShell")).AppShell,
            }),
            children: [
              {
                index: true,
                lazy: async () => ({
                  Component: (await import("@/pages/HomePage")).HomePage,
                }),
              },
            ],
          },
        ],
      },
      { path: "*", element: <Navigate to="/" replace /> },
    ],
  },
];

export const createAppRouter = () => createBrowserRouter(routes);
