// Runs a backend tool inside the virtual environment:
//   node scripts/backend.mjs <test|lint|format|typecheck|migrate|worker> [args]
import { backendDir, loadRootEnv, requireVenv, rootDir, run, runForwardingSignals, venvPython } from "./lib.mjs";

requireVenv();
const [task, ...args] = process.argv.slice(2);

const tasks = {
  test: () => run(venvPython, ["-m", "pytest", ...args], { cwd: backendDir }),
  lint: () => {
    run(venvPython, ["-m", "ruff", "check", ".", ...args], { cwd: backendDir });
    run(venvPython, ["-m", "ruff", "format", "--check", "."], { cwd: backendDir });
  },
  format: () => {
    run(venvPython, ["-m", "ruff", "check", ".", "--fix"], { cwd: backendDir });
    run(venvPython, ["-m", "ruff", "format", "."], { cwd: backendDir });
  },
  migrate: () => {
    loadRootEnv();
    run(venvPython, ["-m", "alembic", "-c", "backend/alembic.ini", ...(args.length ? args : ["upgrade", "head"])], {
      cwd: rootDir,
    });
  },
  worker: () => {
    loadRootEnv();
    runForwardingSignals(venvPython, ["-m", "backend.app.worker"], { cwd: rootDir });
  },
  typecheck: () =>
    run(venvPython, ["-m", "mypy", "--config-file", "backend/pyproject.toml", "-p", "backend.app", ...args], {
      cwd: rootDir,
    }),
};

if (!tasks[task]) {
  console.error(`Unknown task '${task}'. Use one of: ${Object.keys(tasks).join(", ")}`);
  process.exit(1);
}
tasks[task]();
