import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, KeyRound, Trash2 } from "lucide-react";
import * as Dialog from "@radix-ui/react-alert-dialog";
import { useId, useState, type FormEvent, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { buttonClasses } from "@/components/ui/button-classes";
import { useAuth } from "@/hooks/use-auth";
import type { ApiKeyCreated, User } from "@/lib/api/types";
import {
  changePassword,
  createApiKey,
  deleteAccount,
  getUsage,
  listApiKeys,
  MIN_PASSWORD_LENGTH,
  revokeApiKey,
  updateProfile,
} from "@/lib/auth";
import { formatDateTime, timeAgo } from "@/lib/format";

const inputClass = "h-10 w-full rounded-md border border-input bg-card px-3 text-sm placeholder:text-muted-foreground";

export default function AccountPage() {
  const { user } = useAuth();
  if (!user) return null;
  return (
    <section className="max-w-3xl pt-12">
      <h1 className="text-3xl font-extrabold tracking-tight">Account</h1>
      <p className="mt-2 text-muted-foreground">{user.email}</p>
      <Profile user={user} />
      <UsagePanel />
      <ApiKeys />
      <Password user={user} />
      <DangerZone user={user} />
    </section>
  );
}

function Section({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <section className="mt-12">
      <h2 className="text-lg font-bold tracking-tight">{title}</h2>
      {description && <p className="mt-1 max-w-prose text-sm text-muted-foreground">{description}</p>}
      <div className="mt-4">{children}</div>
    </section>
  );
}

function Profile({ user }: { user: User }) {
  const queryClient = useQueryClient();
  const [name, setName] = useState(user.name);
  const id = useId();
  const save = useMutation({
    mutationFn: () => updateProfile(name),
    onSuccess: (updated) => {
      queryClient.setQueryData(["me"], (current: { auth: string } | null) => (current ? { ...current, user: updated } : current));
      toast.success("Profile saved");
    },
    onError: (error) => toast.error("Couldn't save", { description: error.message }),
  });

  return (
    <Section title="Profile">
      <form
        className="flex max-w-md items-end gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        <div className="flex-1">
          <label htmlFor={id} className="text-sm font-medium">
            Name
          </label>
          <input id={id} className={`${inputClass} mt-1.5`} value={name} maxLength={120} onChange={(e) => setName(e.target.value)} />
        </div>
        <Button type="submit" variant="secondary" disabled={save.isPending || name === user.name}>
          Save
        </Button>
      </form>
      <p className="mt-3 text-sm text-muted-foreground">
        Signed in with {user.hasPassword ? "a password" : "GitHub"}
        {user.hasPassword && user.githubLinked ? " or GitHub" : ""}. Member since{" "}
        {new Date(user.createdAt).toLocaleDateString(undefined, { dateStyle: "long" })}.
      </p>
    </Section>
  );
}

function UsagePanel() {
  const usage = useQuery({ queryKey: ["usage"], queryFn: getUsage });
  const rows = usage.data
    ? [
        { label: "Scrapes in the last 24 hours", used: usage.data.scrapesToday, max: usage.data.dailyScrapeQuota },
        { label: "Monitors", used: usage.data.monitors, max: usage.data.maxMonitors },
        { label: "Recipes", used: usage.data.recipes, max: usage.data.maxRecipes },
      ]
    : [];
  return (
    <Section title="Usage" description="Monitor checks and recipe tests don't count towards the daily scrapes.">
      <dl className="grid gap-4 sm:grid-cols-3">
        {rows.map((row) => (
          <div key={row.label} className="rounded-lg border bg-card p-4">
            <dt className="text-sm text-muted-foreground">{row.label}</dt>
            <dd className="num mt-1 text-xl font-semibold">
              {row.used.toLocaleString()} <span className="text-sm font-normal text-muted-foreground">of {row.max.toLocaleString()}</span>
            </dd>
            <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-surface" aria-hidden="true">
              <div className="h-full rounded-full bg-foreground" style={{ width: `${Math.min(100, (row.used / row.max) * 100)}%` }} />
            </div>
          </div>
        ))}
      </dl>
    </Section>
  );
}

function ApiKeys() {
  const queryClient = useQueryClient();
  const keys = useQuery({ queryKey: ["api-keys"], queryFn: listApiKeys });
  const [name, setName] = useState("");
  const [created, setCreated] = useState<ApiKeyCreated | null>(null);
  const [copied, setCopied] = useState(false);
  const id = useId();

  const create = useMutation({
    mutationFn: () => createApiKey(name.trim()),
    onSuccess: (key) => {
      setCreated(key);
      setCopied(false);
      setName("");
      void queryClient.invalidateQueries({ queryKey: ["api-keys"] });
    },
    onError: (error) => toast.error("Couldn't create a key", { description: error.message }),
  });
  const revoke = useMutation({
    mutationFn: (keyId: string) => revokeApiKey(keyId),
    onSuccess: () => {
      toast.success("Key revoked");
      void queryClient.invalidateQueries({ queryKey: ["api-keys"] });
    },
    onError: (error) => toast.error("Couldn't revoke the key", { description: error.message }),
  });

  const copy = async () => {
    if (!created) return;
    try {
      await navigator.clipboard.writeText(created.key);
      setCopied(true);
    } catch {
      toast.error("Couldn't copy to the clipboard");
    }
  };

  const origin = window.location.origin;
  const example = `curl -X POST ${origin}/api/scrape/jobs \\
  -H "Authorization: Bearer ${created?.key ?? "sk_scr_..."}" \\
  -H "Content-Type: application/json" \\
  -d '{"url": "https://books.toscrape.com/", "paginationMode": "all", "pageLimit": 2}'`;

  return (
    <Section
      title="API keys"
      description="Use the Scrapable API from scripts and other tools. A key can do anything you can, so keep it secret and revoke keys you no longer use."
    >
      <form
        className="flex max-w-md items-end gap-2"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (name.trim()) create.mutate();
        }}
      >
        <div className="flex-1">
          <label htmlFor={id} className="text-sm font-medium">
            Key name
          </label>
          <input
            id={id}
            className={`${inputClass} mt-1.5`}
            value={name}
            maxLength={80}
            placeholder="Nightly price export"
            onChange={(event) => setName(event.target.value)}
          />
        </div>
        <Button type="submit" disabled={!name.trim() || create.isPending}>
          <KeyRound aria-hidden="true" />
          Create key
        </Button>
      </form>

      {created && (
        <div role="status" className="mt-4 rounded-lg border-2 border-foreground bg-card p-4">
          <p className="font-semibold">Copy your new key now. It won't be shown again.</p>
          <div className="mt-3 flex items-center gap-2">
            <code className="mark min-w-0 flex-1 break-all px-2 py-1 font-mono text-sm">{created.key}</code>
            <Button variant="secondary" size="sm" onClick={copy}>
              {copied ? <Check aria-hidden="true" /> : <Copy aria-hidden="true" />}
              {copied ? "Copied" : "Copy"}
            </Button>
          </div>
        </div>
      )}

      {keys.data && keys.data.length > 0 && (
        <ul className="mt-5 divide-y rounded-lg border bg-card">
          {keys.data.map((key) => (
            <li key={key.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 px-4 py-3">
              <div className="min-w-0 flex-1">
                <p className="font-medium">{key.name}</p>
                <p className="text-xs text-muted-foreground">
                  <span className="font-mono">{key.prefix}...</span>, created{" "}
                  <time dateTime={key.createdAt} title={formatDateTime(key.createdAt)}>
                    {timeAgo(key.createdAt)}
                  </time>
                  , {key.lastUsedAt ? `last used ${timeAgo(key.lastUsedAt)}` : "never used"}
                </p>
              </div>
              <ConfirmDialog
                title={`Revoke ${key.name}?`}
                description="Anything using this key stops working immediately."
                confirmLabel="Revoke key"
                onConfirm={() => revoke.mutate(key.id)}
                trigger={
                  <Button variant="ghost" size="sm" className="text-muted-foreground hover:text-destructive">
                    Revoke
                  </Button>
                }
              />
            </li>
          ))}
        </ul>
      )}

      <details className="mt-5">
        <summary className="cursor-pointer text-sm text-primary underline-offset-4 hover:underline">
          Example request
        </summary>
        <pre className="mt-2 overflow-x-auto rounded-lg border bg-card p-4 font-mono text-xs">{example}</pre>
        <p className="mt-2 text-sm text-muted-foreground">
          Every endpoint is described in the{" "}
          <a href="/docs" target="_blank" rel="noreferrer" className="text-primary underline-offset-4 hover:underline">
            interactive API reference
          </a>
          ; choose Authorize there and paste a key to try requests.
        </p>
      </details>
    </Section>
  );
}

function Password({ user }: { user: User }) {
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const ids = { current: useId(), next: useId() };
  const queryClient = useQueryClient();
  const save = useMutation({
    mutationFn: () => changePassword(user.hasPassword ? current : null, next),
    onSuccess: () => {
      setCurrent("");
      setNext("");
      void queryClient.invalidateQueries({ queryKey: ["me"] });
      toast.success(user.hasPassword ? "Password changed. Other devices were signed out." : "Password set");
    },
    onError: (error) => toast.error("Couldn't change the password", { description: error.message }),
  });

  return (
    <Section
      title={user.hasPassword ? "Password" : "Set a password"}
      description={user.hasPassword ? undefined : "Add a password to sign in without GitHub."}
    >
      <form
        className="grid max-w-md gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          save.mutate();
        }}
      >
        {user.hasPassword && (
          <div>
            <label htmlFor={ids.current} className="text-sm font-medium">
              Current password
            </label>
            <input
              id={ids.current}
              type="password"
              autoComplete="current-password"
              className={`${inputClass} mt-1.5`}
              value={current}
              onChange={(event) => setCurrent(event.target.value)}
            />
          </div>
        )}
        <div>
          <label htmlFor={ids.next} className="text-sm font-medium">
            New password
          </label>
          <input
            id={ids.next}
            type="password"
            autoComplete="new-password"
            minLength={MIN_PASSWORD_LENGTH}
            className={`${inputClass} mt-1.5`}
            value={next}
            onChange={(event) => setNext(event.target.value)}
          />
          <p className="mt-1.5 text-xs text-muted-foreground">At least {MIN_PASSWORD_LENGTH} characters.</p>
        </div>
        <Button
          type="submit"
          variant="secondary"
          className="justify-self-start"
          disabled={save.isPending || next.length < MIN_PASSWORD_LENGTH || (user.hasPassword && !current)}
        >
          {user.hasPassword ? "Change password" : "Set password"}
        </Button>
      </form>
    </Section>
  );
}

function DangerZone({ user }: { user: User }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const ids = { email: useId(), password: useId() };

  const remove = useMutation({
    mutationFn: () => deleteAccount(email, user.hasPassword ? password : null),
    onSuccess: () => {
      queryClient.clear();
      queryClient.setQueryData(["me"], null);
      toast.success("Your account was deleted");
      navigate("/signup");
    },
    onError: (caught) => setError(caught.message),
  });

  return (
    <Section
      title="Delete account"
      description="Deletes your account and everything in it: scrapes, results, recipes, monitors and API keys. This can't be undone."
    >
      <Dialog.Root onOpenChange={() => setError(null)}>
        <Dialog.Trigger className={buttonClasses("secondary", "md", "text-destructive")}>
          <Trash2 aria-hidden="true" />
          Delete account
        </Dialog.Trigger>
        <Dialog.Portal>
          <Dialog.Overlay className="fixed inset-0 z-50 bg-foreground/30" />
          <Dialog.Content className="fixed left-1/2 top-1/2 z-50 w-[calc(100%-2rem)] max-w-md -translate-x-1/2 -translate-y-1/2 rounded-lg border bg-card p-6 shadow-xl">
            <Dialog.Title className="text-lg font-semibold">Delete your account?</Dialog.Title>
            <Dialog.Description className="mt-2 text-sm text-muted-foreground">
              Type <strong className="text-foreground">{user.email}</strong> to confirm.
            </Dialog.Description>
            <form
              className="mt-4 space-y-3"
              onSubmit={(event) => {
                event.preventDefault();
                remove.mutate();
              }}
            >
              <label htmlFor={ids.email} className="sr-only">
                Your email
              </label>
              <input id={ids.email} className={inputClass} value={email} onChange={(event) => setEmail(event.target.value)} placeholder={user.email} />
              {user.hasPassword && (
                <>
                  <label htmlFor={ids.password} className="sr-only">
                    Password
                  </label>
                  <input
                    id={ids.password}
                    type="password"
                    autoComplete="current-password"
                    className={inputClass}
                    value={password}
                    placeholder="Password"
                    onChange={(event) => setPassword(event.target.value)}
                  />
                </>
              )}
              {error && (
                <p role="alert" className="text-sm text-destructive">
                  {error}
                </p>
              )}
              <div className="flex justify-end gap-2 pt-2">
                <Dialog.Cancel className={buttonClasses("secondary")}>Keep my account</Dialog.Cancel>
                <Button
                  type="submit"
                  variant="danger"
                  disabled={remove.isPending || email.trim().toLowerCase() !== user.email || (user.hasPassword && !password)}
                >
                  Delete everything
                </Button>
              </div>
            </form>
          </Dialog.Content>
        </Dialog.Portal>
      </Dialog.Root>
    </Section>
  );
}
