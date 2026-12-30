import { useAuthStore } from "@/features/auth/store";
import { apiBaseUrl } from "@/lib/env";
import type { components, paths } from "@/types/openapi.generated";

type ApiPath = Extract<keyof paths, `/api/v1/${string}`>;
type ApiMethod<Path extends ApiPath> = {
  [Method in keyof paths[Path]]: paths[Path][Method] extends {
    responses: unknown;
  }
    ? Method
    : never;
}[keyof paths[Path]];

type JsonContent<Response> = Response extends {
  content: { "application/json": infer Json };
}
  ? Json
  : void;
type SuccessStatus<Responses> = {
  [Status in keyof Responses]: Status extends number
    ? `${Status}` extends `2${string}`
      ? Status
      : never
    : never;
}[keyof Responses];
type Success<Operation> = Operation extends { responses: infer Responses }
  ? JsonContent<Responses[SuccessStatus<Responses>]>
  : never;

type RequestOptions = {
  auth?: boolean;
  headers?: HeadersInit;
  signal?: AbortSignal;
};

type OptionsFor<Operation> = Operation extends {
  requestBody: { content: { "application/json": infer Json } };
}
  ? [options: RequestOptions & { json: Json }]
  : [options?: RequestOptions & { json?: never }];

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

type ErrorDetail = components["schemas"]["ErrorDetail"];

export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: ErrorDetail["code"],
    message: ErrorDetail["message"],
    public readonly requestId?: string,
    public readonly details?: Record<string, unknown>,
    public readonly fieldErrors: Record<string, string> = {},
  ) {
    super(message);
    this.name = "ApiError";
  }

  static async fromResponse(response: Response) {
    const body: unknown = await response.json().catch(() => null);
    const data = isRecord(body) ? body : {};
    const error = isRecord(data.error) ? data.error : {};
    const details = isRecord(error.details) ? error.details : undefined;
    const issues = Array.isArray(data.detail) ? data.detail : details?.errors;
    const fieldErrors = new Map<string, string>();

    if (Array.isArray(issues)) {
      for (const issue of issues) {
        if (
          !isRecord(issue) ||
          !Array.isArray(issue.loc) ||
          typeof issue.msg !== "string"
        ) {
          continue;
        }
        const field = issue.loc[0] === "body" ? issue.loc[1] : undefined;
        if (typeof field === "string" && !fieldErrors.has(field)) {
          fieldErrors.set(field, issue.msg.replace(/^Value error, /, ""));
        }
      }
    }

    let message = "The request failed. Please try again.";
    if (typeof error.message === "string") {
      message = error.message;
    } else if (typeof data.detail === "string") {
      message = data.detail;
    } else if (fieldErrors.size) {
      message = "Check the highlighted fields and try again.";
    }

    return new ApiError(
      response.status,
      typeof error.code === "string" ? error.code : `HTTP_${response.status}`,
      message,
      typeof error.request_id === "string"
        ? error.request_id
        : (response.headers.get("x-request-id") ?? undefined),
      details,
      Object.fromEntries(fieldErrors),
    );
  }
}

const auth = useAuthStore.getState;
let refreshFlight: Promise<string | null> | undefined;
let logoutFlight: Promise<void> | undefined;

export function refreshSession(): Promise<string | null> {
  if (logoutFlight) return Promise.resolve(null);
  if (refreshFlight) return refreshFlight;

  const { sessionVersion } = auth();
  refreshFlight = apiClient("/api/v1/auth/refresh", "post", { auth: false })
    .then(({ access_token }) => {
      if (auth().sessionVersion !== sessionVersion) return null;
      auth().setAccessToken(access_token);
      return access_token;
    })
    .catch(() => {
      if (auth().sessionVersion === sessionVersion) auth().clearSession();
      return null;
    })
    .finally(() => {
      refreshFlight = undefined;
    });
  return refreshFlight;
}

export function endSession(): Promise<void> {
  logoutFlight ??= (async () => {
    // Wait for any cookie rotation before sending the logout request.
    await refreshFlight;
    await apiClient("/api/v1/auth/logout", "post", { auth: false });
    auth().clearSession();
  })().finally(() => {
    logoutFlight = undefined;
  });
  return logoutFlight;
}

export async function apiClient<
  Path extends ApiPath,
  Method extends ApiMethod<Path>,
>(
  path: Path,
  method: Method,
  ...[options]: OptionsFor<paths[Path][Method]>
): Promise<Success<paths[Path][Method]>> {
  const withAuth = options?.auth ?? true;
  const { accessToken, sessionVersion } = auth();
  const url = new URL(
    apiBaseUrl + path.slice("/api/v1".length),
    window.location.origin,
  );
  const body =
    options?.json === undefined ? undefined : JSON.stringify(options.json);

  function send(token: string | null) {
    const headers = new Headers(options?.headers);
    headers.set("Accept", "application/json");
    if (body !== undefined) headers.set("Content-Type", "application/json");
    if (withAuth && token) headers.set("Authorization", `Bearer ${token}`);
    return fetch(url, {
      method: String(method).toUpperCase(),
      credentials: "include",
      headers,
      body,
      signal: options?.signal,
    });
  }

  let response = await send(accessToken);
  if (
    response.status === 401 &&
    withAuth &&
    !logoutFlight &&
    auth().sessionVersion === sessionVersion
  ) {
    // A late 401 can arrive after another request has already rotated the token.
    const currentToken = auth().accessToken;
    const retryToken =
      currentToken !== accessToken ? currentToken : await refreshSession();
    if (
      retryToken &&
      !logoutFlight &&
      auth().sessionVersion === sessionVersion
    ) {
      response = await send(retryToken);
      if (
        response.status === 401 &&
        auth().sessionVersion === sessionVersion &&
        auth().accessToken === retryToken
      ) {
        auth().clearSession();
      }
    }
  }

  if (!response.ok) throw await ApiError.fromResponse(response);
  return response.status === 204
    ? (undefined as Success<paths[Path][Method]>)
    : response.json();
}

export function errorMessage(error: unknown) {
  return error instanceof ApiError
    ? error.message
    : "Unable to complete the request. Please try again.";
}
