import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { ThemeProvider } from "next-themes";
import { lazy, Suspense, useState } from "react";
import { BrowserRouter, Route, Routes } from "react-router-dom";

import { IndexRoute } from "@/components/auth/IndexRoute";
import { RequireAuth } from "@/components/auth/RequireAuth";
import { AppShell } from "@/components/layout/AppShell";
import { Toaster } from "@/components/ui/sonner";
import { TooltipProvider } from "@/components/ui/tooltip";
import NotFound from "@/pages/NotFound";

// The home page loads eagerly; other routes are split into their own chunks.
const HistoryPage = lazy(() => import("@/pages/HistoryPage"));
const JobPage = lazy(() => import("@/pages/JobPage"));
const ResultPage = lazy(() => import("@/pages/ResultPage"));
const RecipesPage = lazy(() => import("@/pages/RecipesPage"));
const RecipeEditorPage = lazy(() => import("@/pages/RecipeEditorPage"));
const MonitorsPage = lazy(() => import("@/pages/MonitorsPage"));
const MonitorFormPage = lazy(() => import("@/pages/MonitorFormPage"));
const MonitorDetailPage = lazy(() => import("@/pages/MonitorDetailPage"));
const AccountPage = lazy(() => import("@/pages/AccountPage"));
const AuthPage = lazy(() => import("@/pages/AuthPage"));

const App = () => {
  // One client per mounted app keeps caches isolated (notably between tests).
  const [queryClient] = useState(
    () => new QueryClient({ defaultOptions: { queries: { refetchOnWindowFocus: false } } })
  );

  return (
    <ThemeProvider attribute="class" defaultTheme="system" enableSystem disableTransitionOnChange>
      <QueryClientProvider client={queryClient}>
        <TooltipProvider delayDuration={200}>
          <Toaster position="bottom-right" />
          <BrowserRouter>
            <Suspense fallback={null}>
            <Routes>
              <Route element={<AppShell />}>
                <Route path="login" element={<AuthPage mode="login" />} />
                <Route path="signup" element={<AuthPage mode="signup" />} />
                <Route index element={<IndexRoute />} />
                <Route element={<RequireAuth />}>
                <Route path="history" element={<HistoryPage />} />
                <Route path="jobs/:jobId" element={<JobPage />} />
                <Route path="r/:resultId" element={<ResultPage />} />
                <Route path="recipes" element={<RecipesPage />} />
                <Route path="recipes/new" element={<RecipeEditorPage />} />
                <Route path="recipes/:recipeId" element={<RecipeEditorPage />} />
                <Route path="monitors" element={<MonitorsPage />} />
                <Route path="monitors/new" element={<MonitorFormPage />} />
                <Route path="monitors/:monitorId" element={<MonitorDetailPage />} />
                <Route path="monitors/:monitorId/edit" element={<MonitorFormPage />} />
                <Route path="account" element={<AccountPage />} />
                </Route>
                <Route path="*" element={<NotFound />} />
              </Route>
            </Routes>
            </Suspense>
          </BrowserRouter>
        </TooltipProvider>
      </QueryClientProvider>
    </ThemeProvider>
  );
};

export default App;
