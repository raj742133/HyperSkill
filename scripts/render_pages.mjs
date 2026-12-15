// Renders the picture previews that need a browser: screenshots of the Hyperfigure example pages.
//   PW=path/to/playwright-core/index.mjs CHROME_PATH=... OUT=site/live/previews node scripts/render_pages.mjs [figures]
import { execFileSync } from "node:child_process";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const { chromium } = await import(process.env.PW || "playwright-core");
const ROOT = path.resolve(path.dirname(new URL(import.meta.url).pathname), "..");
const OUT = path.resolve(process.env.OUT || path.join(ROOT, "site/live/previews"));
const what = process.argv[2] || "all";
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), "hs-pages-"));
const slug = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 60);
const browser = await chromium.launch({ executablePath: process.env.CHROME_PATH, args: ["--no-sandbox", "--disable-gpu"] });

const toWebp = (png, out, width) => execFileSync("ffmpeg", ["-y", "-loglevel", "error", "-i", png, "-vf", `scale=${width}:-2`, "-c:v", "libwebp", "-quality", "78", out]);

if (what === "all" || what === "figures") {
  const base = path.join(ROOT, "skills/hyperfigure/examples");
  fs.mkdirSync(path.join(OUT, "figures"), { recursive: true });
  const page = await (await browser.newContext({ viewport: { width: 1200, height: 900 }, deviceScaleFactor: 1 })).newPage();
  for (const d of fs.readdirSync(base)) {
    const html = path.join(base, d, d + "-light.html");
    const file = fs.existsSync(html) ? html : path.join(base, d, d + ".html");
    if (!fs.existsSync(file)) { console.log("no page for", d); continue; }
    try {
      await page.goto("file://" + file, { waitUntil: "load", timeout: 30000 }); await page.waitForTimeout(2200);
      const png = path.join(TMP, "g.png"); const plate = page.locator(".iso-plate").first();
      if (await plate.count()) await plate.screenshot({ path: png }); else await page.screenshot({ path: png, clip: { x: 150, y: 60, width: 900, height: 700 } });
      toWebp(png, path.join(OUT, "figures", d + ".webp"), 640); console.log("ok figures/" + d);
    } catch (e) { console.log("FIG FAILED", d, String(e).slice(0, 80)); }
  }
}
await browser.close();
