// In development Vite proxies "/api" to the backend (see vite.config.ts), so the default
// works without CORS. Set VITE_API_BASE_URL only when the API lives on another origin.
const configuredApiBaseUrl = import.meta.env.VITE_API_BASE_URL?.trim();

export const apiBaseUrl = (configuredApiBaseUrl || "/api").replace(/\/$/, "");
