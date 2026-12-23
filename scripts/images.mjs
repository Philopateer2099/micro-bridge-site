// Takes the picture of the social card (public/og.png) with headless Chrome. Run `bun run build`
// first: this serves dist/ while it works. The touch icon is a file of its own, made with the app's icon.
import { execFileSync, spawn } from "node:child_process";

const chrome = process.env.CHROME ?? "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome";
const port = 4329;
const shot = (url, file, w, h) =>
  execFileSync(chrome, [
    "--headless=new",
    "--disable-gpu",
    "--hide-scrollbars",
    "--force-device-scale-factor=1",
    "--force-prefers-reduced-motion",
    `--window-size=${w},${h}`,
    "--virtual-time-budget=4000",
    `--screenshot=${file}`,
    url,
  ], { stdio: "ignore" });

const server = spawn("npx", ["astro", "preview", "--port", String(port)], { stdio: ["ignore", "pipe", "inherit"] });
await new Promise((ok, fail) => {
  server.stdout.on("data", (d) => String(d).includes(`localhost:${port}`) && ok());
  server.on("exit", () => fail(new Error("astro preview stopped")));
  setTimeout(() => fail(new Error("astro preview did not start")), 20000);
});
try {
  shot(`http://localhost:${port}/og`, "public/og.png", 1200, 630);
  console.log("wrote public/og.png");
} finally {
  // Astro 7 keeps a preview server running in the background; stop it.
  execFileSync("npx", ["astro", "preview", "stop"], { stdio: "ignore" });
  server.kill();
}
