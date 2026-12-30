import type { ReactNode } from "react";
import { Link, Outlet } from "react-router";
import { Brand } from "./Brand";
import { ThemeToggle } from "./ThemeToggle";

export function AuthLayout() {
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[minmax(20rem,0.9fr)_1.1fr]">
      <aside className="auth-panel relative hidden overflow-hidden p-10 lg:block">
        <div className="relative z-10">
          <Brand />
        </div>
      </aside>
      <div className="flex min-h-dvh flex-col">
        <header className="flex items-center justify-between px-5 py-4 sm:px-8">
          <div className="lg:invisible">
            <Brand />
          </div>
          <ThemeToggle />
        </header>
        <main className="grid flex-1 content-center justify-items-center px-6 pt-8 pb-20">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

export function AuthPanel({
  title,
  description,
  children,
  footer,
}: {
  title: string;
  description: ReactNode;
  children: ReactNode;
  footer?: ReactNode;
}) {
  return (
    <section className="w-full max-w-sm" aria-labelledby="auth-heading">
      <div className="mb-8 space-y-3">
        <h1 id="auth-heading" className="text-4xl font-semibold tracking-tight">
          {title}
        </h1>
        <p className="text-sm leading-relaxed text-muted-foreground">
          {description}
        </p>
      </div>
      {children}
      {footer && <p className="mt-7 text-sm text-muted-foreground">{footer}</p>}
    </section>
  );
}

export function AuthLink({
  to,
  children,
}: {
  to: string;
  children: ReactNode;
}) {
  return (
    <Link className="auth-link" to={to}>
      {children}
    </Link>
  );
}
