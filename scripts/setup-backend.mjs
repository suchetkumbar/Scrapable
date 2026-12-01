import { existsSync } from "node:fs";
import path from "node:path";
import { backendDir, findBasePython, run, venvDir, venvPython } from "./lib.mjs";

if (!existsSync(venvPython)) {
  const [python, prefix] = findBasePython();
  console.log(`Creating backend virtual environment with ${[python, ...prefix].join(" ")}...`);
  run(python, [...prefix, "-m", "venv", venvDir]);
}

run(venvPython, ["-m", "pip", "install", "--upgrade", "pip"]);
run(venvPython, ["-m", "pip", "install", "-r", path.join(backendDir, "requirements-dev.txt")]);
console.log("Backend dependencies installed. Next: npm run setup:playwright");
