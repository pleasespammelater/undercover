// Vitest finds no tests on Windows when the folder's path starts with a lowercase
// c:, as it can in VS Code. This runs it from the path as Windows records it.
import { spawnSync } from "node:child_process";
import { realpathSync } from "node:fs";

const { status } = spawnSync(
  process.execPath,
  [
    "node_modules/vitest/vitest.mjs",
    "run",
    "--root",
    "dashboard",
    "--coverage",
  ],
  { cwd: realpathSync.native("."), stdio: "inherit" },
);
process.exit(status ?? 1);
