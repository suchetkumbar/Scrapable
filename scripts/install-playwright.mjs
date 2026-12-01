import { requireVenv, run, venvPython } from "./lib.mjs";

requireVenv();
const browser = process.env.SCRAPABLE_PLAYWRIGHT_BROWSER || "chromium";
const extra = process.platform === "linux" && process.argv.includes("--with-deps") ? ["--with-deps"] : [];
run(venvPython, ["-m", "playwright", "install", ...extra, browser]);
