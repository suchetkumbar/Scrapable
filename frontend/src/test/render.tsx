import { render } from "@testing-library/react";
import userEvent from "@testing-library/user-event";

import App from "@/App";

/** Renders the whole app at `path`, as a user arriving at that URL would see it. */
export function renderApp(path = "/") {
  window.history.pushState(null, "", path);
  const user = userEvent.setup();
  return { user, ...render(<App />) };
}
