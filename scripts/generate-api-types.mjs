// Regenerates shared/openapi.json and frontend/src/lib/api/schema.gen.ts from the FastAPI app.
// Usage: node scripts/generate-api-types.mjs [--check]
//   --check  fail (exit 1) if the committed files are out of date, without writing anything.
import { spawnSync } from "node:child_process";
import { readFileSync, writeFileSync } from "node:fs";
import path from "node:path";
import openapiTS, { astToString } from "openapi-typescript";
import { requireVenv, rootDir, venvPython } from "./lib.mjs";

const check = process.argv.includes("--check");
const specPath = path.join(rootDir, "shared", "openapi.json");
const typesPath = path.join(rootDir, "frontend", "src", "lib", "api", "schema.gen.ts");

requireVenv();
const exported = spawnSync(venvPython, ["-m", "backend.app.openapi_export"], {
  cwd: rootDir,
  encoding: "utf-8",
  env: { ...process.env, SCRAPABLE_RUN_WORKER: "false", SCRAPABLE_AUTO_MIGRATE: "false" },
  maxBuffer: 32 * 1024 * 1024,
});
if (exported.status !== 0) {
  console.error(exported.stderr);
  process.exit(exported.status ?? 1);
}
// Python writes CRLF to stdout on Windows; normalise so the output is identical on every OS.
const spec = exported.stdout.replace(/\r\n/g, "\n");

const ast = await openapiTS(JSON.parse(spec));

const header =
  "/**\n * Generated from the backend's OpenAPI schema by scripts/generate-api-types.mjs.\n" +
  " * Do not edit by hand: run `npm run api:types` after changing backend schemas.\n */\n\n";
const types = header + astToString(ast);

const read = (file) => {
  try {
    return readFileSync(file, "utf-8").replace(/\r\n/g, "\n");
  } catch {
    return null;
  }
};

if (check) {
  const stale = [
    [specPath, spec],
    [typesPath, types],
  ].filter(([file, content]) => read(file) !== content);
  if (stale.length) {
    console.error(`API types are out of date: ${stale.map(([f]) => path.relative(rootDir, f)).join(", ")}`);
    console.error("Run `npm run api:types` and commit the result.");
    process.exit(1);
  }
  console.log("API types are up to date.");
} else {
  writeFileSync(specPath, spec);
  writeFileSync(typesPath, types);
  console.log(`Wrote ${path.relative(rootDir, specPath)} and ${path.relative(rootDir, typesPath)}`);
}
