// node check.mjs <base url> <shots dir>
// One headless Chromium, closed at the end: every page answers 200 and says
// noindex; Studio's Overview and Graph render for both analyses; the Report
// renders and settles (no reload loop). Screenshots go to <shots dir>.
// PLAYWRIGHT_CORE names playwright-core's index.mjs when it is installed elsewhere.
import { mkdirSync } from "node:fs";
import { homedir } from "node:os";

const { chromium } = await import(process.env.PLAYWRIGHT_CORE ?? "playwright-core");
const [base, shots] = process.argv.slice(2);
mkdirSync(shots, { recursive: true });
const pages = ["/", "/robots.txt", "/shapepipe/studio/", "/sp_validation/studio/", "/sp_validation/catalog/report/"];
let failed = 0;
const fail = (msg) => (console.log("FAIL", msg), failed++);

for (const p of pages) {
  const r = await fetch(base + p);
  const text = await r.text();
  const robots = p.endsWith(".txt") ? /Disallow: \/\s*$/m.test(text) : /<meta name="robots" content="noindex, nofollow"\/?>/.test(text);
  console.log(r.status, robots ? "noindex" : "INDEXABLE", p);
  if (r.status !== 200 || !robots) fail(p);
}

const browser = await chromium.launch({ executablePath: `${homedir()}/.cache/ms-playwright/chromium-1140/chrome-linux/chrome` });
try {
  const page = await browser.newPage({ viewport: { width: 1500, height: 950 } });
  page.on("pageerror", (e) => fail(`pageerror on ${page.url()}: ${e.message}`));
  const shot = async (url, name, wait = 5000) => {
    let loads = 0;
    const count = () => loads++;
    page.on("load", count);
    await page.goto(base + url, { waitUntil: "networkidle" });
    await page.waitForTimeout(wait);
    page.off("load", count);
    if (loads > 1) fail(`${url} reloaded ${loads} times`);
    await page.screenshot({ path: `${shots}/${name}.png` });
    const body = await page.locator("body").innerText();
    console.log("shot", name, `${body.length} chars`, `"Not produced yet" x${body.split("Not produced yet").length - 1}`);
    if (body.length < 200) fail(`${url} rendered almost nothing`);
  };
  await shot("/", "landing", 1500);
  for (const a of ["shapepipe", "sp_validation"]) {
    for (const view of ["overview", "graph"]) await shot(`/${a}/studio/#/${view}`, `${a}-studio-${view}`);
  }
  await shot("/sp_validation/catalog/report/", "sp_validation-catalog-report");
  await page.screenshot({ path: `${shots}/sp_validation-catalog-report-full.png`, fullPage: true });
} finally {
  await browser.close();
}
console.log(failed ? `${failed} checks failed` : "all checks passed");
process.exit(failed ? 1 : 0);
