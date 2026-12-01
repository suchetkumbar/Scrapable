import { Navigate, Outlet, useLocation } from "react-router-dom";

import { useAuth } from "@/hooks/use-auth";

/** Renders signed-in routes, or sends people to sign in and back again afterwards. */
export function RequireAuth() {
  const { user, loading, error } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <p className="pt-24 text-center text-muted-foreground" aria-busy="true">
        Loading...
      </p>
    );
  }
  if (error) {
    return (
      <p role="alert" className="pt-24 text-center text-destructive">
        Couldn't reach the Scrapable API. Check that the backend is running.
      </p>
    );
  }
  if (!user) {
    const next = `${location.pathname}${location.search}`;
    return <Navigate to={next === "/" ? "/login" : `/login?next=${encodeURIComponent(next)}`} replace />;
  }
  return <Outlet />;
}
