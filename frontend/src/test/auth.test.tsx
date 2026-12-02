import { screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { baseRoutes, json, mockApi, userPayload } from "./fixtures";
import { renderApp } from "./render";

const signedOut = { ...baseRoutes, "GET /auth/me": () => json({ detail: "Sign in to continue." }, 401) };

describe("signing in", () => {
  it("sends signed-out visitors to sign in and back to where they were going", async () => {
    let signedIn = false;
    const api = mockApi({
      ...baseRoutes,
      "GET /auth/me": () =>
        signedIn ? json({ user: userPayload, auth: "session" }) : json({ detail: "Sign in to continue." }, 401),
      "POST /auth/login": ({ body }) => {
        expect(body).toEqual({ email: "alice@example.com", password: "correct horse battery" });
        signedIn = true;
        return json({ user: userPayload, auth: "session" });
      },
    });
    const { user } = renderApp("/history?q=books");

    expect(await screen.findByRole("heading", { name: "Sign in to Scrapable" })).toBeInTheDocument();
    expect(window.location.search).toBe("?next=%2Fhistory%3Fq%3Dbooks");
    expect(screen.queryByRole("navigation", { name: "Main" })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText("Email"), "alice@example.com");
    await user.type(screen.getByLabelText("Password"), "correct horse battery");
    await user.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByRole("heading", { name: "History" })).toBeInTheDocument();
    expect(window.location.pathname + window.location.search).toBe("/history?q=books");
    expect(api.calls).toContain("POST /auth/login");
  });

  it("shows sign-in errors", async () => {
    mockApi({ ...signedOut, "POST /auth/login": () => json({ detail: "That email and password don't match an account." }, 401) });
    const { user } = renderApp("/login");
    await user.type(await screen.findByLabelText("Email"), "a@b.co");
    await user.type(screen.getByLabelText("Password"), "wrong");
    await user.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("don't match an account");
  });

  it("explains GitHub errors and ignores off-site next links", async () => {
    mockApi({ ...signedOut, "GET /auth/providers": () => json({ password: true, registration: true, github: true }) });
    renderApp("/login?error=github-email&next=%2F%2Fevil.example");
    expect(await screen.findByRole("alert")).toHaveTextContent("verified email");
    expect(await screen.findByRole("link", { name: "Continue with GitHub" })).toHaveAttribute(
      "href",
      "/api/auth/github/start?next=%2F"
    );
  });

  it("creates an account", async () => {
    let created = false;
    mockApi({
      ...baseRoutes,
      "GET /auth/me": () => (created ? json({ user: userPayload, auth: "session" }) : json({}, 401)),
      "POST /auth/register": ({ body }) => {
        expect(body).toEqual({ email: "alice@example.com", password: "a long password", name: "Alice" });
        created = true;
        return json({ user: userPayload, auth: "session" }, 201);
      },
    });
    const { user } = renderApp("/signup");
    await user.type(await screen.findByLabelText(/Name/), "Alice");
    await user.type(screen.getByLabelText("Email"), "alice@example.com");
    await user.type(screen.getByLabelText("Password"), "a long password");
    await user.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("heading", { name: "Paste a page address" })).toBeInTheDocument();
  });

  it("says when sign-ups are closed", async () => {
    mockApi({ ...signedOut, "GET /auth/providers": () => json({ password: true, registration: false, github: false }) });
    renderApp("/signup");
    expect(await screen.findByText("New accounts are turned off on this server.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Create account" })).not.toBeInTheDocument();
  });

  it("signs out from the account menu", async () => {
    const api = mockApi({ ...baseRoutes, "POST /auth/logout": () => new Response(null, { status: 204 }) });
    const { user } = renderApp("/");
    await user.click(await screen.findByRole("button", { name: "Account menu for alice@example.com" }));
    await user.click(await screen.findByRole("menuitem", { name: "Sign out" }));
    expect(await screen.findByRole("heading", { name: "Sign in to Scrapable" })).toBeInTheDocument();
    expect(api.calls).toContain("POST /auth/logout");
  });

  it("returns to sign in when the session expires mid-visit", async () => {
    let expired = false;
    mockApi({
      ...baseRoutes,
      "GET /auth/me": () => (expired ? json({}, 401) : json({ user: userPayload, auth: "session" })),
      "GET /results": () => {
        expired = true;
        return json({ detail: "Sign in to continue." }, 401);
      },
    });
    renderApp("/history");
    expect(await screen.findByRole("heading", { name: "Sign in to Scrapable" })).toBeInTheDocument();
  });
});

describe("account page", () => {
  const accountRoutes = {
    ...baseRoutes,
    "GET /account/usage": () =>
      json({ scrapesToday: 12, dailyScrapeQuota: 500, monitors: 2, maxMonitors: 100, recipes: 3, maxRecipes: 200 }),
  };

  it("creates an API key, shows it once and revokes keys", async () => {
    let keys = [{ id: "k1", name: "Old", prefix: "sk_scr_abcde", createdAt: "2026-11-01T00:00:00Z", lastUsedAt: null }];
    const api = mockApi({
      ...accountRoutes,
      "GET /account/api-keys": () => json({ items: keys }),
      "POST /account/api-keys": ({ body }) => {
        expect(body).toEqual({ name: "Exports" });
        const created = { id: "k2", name: "Exports", prefix: "sk_scr_12345", createdAt: new Date().toISOString(), lastUsedAt: null };
        keys = [created, ...keys];
        return json({ ...created, key: "sk_scr_12345_full_secret" }, 201);
      },
      "DELETE /account/api-keys/k1": () => {
        keys = keys.filter((key) => key.id !== "k1");
        return new Response(null, { status: 204 });
      },
    });
    const { user } = renderApp("/account");

    expect(await screen.findByText("12")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Key name"), "Exports");
    await user.click(screen.getByRole("button", { name: "Create key" }));

    const notice = await screen.findByRole("status");
    expect(within(notice).getByText("sk_scr_12345_full_secret")).toBeInTheDocument();
    expect(within(notice).getByText(/won't be shown again/)).toBeInTheDocument();

    const oldKey = (await screen.findByText("Old")).closest("li")!;
    await user.click(within(oldKey).getByRole("button", { name: "Revoke" }));
    await user.click(await screen.findByRole("button", { name: "Revoke key" }));
    await waitFor(() => expect(api.calls).toContain("DELETE /account/api-keys/k1"));
  });

  it("deletes the account after typing the email", async () => {
    const api = mockApi({
      ...accountRoutes,
      "GET /account/api-keys": () => json({ items: [] }),
      "DELETE /account": ({ body }) => {
        expect(body).toEqual({ confirmEmail: "alice@example.com", password: "my password!" });
        return new Response(null, { status: 204 });
      },
    });
    const { user } = renderApp("/account");

    await user.click(await screen.findByRole("button", { name: "Delete account" }));
    const confirm = screen.getByRole("button", { name: "Delete everything" });
    expect(confirm).toBeDisabled();
    await user.type(screen.getByLabelText("Your email"), "alice@example.com");
    await user.type(screen.getByPlaceholderText("Password"), "my password!");
    await user.click(confirm);

    expect(await screen.findByRole("heading", { name: "Create your account" })).toBeInTheDocument();
    expect(api.calls).toContain("DELETE /account");
  });
});

describe("landing page", () => {
  it("greets signed-out visitors at / instead of redirecting", async () => {
    mockApi(signedOut);
    renderApp("/");
    expect(
      await screen.findByRole("heading", { level: 1, name: "Turn any web page into a table you can watch." })
    ).toBeInTheDocument();
    expect(screen.getAllByRole("link", { name: "Create a free account" })[0]).toHaveAttribute("href", "/signup");
    expect(window.location.pathname).toBe("/");
    expect(screen.queryByRole("navigation", { name: "Main" })).not.toBeInTheDocument();
  });
});
