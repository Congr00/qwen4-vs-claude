#!/usr/bin/env node
// shot <page.html|url> <out.png> [--size 1280x720] [--wait 1000] [--keys "ArrowRight:500,Space,ArrowLeft:300"] [--click X,Y] [--full]
// Opens the page in headless Chromium, optionally clicks and presses keys (key:holdMs), waits, saves a PNG screenshot and
// prints the page's console errors. For agents that need to look at what they built (then Read the PNG).
const path = require("path");
const { chromium } = require("$HOME/llm/browser-mcp/node_modules/playwright-core");
const a = process.argv.slice(2);
if (a.length < 2) { console.error("usage: shot <page.html|url> <out.png> [--size WxH] [--wait ms] [--keys k1:ms,k2] [--click x,y] [--full]"); process.exit(2); }
const opt = (n, d) => { const i = a.indexOf(n); return i >= 0 ? a[i + 1] : d; };
const [w, h] = opt("--size", "1280x720").split("x").map(Number);
let url = a[0]; if (!/^[a-z]+:\/\//.test(url)) url = "file://" + path.resolve(url);
(async () => {
  const b = await chromium.launch({ executablePath: "/usr/bin/chromium", args: ["--autoplay-policy=no-user-gesture-required"] });
  const p = await b.newPage({ viewport: { width: w, height: h } });
  const errs = []; p.on("console", m => { if (m.type() === "error") errs.push(m.text()); }); p.on("pageerror", e => errs.push(String(e)));
  await p.goto(url, { waitUntil: "load", timeout: 20000 });
  await p.waitForTimeout(500);
  const c = opt("--click"); if (c) { const [x, y] = c.split(",").map(Number); await p.mouse.click(x, y); }
  const k = opt("--keys");
  if (k) for (const s of k.split(",")) { const [key, ms] = s.split(":"); await p.keyboard.down(key.trim()); await p.waitForTimeout(Number(ms || 80)); await p.keyboard.up(key.trim()); }
  await p.waitForTimeout(Number(opt("--wait", "1000")));
  await p.screenshot({ path: a[1], fullPage: a.includes("--full") });
  await b.close();
  console.log("saved " + a[1] + (errs.length ? "\nconsole errors:\n" + errs.slice(0, 20).join("\n") : "\nno console errors"));
})().catch(e => { console.error("shot failed: " + e.message); process.exit(1); });
