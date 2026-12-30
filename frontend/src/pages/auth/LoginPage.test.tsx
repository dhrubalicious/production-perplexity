import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { createMemoryRouter, RouterProvider } from "react-router";
import { expect, it, vi } from "vitest";
import { AppProviders } from "@/app/providers";
import { routes } from "@/app/router";
import { authUrl, server } from "@/test/server";

async function openLogin() {
  const refresh = vi.fn(() =>
    HttpResponse.json({ detail: "Missing cookie." }, { status: 401 }),
  );
  server.use(http.post(authUrl("refresh"), refresh));
  const router = createMemoryRouter(routes, { initialEntries: ["/"] });
  render(
    <AppProviders>
      <RouterProvider router={router} />
    </AppProviders>,
  );
  await screen.findByRole("heading", { name: "Sign in" });
  return { user: userEvent.setup(), refresh };
}

async function enterCredentials(user: ReturnType<typeof userEvent.setup>) {
  await user.type(screen.getByLabelText("Email"), "riley@example.com");
  await user.type(
    screen.getByLabelText("Password"),
    "correct horse battery staple",
  );
}

it("signs in and opens the protected workspace", async () => {
  const login = vi.fn(async ({ request }: { request: Request }) => {
    expect(await request.json()).toEqual({
      email: "riley@example.com",
      password: "correct horse battery staple",
    });
    expect(request.credentials).toBe("include");
    return HttpResponse.json({
      access_token: "signed-in",
      token_type: "bearer",
    });
  });
  server.use(
    http.post(authUrl("login"), login),
    http.get(authUrl("me"), ({ request }) => {
      expect(request.headers.get("Authorization")).toBe("Bearer signed-in");
      return HttpResponse.json({
        id: "0061989c-22ae-4e9e-9fb8-10b408bf4eba",
        email: "riley@example.com",
        full_name: "Riley",
        role: "user",
        is_active: true,
        is_verified: true,
      });
    }),
  );

  const { user } = await openLogin();
  await enterCredentials(user);
  await user.click(screen.getByRole("button", { name: "Sign in" }));

  expect(
    await screen.findByRole("heading", { name: "Welcome, Riley" }),
  ).toBeVisible();
  expect(login).toHaveBeenCalledTimes(1);
});

it("shows an invalid credentials message without refreshing again", async () => {
  server.use(
    http.post(authUrl("login"), () =>
      HttpResponse.json(
        {
          error: {
            code: "UNAUTHORIZED",
            message: "Invalid email or password.",
          },
        },
        { status: 401 },
      ),
    ),
  );

  const { user, refresh } = await openLogin();
  await enterCredentials(user);
  await user.click(screen.getByRole("button", { name: "Sign in" }));

  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Invalid email or password.",
  );
  expect(refresh).toHaveBeenCalledTimes(1);
  expect(screen.getByRole("button", { name: "Sign in" })).toBeEnabled();
});

it("shows field validation before sending a request", async () => {
  const login = vi.fn(() => HttpResponse.json({ access_token: "unexpected" }));
  server.use(http.post(authUrl("login"), login));
  const { user } = await openLogin();

  await user.type(screen.getByLabelText("Email"), "invalid");
  await user.click(screen.getByRole("button", { name: "Sign in" }));

  expect(await screen.findByText("Enter a valid email address.")).toBeVisible();
  expect(screen.getByText("Enter your password.")).toBeVisible();
  expect(screen.getByLabelText("Email")).toHaveAttribute(
    "aria-invalid",
    "true",
  );
  expect(login).not.toHaveBeenCalled();
});
