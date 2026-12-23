# micro-bridge-site

The website for [MicroBridge](https://github.com/Philopateer2099/micro-bridge), the bridge between
the Codex Micro keypad and Claude Code. Astro, static, no analytics and no third-party scripts.

## Run it

Needs Node 24 (`mise.toml` pins it) and Bun.

```sh
bun install
bun run dev        # http://localhost:4321
bun run build      # writes dist/
bun run check      # type check
```

## Deploy

`bun run deploy` builds the site and uploads `dist/` to Cloudflare, which serves it at
https://microbridge.philopateer.dev as static files (a Worker with no code; see `wrangler.jsonc`).
It goes up in two steps, the new files first and the page second (D-010).
Run `bunx wrangler login` once first. Why it is set up this way: `docs/decisions.md`, D-002.

## Where things are

- `src/pages/index.astro`: the page. Every claim on it comes from the MicroBridge README; change
  the README first, then the page.
- `src/components/Pad.astro`: the picture of the pad and its example. The sessions in it are made up.
- `src/components/Part.astro`: a small piece of the pad, for the lights, the cards and the 404 page.
- `tools/pad/`: our own 3D model of the pad and the renderer that makes `public/pad/`,
  `src/pad-map.json` and `src/parts-map.json` from it (`tools/pad/render.sh <work dir>`; needs a Mac with Swift, uv,
  ffmpeg and avifenc).
  No photo of the real pad is in the repo. See `docs/decisions.md`, D-007 and D-008.
- `src/site.ts`: the site's address, the repo, the author and the demo video, in one place.
- `src/pages/og.astro`: the social card. `bun run build && bun run images` takes its picture into
  `public/og.png` (uses Google Chrome).
- `public/favicon.svg` and `public/apple-touch-icon.png`: the MicroBridge app's icon, for the browser tab and
  for a phone's home screen. `tools/pad/icon.py` makes the app's icon from two renders of the model, and
  `tools/pad/site_icon.py <folder with icon.py's pictures> <out>` makes these two from it (D-013).
- `public/window-*.png`: the app window at double size, copied from the MicroBridge repo's `docs/images`
  (`micro snapshot <folder> --scale 2`). The `.avif` files are the same pictures; `-phone` is a closer
  crop from a window 900 points wide.
- `tools/pad/app.py`: the pictures inside the MicroBridge app, written into that repo.

## Rules for the words

- Say "unofficial" where people land. MicroBridge is not affiliated with OpenAI, Work Louder or
  Anthropic, and no page may suggest it is.
- Only claims someone can check in the MicroBridge repo. No numbers that drift (test counts, stars).
- Commits use the GitHub noreply address, like the MicroBridge repo.

## License

MIT, like MicroBridge.
