// Render animation.html -> MP4 (1080x1920), frame by frame.
// Usage:  node render.js [output.mp4] [page.html]   (default page: animation.html, env FPS=30)
// Needs:  Node.js, ffmpeg, and Playwright (npm i playwright && npx playwright install chromium)
const { chromium } = require("playwright");
const { spawn } = require("child_process");
const path = require("path");

const FPS = Number(process.env.FPS || 30);
const OUT = process.argv[2] || "output.mp4";
const PAGE = process.argv[3] || "animation.html";

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
  await page.goto("file://" + path.resolve(__dirname, PAGE) + "?render");
  await page.evaluate(() => document.fonts.ready);

  const duration = await page.evaluate(() => window.DURATION);
  const total = Math.round(duration * FPS);

  const ff = spawn("ffmpeg", [
    "-y", "-loglevel", "error",
    "-f", "image2pipe", "-framerate", String(FPS), "-c:v", "mjpeg", "-i", "-",
    "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
    "-movflags", "+faststart", OUT,
  ], { stdio: ["pipe", "inherit", "inherit"] });

  for (let f = 0; f < total; f++) {
    await page.evaluate(t => window.renderAt(t), f / FPS);
    const jpg = await page.screenshot({ type: "jpeg", quality: 95 });
    if (!ff.stdin.write(jpg)) await new Promise(r => ff.stdin.once("drain", r));
    if (f % FPS === 0) process.stdout.write(`\rframe ${f}/${total}`);
  }
  ff.stdin.end();
  await new Promise((res, rej) => ff.on("close", c => (c === 0 ? res() : rej(new Error("ffmpeg exit " + c)))));
  await browser.close();
  console.log(`\nDone -> ${OUT} (${duration}s @ ${FPS}fps)`);
})();
