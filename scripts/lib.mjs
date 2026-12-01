// Shared helpers for the cross-platform dev scripts.
import { spawnSync, spawn } from "node:child_process";
import { existsSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

export const rootDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
export const backendDir = path.join(rootDir, "backend");
export const venvDir = path.join(backendDir, ".venv");
export const isWindows = process.platform === "win32";
export const venvPython = isWindows
  ? path.join(venvDir, "Scripts", "python.exe")
  : path.join(venvDir, "bin", "python");

export function loadRootEnv() {
  const envFile = path.join(rootDir, ".env");
  if (existsSync(envFile) && typeof process.loadEnvFile === "function") {
    process.loadEnvFile(envFile);
  }
}

export function requireVenv() {
  if (!existsSync(venvPython)) {
    console.error("Backend virtual environment not found. Run 'npm run setup:backend' first.");
    process.exit(1);
  }
}

export function run(command, args, options = {}) {
  const result = spawnSync(command, args, { stdio: "inherit", cwd: rootDir, ...options });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status ?? 1);
}

export function runForwardingSignals(command, args, options = {}) {
  const child = spawn(command, args, { stdio: "inherit", cwd: rootDir, ...options });
  for (const signal of ["SIGINT", "SIGTERM"]) {
    process.on(signal, () => child.kill(signal));
  }
  child.on("exit", (code) => process.exit(code ?? 0));
}

/** Finds a Python >= 3.12 interpreter, honouring SCRAPABLE_PYTHON when set. */
export function findBasePython() {
  const candidates = [];
  if (process.env.SCRAPABLE_PYTHON) candidates.push([process.env.SCRAPABLE_PYTHON, []]);
  if (isWindows) candidates.push(["py", ["-3.12"]], ["py", ["-3"]]);
  candidates.push(["python3.12", []], ["python3", []], ["python", []]);

  for (const [command, prefix] of candidates) {
    const probe = spawnSync(
      command,
      [...prefix, "-c", "import sys; print(sys.version_info >= (3, 12))"],
      { encoding: "utf-8" }
    );
    if (probe.status === 0 && probe.stdout.trim() === "True") return [command, prefix];
  }
  console.error("Python 3.12+ was not found. Install it or set SCRAPABLE_PYTHON to its path.");
  process.exit(1);
}
