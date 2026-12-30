import { useMutation } from "@tanstack/react-query";
import { ChevronDown, House, LogOut } from "lucide-react";
import { NavLink, Outlet } from "react-router";
import { Brand } from "@/components/layout/Brand";
import { ThemeToggle } from "@/components/layout/ThemeToggle";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { logout } from "@/features/auth/api";
import { FormError } from "@/features/auth/forms";
import { useAuthStore } from "@/features/auth/store";
import { errorMessage } from "@/lib/apiClient";

export function AppShell() {
  const user = useAuthStore((state) => state.user);
  const signOut = useMutation({ mutationFn: logout });
  if (!user) return null;

  const initials = (user.full_name?.trim() || user.email)
    .slice(0, 1)
    .toUpperCase();

  return (
    <div className="min-h-dvh md:grid md:grid-cols-[15rem_minmax(0,1fr)]">
      <aside className="hidden flex-col gap-10 border-r bg-card p-5 md:flex">
        <Brand />
        <nav aria-label="Workspace">
          <NavLink
            to="/"
            end
            className="flex items-center gap-3 rounded-lg bg-accent px-3 py-2.5 text-sm font-medium text-accent-foreground"
          >
            <House className="size-4" aria-hidden />
            Home
          </NavLink>
        </nav>
      </aside>
      <div>
        <header className="flex h-17 items-center justify-between gap-4 border-b bg-card px-4 sm:px-6">
          <div className="md:hidden">
            <Brand />
          </div>
          <span className="hidden text-sm font-medium md:block">Home</span>
          <div className="flex shrink-0 items-center gap-2">
            <ThemeToggle />
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button
                  variant="ghost"
                  className="gap-1.5 px-1.5"
                  aria-label="Account menu"
                >
                  <span
                    className="grid size-7 place-items-center rounded-full bg-accent text-xs font-semibold text-accent-foreground"
                    aria-hidden
                  >
                    {initials}
                  </span>
                  <ChevronDown
                    className="size-3.5 text-muted-foreground"
                    aria-hidden
                  />
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="min-w-52 max-w-80">
                <DropdownMenuLabel className="truncate">
                  {user.email}
                </DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem
                  onSelect={() => signOut.mutate()}
                  disabled={signOut.isPending}
                >
                  <LogOut aria-hidden />
                  {signOut.isPending ? "Signing out…" : "Sign out"}
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </div>
        </header>
        <main className="mx-auto w-full max-w-5xl p-5 pt-12 sm:p-10 sm:pt-16">
          <FormError
            message={signOut.isError ? errorMessage(signOut.error) : undefined}
          />
          <Outlet />
        </main>
      </div>
    </div>
  );
}
