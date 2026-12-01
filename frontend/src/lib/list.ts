import { createElement, useState } from "react";

import { Button } from "@/components/ui/button";

/** Renders a growing slice of a long list with a "show more" button. */
export function useIncremental<T>(items: T[], step = 50) {
  const [count, setCount] = useState(step);
  const visible = items.slice(0, count);
  const remaining = items.length - visible.length;
  const more =
    remaining > 0
      ? createElement(
          Button,
          { variant: "secondary", className: "mt-4", onClick: () => setCount((current) => current + step) },
          `Show ${Math.min(step, remaining)} more of ${remaining}`
        )
      : null;
  return { visible, more };
}

export function matches(text: string, query: string): boolean {
  return text.toLowerCase().includes(query.trim().toLowerCase());
}
