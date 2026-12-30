import { delay, http, HttpResponse } from "msw";
import { describe, expect, it, vi } from "vitest";
import { useAuthStore, type User } from "@/features/auth/store";
import { authUrl, server } from "@/test/server";
import { apiClient, ApiError } from "./apiClient";

const user: User = {
  id: "0061989c-22ae-4e9e-9fb8-10b408bf4eba",
  email: "riley@example.com",
  role: "user",
  is_active: true,
  is_verified: true,
};

describe("apiClient", () => {
  it("shares one refresh and retries concurrent and late 401s with the rotated token", async () => {
    useAuthStore.getState().setAccessToken("expired");
    const refresh = vi.fn(async () => {
      await delay(20);
      return HttpResponse.json({
        access_token: "rotated",
        token_type: "bearer",
      });
    });
    const profile = vi.fn(async ({ request }: { request: Request }) => {
      expect(request.credentials).toBe("include");
      if (request.headers.get("Authorization") === "Bearer rotated") {
        return HttpResponse.json(user);
      }
      if (request.headers.get("x-test-delay")) await delay(70);
      return HttpResponse.json(
        { detail: "Expired access token." },
        { status: 401 },
      );
    });

    server.use(
      http.post(authUrl("refresh"), refresh),
      http.get(authUrl("me"), profile),
    );

    const users = await Promise.all(
      Array.from({ length: 5 }, (_, index) =>
        apiClient("/api/v1/auth/me", "get", {
          headers: index === 4 ? { "x-test-delay": "true" } : undefined,
        }),
      ),
    );

    expect(users).toEqual(Array.from({ length: 5 }, () => user));
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(profile).toHaveBeenCalledTimes(10);
    expect(useAuthStore.getState().accessToken).toBe("rotated");
  });

  it("clears the session if refresh fails without retrying the original request", async () => {
    useAuthStore.getState().setAccessToken("expired");
    useAuthStore.getState().setUser(user);
    const profile = vi.fn(() =>
      HttpResponse.json({ detail: "Expired." }, { status: 401 }),
    );
    const refresh = vi.fn(() =>
      HttpResponse.json({ detail: "Missing cookie." }, { status: 401 }),
    );
    server.use(
      http.get(authUrl("me"), profile),
      http.post(authUrl("refresh"), refresh),
    );

    await expect(apiClient("/api/v1/auth/me", "get")).rejects.toMatchObject({
      status: 401,
      message: "Expired.",
    });
    expect(profile).toHaveBeenCalledTimes(1);
    expect(refresh).toHaveBeenCalledTimes(1);
    expect(useAuthStore.getState()).toMatchObject({
      status: "anonymous",
      user: null,
      accessToken: null,
    });
  });

  it("stops after one retry if the rotated token is rejected", async () => {
    useAuthStore.getState().setAccessToken("expired");
    const profile = vi.fn(() =>
      HttpResponse.json({ detail: "Expired." }, { status: 401 }),
    );
    const refresh = vi.fn(() => HttpResponse.json({ access_token: "rotated" }));
    server.use(
      http.get(authUrl("me"), profile),
      http.post(authUrl("refresh"), refresh),
    );

    await expect(apiClient("/api/v1/auth/me", "get")).rejects.toMatchObject({
      status: 401,
    });
    expect(profile).toHaveBeenCalledTimes(2);
    expect(refresh).toHaveBeenCalledTimes(1);
  });

  it("parses the error envelope and FastAPI validation details", async () => {
    server.use(
      http.get(authUrl("me"), () =>
        HttpResponse.json(
          {
            error: {
              code: "FORBIDDEN",
              message: "Verify your email.",
              request_id: "req-123",
              details: { reason: "verification" },
            },
          },
          { status: 403 },
        ),
      ),
    );
    const profile = apiClient("/api/v1/auth/me", "get");
    await expect(profile).rejects.toBeInstanceOf(ApiError);
    await expect(profile).rejects.toMatchObject({
      status: 403,
      code: "FORBIDDEN",
      message: "Verify your email.",
      requestId: "req-123",
      details: { reason: "verification" },
    });

    server.use(
      http.get(authUrl("me"), () =>
        HttpResponse.json(
          {
            detail: [
              {
                loc: ["body", "email"],
                msg: "Value error, Invalid email",
                input: "bad",
              },
            ],
          },
          { status: 422, headers: { "X-Request-ID": "req-456" } },
        ),
      ),
    );
    await expect(apiClient("/api/v1/auth/me", "get")).rejects.toMatchObject({
      status: 422,
      requestId: "req-456",
      fieldErrors: { email: "Invalid email" },
    });
  });

  it("handles non-JSON proxy errors", async () => {
    server.use(
      http.get(
        authUrl("me"),
        () => new HttpResponse("Bad gateway", { status: 502 }),
      ),
    );
    await expect(apiClient("/api/v1/auth/me", "get")).rejects.toMatchObject({
      status: 502,
      code: "HTTP_502",
      message: "The request failed. Please try again.",
    });
  });
});
