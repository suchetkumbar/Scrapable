import { apiBaseUrl } from "@/lib/config";

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number, options?: ErrorOptions) {
    super(message, options);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Fired when the API says the session is gone, so the app can send people back to sign in. */
export const UNAUTHORIZED_EVENT = "scrapable:unauthorized";

export async function apiRequest<T>(path: string, init?: RequestInit): Promise<T> {
  const normalizedPath = path.startsWith("/") ? path : `/${path}`;
  let response: Response;

  try {
    response = await fetch(`${apiBaseUrl}${normalizedPath}`, {
      credentials: "include",
      ...init,
      headers: {
        Accept: "application/json",
        // Required on cookie-authenticated writes; it blocks cross-site request forgery.
        "X-Requested-With": "scrapable",
        ...init?.headers,
      },
    });
  } catch (error) {
    throw new ApiError(
      "Could not reach the Scrapable API. Check that the backend is running and try again.",
      0,
      { cause: error }
    );
  }

  if (!response.ok) {
    if (response.status === 401 && !normalizedPath.startsWith("/auth/")) {
      window.dispatchEvent(new Event(UNAUTHORIZED_EVENT));
    }
    throw new ApiError(await readErrorDetail(response), response.status);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

async function readErrorDetail(response: Response): Promise<string> {
  const fallback =
    response.status === 429
      ? "Too many requests. Please wait a moment and try again."
      : `Request failed with status ${response.status}.`;

  try {
    const payload: unknown = await response.json();
    if (payload && typeof payload === "object" && "detail" in payload) {
      const { detail } = payload as { detail: unknown };
      if (typeof detail === "string") return detail;
      if (Array.isArray(detail)) {
        const first = detail[0] as { msg?: unknown } | undefined;
        return typeof first?.msg === "string" ? `Invalid request: ${first.msg}` : "Invalid request.";
      }
    }
  } catch {
    // Non-JSON error bodies fall back to the generic message.
  }
  return fallback;
}
