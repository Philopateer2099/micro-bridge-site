// Puts dist/ live in two steps. After a deploy, Cloudflare's servers switch over one by one for some
// seconds; a new page from one server can then ask another for a picture it does not have yet.
//   1. the pages that are live now, with every new file beside them
//   2. once every new file answers, the new pages, with the old pages' files still there
// `node scripts/deploy.mjs --dry-run` does all but the upload and the wait.
import { execFileSync } from "node:child_process";
import { cpSync, existsSync, mkdirSync, mkdtempSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, relative } from "node:path";

const site = "https://microbridge.philopateer.dev";
const dry = process.argv.includes("--dry-run");
const dist = "dist";
const files = readdirSync(dist, { recursive: true, withFileTypes: true }).filter((f) => f.isFile()).map((f) => relative(dist, join(f.parentPath, f.name)));
const pages = files.filter((f) => f.endsWith(".html"));
const rest = files.filter((f) => !f.endsWith(".html"));
const address = (page) => `${site}/${page.replace(/(index)?\.html$/, "")}`;

const step = mkdtempSync(join(tmpdir(), "micro-bridge-site-"));
const both = mkdtempSync(join(tmpdir(), "micro-bridge-site-"));
const upload = (dir) => execFileSync("npx", ["wrangler", "deploy", "--assets", dir, ...(dry ? ["--dry-run"] : [])], { stdio: "inherit" });
try {
  cpSync(dist, step, { recursive: true });
  cpSync(dist, both, { recursive: true });
  for (const page of pages) {
    const now = await fetch(address(page));
    if (!now.ok && page !== "404.html") { rmSync(join(step, page)); continue; } // a new page: not before its files
    const html = await now.text();
    writeFileSync(join(step, page), html);
    // The files that page uses and the new build no longer has.
    for (const [path] of html.matchAll(/\/_astro\/[\w./-]+/g)) {
      if (existsSync(join(both, path))) continue;
      const old = await fetch(site + path);
      if (!old.ok) continue;
      const bytes = Buffer.from(await old.arrayBuffer());
      for (const dir of [step, both]) { mkdirSync(dirname(join(dir, path)), { recursive: true }); writeFileSync(join(dir, path), bytes); }
      console.log("keeps", path);
    }
  }
  upload(step);
  // Every new file has to answer 15 times in a row, a second apart, before the page may ask for it.
  for (let good = 0, tries = 0; !dry && good < 15; tries++) {
    if (tries > 120) throw new Error("Some new files still do not answer. The old page is live and works; run this again.");
    const all = await Promise.all(rest.map((f) => fetch(`${site}/${f}`, { method: "HEAD", headers: { connection: "close" } }).then((r) => r.ok, () => false)));
    good = all.every(Boolean) ? good + 1 : 0;
    await new Promise((r) => setTimeout(r, 1000));
  }
  upload(both);
} finally {
  rmSync(step, { recursive: true });
  rmSync(both, { recursive: true });
}
