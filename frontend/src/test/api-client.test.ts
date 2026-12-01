import { describe, expect, it, vi } from "vitest";

import { ApiError, apiRequest } from "@/lib/api/client";
import { json } from "./fixtures";

describe("apiRequest", () => {
  it("returns parsed JSON on success", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ ok: true }));
    await expect(apiRequest("/thing")).resolves.toEqual({ ok: true });
    expect(globalThis.fetch).toHaveBeenCalledWith("/api/thing", expect.anything());
  });

  it("surfaces string error details", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(json({ detail: "Nope." }, 400));
    await expect(apiRequest("/thing")).rejects.toMatchObject({ message: "Nope.", status: 400 });
  });

  it("summarises validation errors", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      json({ detail: [{ msg: "Input should be a valid URL" }] }, 422)
    );
    await expect(apiRequest("/thing")).rejects.toThrow("Invalid request: Input should be a valid URL");
  });

  it("uses a friendly message for rate limits without a JSON body", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("slow down", { status: 429 }));
    await expect(apiRequest("/thing")).rejects.toThrow(/too many requests/i);
  });

  it("wraps network failures", async () => {
    vi.spyOn(globalThis, "fetch").mockRejectedValue(new TypeError("Failed to fetch"));
    const error = await apiRequest("/thing").catch((caught: unknown) => caught);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
    expect((error as ApiError).message).toMatch(/could not reach/i);
  });
});
