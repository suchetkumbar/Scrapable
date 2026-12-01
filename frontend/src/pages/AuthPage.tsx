import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Github } from "lucide-react";
import { useId, useState, type FormEvent } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";

import { Button } from "@/components/ui/button";
import { useAuth } from "@/hooks/use-auth";
import { apiBaseUrl } from "@/lib/config";
import { getProviders, login, MIN_PASSWORD_LENGTH, register, safeNext } from "@/lib/auth";

const GITHUB_ERRORS: Record<string, string> = {
  github: "GitHub sign-in didn't complete. Try again.",
  "github-state": "That sign-in link expired. Start again.",
  "github-email": "Your GitHub account needs a verified email address.",
  "github-disabled": "GitHub sign-in isn't set up on this server.",
  "registration-closed": "New accounts are turned off on this server.",
};

const inputClass = "h-11 w-full rounded-md border border-input bg-card px-3 placeholder:text-muted-foreground";

/** Sign in and sign up share one layout; `mode` picks the form. */
export default function AuthPage({ mode }: { mode: "login" | "signup" }) {
  const [params] = useSearchParams();
  const next = safeNext(params.get("next"));
  const { user, loading } = useAuth();
  const queryClient = useQueryClient();
  const providers = useQuery({ queryKey: ["auth-providers"], queryFn: getProviders, staleTime: Infinity });
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const ids = { email: useId(), password: useId(), name: useId(), error: useId() };

  const submit = useMutation({
    mutationFn: () => (mode === "login" ? login(email, password) : register(email, password, name)),
    onSuccess: (me) => queryClient.setQueryData(["me"], me),
  });

  if (!loading && user) return <Navigate to={next} replace />;

  const onSubmit = (event: FormEvent) => {
    event.preventDefault();
    submit.mutate();
  };

  const error = submit.error?.message ?? GITHUB_ERRORS[params.get("error") ?? ""];
  const signupClosed = mode === "signup" && providers.data && !providers.data.registration;
  const otherPage = mode === "login" ? "/signup" : "/login";
  const keepNext = next !== "/" ? `?next=${encodeURIComponent(next)}` : "";

  return (
    <section className="mx-auto max-w-sm pt-16 sm:pt-24">
      <h1 className="text-3xl font-extrabold tracking-tight">
        {mode === "login" ? "Sign in to Scrapable" : "Create your account"}
      </h1>
      <p className="mt-2 text-muted-foreground">
        {mode === "login"
          ? "Your scrapes, recipes and monitors are waiting."
          : "Scrape pages, save recipes and monitor sites for changes."}
      </p>

      {error && (
        <p id={ids.error} role="alert" className="mt-6 rounded-lg border-l-4 border-destructive bg-card px-4 py-3 text-sm">
          {error}
        </p>
      )}

      {signupClosed ? (
        <p className="mt-6 rounded-lg bg-surface p-4 text-sm">New accounts are turned off on this server.</p>
      ) : (
        <form onSubmit={onSubmit} className="mt-6 space-y-4" aria-describedby={error ? ids.error : undefined}>
          {mode === "signup" && (
            <div>
              <label htmlFor={ids.name} className="text-sm font-medium">
                Name <span className="font-normal text-muted-foreground">(optional)</span>
              </label>
              <input
                id={ids.name}
                className={`${inputClass} mt-1.5`}
                value={name}
                autoComplete="name"
                onChange={(event) => setName(event.target.value)}
              />
            </div>
          )}
          <div>
            <label htmlFor={ids.email} className="text-sm font-medium">
              Email
            </label>
            <input
              id={ids.email}
              type="email"
              required
              autoComplete="email"
              className={`${inputClass} mt-1.5`}
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>
          <div>
            <label htmlFor={ids.password} className="text-sm font-medium">
              Password
            </label>
            <input
              id={ids.password}
              type="password"
              required
              minLength={mode === "signup" ? MIN_PASSWORD_LENGTH : undefined}
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              className={`${inputClass} mt-1.5`}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            {mode === "signup" && (
              <p className="mt-1.5 text-xs text-muted-foreground">At least {MIN_PASSWORD_LENGTH} characters.</p>
            )}
          </div>
          <Button type="submit" size="lg" className="w-full" disabled={submit.isPending}>
            {submit.isPending ? (mode === "login" ? "Signing in" : "Creating account") : mode === "login" ? "Sign in" : "Create account"}
          </Button>
        </form>
      )}

      {providers.data?.github && (
        <>
          <p className="my-5 text-center text-sm text-muted-foreground">or</p>
          <a
            href={`${apiBaseUrl}/auth/github/start?next=${encodeURIComponent(next)}`}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-md border border-input bg-card text-sm font-medium hover:bg-surface"
          >
            <Github className="size-4" aria-hidden="true" />
            Continue with GitHub
          </a>
        </>
      )}

      <p className="mt-8 text-sm text-muted-foreground">
        {mode === "login" ? "New here? " : "Already have an account? "}
        <Link to={`${otherPage}${keepNext}`} className="font-medium text-primary underline-offset-4 hover:underline">
          {mode === "login" ? "Create an account" : "Sign in"}
        </Link>
      </p>
    </section>
  );
}
