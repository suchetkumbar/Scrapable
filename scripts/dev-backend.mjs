import { loadRootEnv, requireVenv, runForwardingSignals, venvPython } from "./lib.mjs";

loadRootEnv();
requireVenv();

const host = process.env.SCRAPABLE_BACKEND_HOST || "127.0.0.1";
const port = process.env.SCRAPABLE_BACKEND_PORT || "8000";

runForwardingSignals(venvPython, [
  "-m",
  "uvicorn",
  "backend.app.main:app",
  "--reload",
  "--reload-dir",
  "backend/app",
  "--host",
  host,
  "--port",
  port,
]);
