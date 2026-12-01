import { apiRequest } from "@/lib/api/client";
import type { ApiKey, ApiKeyCreated, AuthProviders, Me, Usage, User } from "@/lib/api/types";

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const getMe = () => apiRequest<Me>("/auth/me");
export const getProviders = () => apiRequest<AuthProviders>("/auth/providers");
export const login = (email: string, password: string) => apiRequest<Me>("/auth/login", json("POST", { email, password }));
export const register = (email: string, password: string, name: string) =>
  apiRequest<Me>("/auth/register", json("POST", { email, password, name }));
export const logout = () => apiRequest<void>("/auth/logout", { method: "POST" });

export const updateProfile = (name: string) => apiRequest<User>("/account", json("PATCH", { name }));
export const changePassword = (currentPassword: string | null, newPassword: string) =>
  apiRequest<void>("/account/password", json("POST", { currentPassword, newPassword }));
export const deleteAccount = (confirmEmail: string, password: string | null) =>
  apiRequest<void>("/account", json("DELETE", { confirmEmail, password }));
export const getUsage = () => apiRequest<Usage>("/account/usage");
export const listApiKeys = () => apiRequest<{ items: ApiKey[] }>("/account/api-keys").then((data) => data.items);
export const createApiKey = (name: string) => apiRequest<ApiKeyCreated>("/account/api-keys", json("POST", { name }));
export const revokeApiKey = (id: string) =>
  apiRequest<void>(`/account/api-keys/${encodeURIComponent(id)}`, { method: "DELETE" });

/** Where to go after signing in: only same-site paths, never an open redirect. */
export function safeNext(value: string | null): string {
  return value && value.startsWith("/") && !value.startsWith("//") && !value.includes("\\") ? value : "/";
}

export const MIN_PASSWORD_LENGTH = 10;
