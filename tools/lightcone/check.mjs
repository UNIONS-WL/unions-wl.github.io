// Checks the site in one headless Chromium: every page answers 200 and carries the
// robots meta, robots.txt disallows everything, each Studio's Overview and Graph
// render without page errors, and the Report renders.
//
//   node check.mjs <base url> <screenshot dir>
import { mkdir } from "node:fs/promises";
import { chromium } from "playwright-core";

const [base, shots] = process.argv.slice(2);
await mkdir(shots, { recursive: true });
const executablePath = process.env.PLAYWRIGHT_EXECUTABLE_PATH || undefined;
const browser = await chromium.launch(executablePath ? { executablePath } : {});
const failures = [];
const fail = (what) => { failures.push(what); console.log(`FAIL ${what}`); };

const robots = await fetch(`${base}/robots.txt`);
if (robots.status !== 200 || !/Disallow:\s*\/\s*$/m.test(await robots.text())) fail("robots.txt");

async function visit(path, name, check) {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const response = await page.goto(`${base}/${path}`, { waitUntil: "networkidle", timeout: 120_000 });
  if (response.status() !== 200) fail(`${path}: HTTP ${response.status()}`);
  const meta = await page.locator('meta[name="robots"]').getAttribute("content").catch(() => null);
  if (!meta?.includes("noindex")) fail(`${path}: robots meta ${meta}`);
  await check?.(page);
  await page.screenshot({ path: `${shots}/${name}.png`, fullPage: false });
  if (errors.length) fail(`${path}: page errors: ${errors.join(" | ")}`);
  console.log(`ok   ${path}`);
  await page.close();
}

const pages = ["", "production/status.html", "catalogue/status.html", "shapepipe/status.html"];
for (const p of pages) await visit(p, p ? p.replace(/\W+/g, "-") : "landing");

for (const repo of ["shapepipe", "sp_validation"]) {
  await visit(`${repo}/studio/#/overview`, `${repo}-overview`, async (page) => {
    await page.waitForTimeout(3000);
    const text = await page.locator("body").innerText();
    if (!text.includes("Overview")) fail(`${repo} studio: no Overview`);
  });
  await visit(`${repo}/studio/#/graph`, `${repo}-graph`, async (page) => {
    await page.locator(".react-flow__node").first().waitFor({ timeout: 60_000 }).catch(() => fail(`${repo} studio: Graph has no nodes`));
    await page.waitForTimeout(2000);
  });
}

await visit("sp_validation/catalog/report/", "catalog-report", async (page) => {
  await page.locator("h1").first().waitFor({ timeout: 60_000 }).catch(() => fail("report: no title"));
  await page.waitForTimeout(3000);
  if (!page.url().includes("/sp_validation/catalog/report")) fail(`report: navigated to ${page.url()}`);
});

const hasProgress = (await fetch(`${base}/progress.html`)).status === 200;
if (hasProgress) {
  await visit("progress.html", "progress-narrative", async (page) => {
    await page.locator("h1").first().waitFor({ timeout: 30_000 }).catch(() => fail("progress.html: no title"));
  });
}

const explainerPages = [
  "explainers/index.html",
  "explainers/chromatic_megacam.html",
  "explainers/jax_pixel_psf.html",
  "explainers/star_split_bmodes.html",
  "explainers/pixels_to_3x2pt.html",
];
const hasExplainers = (await fetch(`${base}/explainers/index.html`)).status === 200;
if (hasExplainers) {
  for (const p of explainerPages) {
    await visit(p, p.replace(/\W+/g, "-"), async (page) => {
      await page.locator("h1").first().waitFor({ timeout: 30_000 }).catch(() => fail(`${p}: no title`));
    });
  }
}

await browser.close();
console.log(failures.length ? `${failures.length} failure(s)` : "all checks passed");
process.exit(failures.length ? 1 : 0);
