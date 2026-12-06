// Copy the Noto Nastaliq Urdu web font (SIL OFL 1.1) from the installed
// @fontsource package into public/fonts, so the site serves it itself
// (no third-party font CDN). Runs after `npm install`.
import { copyFileSync, existsSync, mkdirSync, readdirSync } from "node:fs";
import { join } from "node:path";

const pkg = join(process.cwd(), "node_modules", "@fontsource", "noto-nastaliq-urdu", "files");
const out = join(process.cwd(), "public", "fonts");
if (!existsSync(pkg)) {
  console.warn("[copy-fonts] @fontsource/noto-nastaliq-urdu not installed; Urdu falls back to system fonts.");
  process.exit(0);
}
const file = readdirSync(pkg).find((f) => /arabic-400-normal\.woff2$/.test(f));
if (!file) {
  console.warn("[copy-fonts] Arabic-script 400 woff2 not found in the package; Urdu falls back to system fonts.");
  process.exit(0);
}
mkdirSync(out, { recursive: true });
copyFileSync(join(pkg, file), join(out, "noto-nastaliq-urdu-400.woff2"));
console.log(`[copy-fonts] public/fonts/noto-nastaliq-urdu-400.woff2 <- ${file}`);
