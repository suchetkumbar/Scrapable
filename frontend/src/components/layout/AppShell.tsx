import { Moon, Sun } from "lucide-react";
import { useTheme } from "next-themes";
import { Link, NavLink, Outlet } from "react-router-dom";

import { BackendStatus } from "@/components/layout/BackendStatus";
import { cn } from "@/lib/utils";

const navLink = ({ isActive }: { isActive: boolean }) =>
  cn(
    "relative whitespace-nowrap py-4 text-sm font-medium transition-colors",
    isActive ? "text-foreground after:absolute after:inset-x-0 after:-bottom-px after:h-0.5 after:bg-foreground" : "text-muted-foreground hover:text-foreground"
  );

export function AppShell() {
  return (
    <div className="flex min-h-screen flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-3 focus:z-50 focus:rounded-md focus:bg-card focus:px-3 focus:py-2"
      >
        Skip to content
      </a>
      <header className="border-b bg-background">
        <div className="mx-auto flex max-w-5xl items-center gap-2.5 px-4 sm:gap-6 sm:px-8">
          <Link to="/" className="shrink-0 py-3 text-base font-extrabold tracking-tight sm:text-lg" aria-label="Scrapable home">
            <span className="mark">Scrapable</span>
          </Link>
          <nav aria-label="Main" className="flex min-w-0 items-center gap-2.5 overflow-x-auto sm:gap-5">
            <NavLink to="/" end className={navLink}>
              <span className="sm:hidden">Scrape</span>
              <span className="hidden sm:inline">New scrape</span>
            </NavLink>
            <NavLink to="/history" className={navLink}>
              History
            </NavLink>
            <NavLink to="/recipes" className={navLink}>
              Recipes
            </NavLink>
          </nav>
          <div className="ml-auto flex shrink-0 items-center gap-1">
            <BackendStatus />
            <ThemeToggle />
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-5 pb-24 sm:px-8">
        <Outlet />
      </main>
    </div>
  );
}

function ThemeToggle() {
  const { resolvedTheme, setTheme } = useTheme();
  const dark = resolvedTheme === "dark";
  return (
    <button
      type="button"
      onClick={() => setTheme(dark ? "light" : "dark")}
      aria-label={dark ? "Switch to light theme" : "Switch to dark theme"}
      className="rounded-md p-1.5 text-muted-foreground transition-colors hover:bg-surface hover:text-foreground sm:p-2"
    >
      {dark ? <Sun className="size-4" /> : <Moon className="size-4" />}
    </button>
  );
}
