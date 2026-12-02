import { lazy } from "react";

import { useAuth } from "@/hooks/use-auth";

const HomePage = lazy(() => import("@/pages/HomePage"));
const LandingPage = lazy(() => import("@/pages/LandingPage"));

/** "/" is the scrape form when signed in, and the product page otherwise. */
export function IndexRoute() {
  const { user, loading } = useAuth();
  if (loading) return null;
  return user ? <HomePage /> : <LandingPage />;
}
