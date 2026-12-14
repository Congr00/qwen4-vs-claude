// rec.js data.json cfg.json out.mp4 : renders sbs.html frame by frame (30 fps) and pipes PNGs to ffmpeg
const { chromium } = require("$HOME/llm/browser-mcp/node_modules/playwright-core");
const { spawn } = require("child_process"); const fs = require("fs"); const path = require("path");
const [dataF, cfgF, out] = process.argv.slice(2); const D = JSON.parse(fs.readFileSync(dataF)); const C = JSON.parse(fs.readFileSync(cfgF));
const endReal = Math.max(D.left.end, D.right.end);
const vEnd = (endReal <= C.rt ? endReal : C.rt + (endReal - C.rt) / C.speed) + (C.hold || 3);
(async () => {
  const b = await chromium.launch({ executablePath: "/usr/bin/chromium" });
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto("file://" + path.resolve(__dirname, "sbs.html")); await p.evaluate(([d, c]) => setup(d, c), [D, C]);
  const ff = spawn("ffmpeg", ["-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", "30", "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", out], { stdio: ["pipe", "inherit", "inherit"] });
  const N = Math.ceil(vEnd * 30);
  for (let i = 0; i < N; i++) { await p.evaluate(v => render(v), i / 30); ff.stdin.write(await p.screenshot({ type: "png" })); }
  ff.stdin.end(); await new Promise(r => ff.on("close", r)); await b.close(); console.log(out, N, "frames", vEnd.toFixed(1), "s");
})();
